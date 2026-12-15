"""Mom Mode prototype backend: serves the app and proxies READ-ONLY Swiggy MCP calls.

Run from the repo root:  python -m uvicorn backend.server:app --port 8000
Then open http://localhost:8000  (add ?mock=1 to run without any live calls).
"""
import asyncio
import logging
import os
import re
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import comfort, swiggy_mcp
from .swiggy_mcp import SwiggyError, call

load_dotenv(Path(__file__).resolve().parent.parent / ".env")  # GEMINI_API_KEY for prescription reading

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


class _HideOAuthCode(logging.Filter):
    """Keep one-time OAuth codes out of uvicorn's access log."""
    def filter(self, record):
        return "/oauth/callback" not in record.getMessage()


logging.getLogger("uvicorn.access").addFilter(_HideOAuthCode())
app = FastAPI(title="Mom Mode prototype")

FEED_QUERIES = ["thali", "south indian", "biryani", "chinese"]  # search_restaurants needs a query; these make the home feed


async def mcp(server: str, tool: str, args: dict):
    try:
        return await call(server, tool, args)
    except SwiggyError as e:
        raise HTTPException(502, f"Swiggy MCP {server}/{tool} failed: {e}")


# ---------- mapping MCP payloads to the UI's shape (see prototype/mock-data.js) ----------

def _img(url: str | None) -> str | None:
    """Ask Swiggy's image CDN for a resized copy (full-size images are ~5x larger)."""
    if url and "/image/upload/" in url and "/upload/fl_" not in url:
        return url.replace("/image/upload/", "/image/upload/fl_lossy,f_auto,q_auto,w_400/", 1)
    return url


def _restaurant(r: dict) -> dict:
    name = r.get("name", "")
    cost = re.search(r"\d+", r.get("costForTwo", "") or "")
    return {
        "id": str(r["id"]), "name": name.replace(" (Ad)", ""), "ad": name.endswith("(Ad)"),
        "img": _img(r.get("imageUrl")), "rating": r.get("avgRating"), "ratings": r.get("totalRatings", ""),
        "eta": r.get("deliveryTimeMinutes"), "etaText": r.get("deliveryTimeRange", ""),
        "cost2": int(cost.group()) if cost else None, "cuisines": ", ".join(r.get("cuisines", [])),
        "area": r.get("areaName", ""), "km": r.get("distanceKm"), "offer": r.get("freeDelivery", ""),
        "pureVeg": bool(r.get("veg")), "open": r.get("availabilityStatus") == "OPEN",
    }


def _item(i: dict, section: str = "") -> dict:
    return {
        "id": str(i.get("id") or i.get("menu_item_id")), "section": section, "name": i.get("name"),
        "price": i.get("price"), "veg": bool(i.get("isVeg")), "best": bool(i.get("isBestseller")),
        "desc": i.get("description", ""), "img": _img(i.get("imageUrl")), "inStock": bool(i.get("inStock", 1)),
        "custom": bool(i.get("hasVariants") or i.get("hasAddons")),
    }


def _menu_items(categories: list) -> list:
    out = []
    for c in categories:
        for i in c.get("items", []):
            out.append(_item(i, c.get("title", "")))
        for sub in c.get("subcategories", []):  # nested categories carry their own items
            for i in sub.get("items", []):
                out.append(_item(i, f"{c.get('title', '')} · {sub.get('title', '')}"))
    return out


def _product(p: dict) -> dict:
    v = (p.get("variations") or [{}])[0]
    price = v.get("price", {})
    return {
        "id": v.get("spinId") or p.get("productId"), "name": p.get("displayName"), "brand": p.get("brand"),
        "qty": v.get("quantityDescription", ""), "price": price.get("offerPrice"), "mrp": price.get("mrp"),
        "img": _img(v.get("imageUrl")), "inStock": bool(v.get("isInStockAndAvailable", p.get("inStock"))),
        "ad": p.get("isPromoted", False),
    }


# ---------- API ----------

@app.get("/api/addresses")
async def addresses():
    d = await mcp("food", "get_addresses", {})
    return {
        "default": d.get("resolution", {}).get("defaultAddressId"),
        "addresses": [{"id": a["id"], "label": a.get("addressTag") or a.get("addressCategory"),
                       "line": a.get("addressLine", "").split(": ", 1)[-1]} for a in d.get("addresses", [])],
    }


