"""Thin client for Swiggy's MCP servers (Food + Instamart) with OAuth.

Only READ-ONLY tools are allowed: this project must never place, confirm or pay
for an order on production (see docs/SWIGGY_MOM_MODE_CONTEXT.md).
"""
import asyncio
import json
import logging
import os
import time
import webbrowser
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession
from mcp.client.auth import OAuthClientProvider, TokenStorage
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client
from mcp.shared.auth import (
    AuthorizationCodeResult,
    OAuthClientInformationFull,
    OAuthClientMetadata,
    OAuthToken,
)

log = logging.getLogger("swiggy_mcp")

BASE = os.environ.get("SWIGGY_MCP_BASE", "https://mcp.swiggy.com").rstrip("/")
PORT = int(os.environ.get("PORT", "8000"))
REDIRECT_URI = f"http://localhost:{PORT}/oauth/callback"
AUTH_FILE = Path(__file__).with_name(".swiggy_auth.json")  # gitignored; holds tokens

# Hard allowlist: anything that mutates an order or takes payment is absent on purpose.
READ_ONLY = {
    "food": {"get_addresses", "search_restaurants", "search_menu", "get_restaurant_menu"},
    "im": {"get_addresses", "search_products", "your_go_to_items"},
}


class FileTokenStorage(TokenStorage):
    """Tokens + registered client per server, in one local JSON file."""

    def __init__(self, server: str):
        self.server = server

    def _load(self) -> dict:
        try:
            return json.loads(AUTH_FILE.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _save(self, key: str, value: dict) -> None:
        data = self._load()
        data.setdefault(self.server, {})[key] = value
        AUTH_FILE.write_text(json.dumps(data))

    async def get_tokens(self):
        t = self._load().get(self.server, {}).get("tokens")
        return OAuthToken.model_validate(t) if t else None

    async def set_tokens(self, tokens: OAuthToken) -> None:
        self._save("tokens", tokens.model_dump(mode="json", exclude_none=True))

    async def get_client_info(self):
        c = self._load().get(self.server, {}).get("client")
        return OAuthClientInformationFull.model_validate(c) if c else None

    async def set_client_info(self, client_info: OAuthClientInformationFull) -> None:
        self._save("client", client_info.model_dump(mode="json", exclude_none=True))


# The OAuth redirect lands on our own FastAPI route, which resolves this future.
_pending_code: asyncio.Future | None = None


def deliver_oauth_code(code: str, state: str | None) -> bool:
    if _pending_code and not _pending_code.done():
        _pending_code.set_result(AuthorizationCodeResult(code=code, state=state))
        return True
    return False


async def _open_browser(url: str) -> None:
    log.info("Opening browser for Swiggy login")
    webbrowser.open(url)


async def _wait_for_code() -> AuthorizationCodeResult:
    global _pending_code
    _pending_code = asyncio.get_running_loop().create_future()
    return await asyncio.wait_for(_pending_code, timeout=300)


def _provider(server: str) -> OAuthClientProvider:
    return OAuthClientProvider(
        server_url=f"{BASE}/{server}",
        client_metadata=OAuthClientMetadata(
            client_name="Mom Mode prototype (local)",
            redirect_uris=[REDIRECT_URI],
            grant_types=["authorization_code", "refresh_token"],
            response_types=["code"],
            scope="mcp:tools",
            token_endpoint_auth_method="none",
        ),
        storage=FileTokenStorage(server),
        redirect_handler=_open_browser,
        callback_handler=_wait_for_code,
    )


class SwiggyError(Exception):
    pass


# shortcut: results are cached on disk for 6h so restarts and demo reloads don't re-hit Swiggy's rate limit;
# shorten CACHE_SECONDS if you need fresher prices/availability.
CACHE_SECONDS = 6 * 3600
CACHE_FILE = Path(__file__).with_name(".mcp_cache.json")  # gitignored
try:
    _cache: dict[str, list] = json.loads(CACHE_FILE.read_text())
except (FileNotFoundError, json.JSONDecodeError):
    _cache = {}


def _remember(key: str, data: object) -> None:
    _cache[key] = [time.time(), data]
    CACHE_FILE.write_text(json.dumps(_cache))


async def call(server: str, tool: str, args: dict) -> object:
    """Call one read-only tool and return its parsed JSON payload."""
    if tool not in READ_ONLY.get(server, set()):
        raise SwiggyError(f"{server}/{tool} is not on the read-only allowlist")
    key = json.dumps([server, tool, args], sort_keys=True)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]

    # Before the first login, serialize calls so parallel requests don't open several browser logins.
    if await FileTokenStorage(server).get_tokens() is None:
        async with _login_locks.setdefault(server, asyncio.Lock()):
            return await _call(server, tool, args, key)
    return await _call(server, tool, args, key)


_login_locks: dict[str, asyncio.Lock] = {}


MAX_PARALLEL = 2  # Swiggy's docs: avoid large parallel bursts
RETRY_BUDGET = 30  # seconds; Swiggy's docs cap user-facing retries at 30s wall-clock
_slots: dict[str, asyncio.Semaphore] = {}