@app.get("/api/feed")
async def feed(addressId: str):
    results = await asyncio.gather(*(mcp("food", "search_restaurants", {"query": q, "addressId": addressId}) for q in FEED_QUERIES))
    seen, out = set(), []
    for d in results:
        for r in d.get("restaurants", []):
            if r["id"] not in seen:
                seen.add(r["id"]); out.append(_restaurant(r))
    return {"restaurants": out}


@app.get("/api/categories")
async def categories(names: str, addressId: str):
    """'What's on your mind?' circles: a real dish photo per category, taken from search_menu."""
    wanted = [n.strip() for n in names.split(",") if n.strip()][:16]

    async def one(name):
        try:
            d = await call("food", "search_menu", {"query": name, "addressId": addressId})
        except SwiggyError:
            return {"name": name, "img": None}  # a missing photo shouldn't break the home screen
        img = next((i["imageUrl"] for i in d.get("items", []) if i.get("imageUrl")), None)
        return {"name": name, "img": _img(img)}

    return {"categories": await asyncio.gather(*(one(n) for n in wanted))}


@app.get("/api/search")
async def search(q: str, addressId: str):
    rs, ds = await asyncio.gather(
        mcp("food", "search_restaurants", {"query": q, "addressId": addressId}),
        mcp("food", "search_menu", {"query": q, "addressId": addressId}),
    )
    dishes = [{**_item(i), "rest": {"id": str(i["restaurant_id"]), "name": i.get("restaurant_name"),
                                    "rating": i.get("restaurant_rating"), "etaText": i.get("deliveryTimeRange")}}
              for i in ds.get("items", [])]
    return {"restaurants": [_restaurant(r) for r in rs.get("restaurants", [])], "dishes": dishes}


@app.get("/api/menu/{rid}")
async def menu(rid: str, addressId: str):
    d = await mcp("food", "get_restaurant_menu", {"restaurantId": rid, "addressId": addressId, "pageSize": 8})
    r = d.get("restaurant", {})
    cost = re.search(r"\d+", r.get("costForTwoMessage", "") or "")
    return {
        "restaurant": {"id": str(r.get("id", rid)), "name": r.get("name"), "img": _img(r.get("imageUrl")),
                       "rating": r.get("avgRating"), "ratings": r.get("totalRatingsString", ""),
                       "cost2": int(cost.group()) if cost else None, "cuisines": ", ".join(r.get("cuisines", [])),
                       "area": r.get("areaName", ""), "eta": r.get("deliveryTime"), "etaText": r.get("slaString", ""),
                       "open": r.get("isOpen", True)},
        "items": _menu_items(d.get("categories", [])),
        "moreCategories": d.get("hasMore", False),
    }


# Proposal demo: Instamart has no store at campus, so when an address returns nothing we show the LIVE stock of the
# user's saved address in this city instead, clearly labelled in the UI. Real data, never fake.
IM_DEMO_CITY = os.environ.get("IM_DEMO_CITY", "Kolkata")
ESSENTIALS = ["ORS", "Electrolyte", "Thermometer", "Tissue", "Honey", "Banana"]


async def _demo_address() -> dict | None:
    return next((a for a in (await addresses())["addresses"] if IM_DEMO_CITY.lower() in a["line"].lower()), None)


async def _im_search(q: str, addressId: str) -> dict:
    """available = Instamart serves this address. source = where the products really came from when it doesn't."""
    items = [_product(p) for p in (await mcp("im", "search_products", {"query": q, "addressId": addressId})).get("products", [])]
    if items:
        return {"products": items, "available": True, "source": None}
    demo = await _demo_address()
    if not demo or demo["id"] == addressId:  # nothing for this query at a served store: an empty result, not "unserved"
        return {"products": [], "available": demo is not None, "source": None}
    d = await mcp("im", "search_products", {"query": q, "addressId": demo["id"]})
    return {"products": [_product(p) for p in d.get("products", [])], "available": False, "source": IM_DEMO_CITY}


@app.get("/api/products")
async def products(q: str, addressId: str):
    return await _im_search(q, addressId)


@app.get("/api/essentials")
async def essentials(addressId: str):
    """Mom Mode's recovery shelf: the top in-stock picks for each essential, one search at a time."""
    out, seen, source, available = [], set(), None, False
    for q in ESSENTIALS:
        try:
            d = await _im_search(q, addressId)
        except HTTPException:
            continue  # one failed search shouldn't empty the shelf
        available |= d["available"] and bool(d["products"])  # one hit at this address means Instamart serves it
        source = source or d["source"]
        for p in [p for p in d["products"] if p["inStock"] and p["id"] not in seen][:2]:
            seen.add(p["id"]); out.append({**p, "q": q})
    return {"products": out, "available": available, "source": None if available else source}


@app.get("/api/mom")
async def mom(addressId: str):
    """Mom Mode feed: comfort-food rails for every symptom + one photo per comfort dish, from cached search_menu calls."""
    dishes, circles = [], []
    for q in comfort.QUERIES:  # one at a time: Swiggy asks clients not to burst
        try:
            d = await call("food", "search_menu", {"query": q, "addressId": addressId})
        except SwiggyError:
            circles.append({"name": q, "img": None})
            continue
        items = d.get("items", [])
        circles.append({"name": q, "img": _img(next((i["imageUrl"] for i in items if i.get("imageUrl")), None))})
        dishes += [{**_item(i), "query": q, "rest": {"id": str(i["restaurant_id"]), "name": i.get("restaurant_name"),
                                                  "rating": i.get("restaurant_rating"), "etaText": i.get("deliveryTimeRange")}}
                   for i in items]
    if not dishes:
        raise HTTPException(502, "Swiggy MCP search_menu failed for every comfort dish (rate limit?)")
    return {"circles": circles, "rails": comfort.rails(dishes)}


def _drugs():
    from .rx.drugs import index  # 246k-row list, ~5 s to load once; kept out of startup
    return index()


@app.get("/api/drugs")
async def drug_search(q: str):
    """Type-ahead for adding a medicine by hand."""
    ix = await asyncio.to_thread(_drugs)
    return {"results": ix.search(q[:60], k=12)}


@app.get("/api/drugs/info")
async def drug_info(names: list[str] = Query([])):
    """Leaflet facts for each medicine on the list + interaction pairs for the pharmacist. All from the dataset."""
    ix = await asyncio.to_thread(_drugs)
    cards = [ix.lookup(n) for n in names[:20]]  # same order as names; None = not in the dataset
    return {"cards": cards, "interactions": ix.interactions([c for c in cards if c])}


MAX_RX_BYTES = 10 * 1024 * 1024


@app.post("/api/rx")
async def rx(file: UploadFile):
    """Read a prescription photo/PDF. The file is deleted as soon as it's read (brief: keep it only for the order)."""
    from .rx.pipeline import QuotaError, read_prescription  # heavy imports (docTR, drug list) only when used
    suffix = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(file.content_type)
    if not suffix:
        raise HTTPException(415, "Upload a photo (JPG/PNG) or a PDF")
    data = await file.read(MAX_RX_BYTES + 1)
    if len(data) > MAX_RX_BYTES:
        raise HTTPException(413, "File is larger than 10 MB")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"rx{suffix}"
        path.write_bytes(data)
        try:
            return await read_prescription(path)
        except QuotaError as e:
            raise HTTPException(503, str(e))
        except KeyError:
            raise HTTPException(503, "GEMINI_API_KEY is not set (add it to .env)")


@app.get("/oauth/callback", response_class=HTMLResponse)
async def oauth_callback(code: str, state: str | None = None):
    ok = swiggy_mcp.deliver_oauth_code(code, state)
    return "<h3>Swiggy login complete. You can close this tab.</h3>" if ok else "<h3>No login was pending.</h3>"


@app.get("/")
async def root():
    return RedirectResponse("/app.html")


# Serve the prototype at /
PROTOTYPE = Path(__file__).resolve().parent.parent / "prototype"
app.mount("/", StaticFiles(directory=PROTOTYPE, html=True), name="prototype")