def _leaf_errors(e: BaseException) -> list[BaseException]:
    """The SDK wraps transport errors in ExceptionGroups; dig out the real ones."""
    if isinstance(e, BaseExceptionGroup):
        return [x for sub in e.exceptions for x in _leaf_errors(sub)]
    return [e]


class _Conn:
    """One long-lived MCP session per server, as Swiggy's docs ask ("one session per user, not one per request").

    The session lives inside its own task, so its anyio task groups are entered and exited by the same task.
    """

    def __init__(self, server: str):
        self.server = server
        self.session: ClientSession | None = None
        self.error: BaseException | None = None
        self._ready = asyncio.Event()
        self._stop = asyncio.Event()
        self._task = asyncio.create_task(self._run())

    async def _run(self):
        try:
            async with AsyncExitStack() as stack:
                http = await stack.enter_async_context(create_mcp_http_client(auth=_provider(self.server)))

                async def record(response):  # the SDK's errors don't carry the HTTP status code
                    if response.status_code == 429:
                        _last_429[self.server] = time.time()
                http.event_hooks["response"].append(record)
                read, write, *_ = await stack.enter_async_context(
                    streamable_http_client(f"{BASE}/{self.server}", http_client=http))
                session = await stack.enter_async_context(ClientSession(read, write))
                await session.initialize()
                self.session = session
                self._ready.set()
                await self._stop.wait()
        except BaseException as e:  # noqa: BLE001 - surfaced to callers via .error
            self.error = e
        finally:
            self.session = None
            self._ready.set()

    async def ready(self) -> ClientSession:
        await self._ready.wait()
        if not self.session:
            raise self.error or SwiggyError("MCP session closed")
        return self.session

    @property
    def alive(self) -> bool:
        return not self._task.done()

    def close(self):
        self._stop.set()


_conns: dict[str, _Conn] = {}
_connect_lock = asyncio.Lock()  # docs: initialize servers one after another, not in parallel


async def _session(server: str) -> tuple[_Conn, ClientSession]:
    async with _connect_lock:
        conn = _conns.get(server)
        if conn is None or not conn.alive:
            conn = _conns[server] = _Conn(server)
        try:
            return conn, await conn.ready()
        except BaseException:
            _conns.pop(server, None)  # next call reconnects
            raise


COOLDOWN = 300  # after a 429, stop calling Swiggy for 5 min: retrying during a lockout only extends it
_blocked_until: dict[str, float] = {}
_last_429: dict[str, float] = {}  # server -> time of the last HTTP 429 seen


async def _call(server: str, tool: str, args: dict, key: str) -> object:
    async with _slots.setdefault(server, asyncio.Semaphore(MAX_PARALLEL)):
        hit = _cache.get(key)  # another request may have filled it while we waited
        if hit and time.time() - hit[0] < CACHE_SECONDS:
            return hit[1]
        if time.time() < _blocked_until.get(server, 0):
            raise SwiggyError(f"Swiggy is rate-limiting us; pausing live calls for {int(_blocked_until[server] - time.time())}s more")
        started = time.time()
        attempt = 0
        while True:
            attempt_started = time.time()
            conn = _conns.get(server)
            try:
                conn, session = await _session(server)
                result = await session.call_tool(tool, args)
                break
            except Exception as e:
                msg = "; ".join(str(x) for x in _leaf_errors(e))
                limited = _last_429.get(server, 0) >= attempt_started  # also catches 429s while connecting
                if not limited and conn:
                    conn.close(); _conns.pop(server, None)  # broken session: reconnect next time
                if limited:  # circuit breaker: no retries into a lockout
                    _blocked_until[server] = time.time() + COOLDOWN
                    msg = "Swiggy is rate-limiting requests (HTTP 429). Live calls paused for 5 min; cached data still works."
                    log.warning("MCP %s/%s args=%s RATE LIMITED, pausing %s for %ds", server, tool, args, server, COOLDOWN)
                    raise SwiggyError(msg) from e
                wait = 2 ** attempt
                if time.time() - started + wait < RETRY_BUDGET and attempt < 2:
                    log.info("MCP %s/%s failed, retrying in %.0fs", server, tool, wait)
                    attempt += 1
                    await asyncio.sleep(wait)
                    continue
                # log every call, never tokens
                log.warning("MCP %s/%s args=%s FAILED in %.1fs: %s", server, tool, args, time.time() - started, msg)
                raise SwiggyError(msg) from e
        text = "".join(getattr(c, "text", "") for c in (result.content or []))
        if result.is_error:
            log.warning("MCP %s/%s args=%s FAILED: %s", server, tool, args, text[:200])
            raise SwiggyError(text or f"{tool} failed")
        if result.structured_content is None:  # the text content is a human summary, not JSON
            raise SwiggyError(f"{tool} returned no structured data: {text[:200]}")
        data = result.structured_content
    log.info("MCP %s/%s args=%s ok in %.1fs", server, tool, args, time.time() - started)
    _remember(key, data)
    return data
