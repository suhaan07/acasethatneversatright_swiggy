# Mom Mode: Project Context for Claude Code

Read this file before you start any work in this repo. It explains what we're building, how to connect to Swiggy's MCP servers, and how to test without placing real orders.

---

## 1. What this is

This is our entry for **Swiggy Food for Thought Challenge 2.0**, a student case competition. The problem statement asks: *What should Swiggy build next for India's college students?*

The submission has two parts:
- **A business case**, up to 5 slides (70% of the marks). You don't build this. We write it ourselves.
- **A prototype video** (30% of the marks): a walkthrough of a working or partly simulated prototype, preferably a **web app**, that shows the core user journey. **It should use Swiggy's MCP capabilities wherever relevant.** Judges look at problem-solution fit, a clear start-to-finish user journey, how we use Swiggy MCP, and whether it's feasible.

A production-ready app is **not** required. A clear demo journey matters more than a complete feature set.

**Confidentiality:** competition rules say no prototype or material may be published or shared publicly without Swiggy's approval. Keep this repo **private**. Don't deploy to a public URL, open a public PR, or post screenshots anywhere.

---

## 2. The idea: Mom Mode

When a student falls sick on campus, there's nobody to look after them the way family would at home. They need food they can actually eat when ill and medicines from a pharmacy, often while they're too unwell to go out and find either.

**Mom Mode** is a "sick mode" inside Swiggy for college students. Turning it on changes what Swiggy shows and does:

1. **Sick-friendly food discovery.** The student says how they're feeling (fever, cold, upset stomach and so on), and Swiggy Food surfaces nearby dishes that suit that state, such as light, non-spicy, easy-to-digest food like khichdi, soup, curd rice or plain idli, instead of the usual feed.
2. **Prescription to medicine delivery.** The student uploads a prescription. We read it, pull out the medicines, and the order goes to **partner medical shops on or near campus**, delivered through Instamart.
3. **Recovery essentials.** Instamart suggests the basics: ORS, fruit, electrolytes, tissues and so on.

> The full idea, research and positioning are in the Mom Mode PDF (put it in `docs/` and read it). If anything there conflicts with this summary, the PDF wins.

**Note on the prescription flow:** Swiggy's Instamart MCP is built for quick-commerce groceries and most likely has **no** prescription or pharmacy tool. We build the prescription reading ourselves (OCR + extraction + checks). The "partner med shop" order step is **simulated in our app** unless a real tool turns out to exist. The brief explicitly allows simulated parts.

**What must be real (using Swiggy MCP):** restaurant and dish discovery for the food side, and Instamart item search and carts for recovery essentials. These parts show off the MCP integration, so use the real tools wherever possible.

---

## 3. Swiggy MCP: what exists

Swiggy runs three independent MCP servers (Streamable HTTP transport, OAuth login). They don't share carts, orders or sessions.

| Server | Production endpoint | What it covers |
|---|---|---|
| Food | `https://mcp.swiggy.com/food` | Restaurant discovery, menus, ordering, tracking |
| Instamart | `https://mcp.swiggy.com/im` | Quick-commerce groceries |
| Dineout | `https://mcp.swiggy.com/dineout` | Table reservations (not needed for Mom Mode) |

**Reference:**
- Developer docs: https://mcp.swiggy.com/builders/docs/
- Tool specs (public repo): https://github.com/Swiggy/swiggy-mcp-server-manifest
- Builders Club access: https://mcp.swiggy.com/builders/access/

**Don't guess tool names or arguments.** After connecting, list each server's tools and read their schemas, or check the manifest repo. Write down the exact tools we use in `docs/swiggy-tools.md`.

If one tool list combines tools from several servers, keep track of which server each tool belongs to. Always send a cart or order call to the **same server that created it**.

---

## 4. Two environments

### A. Production (public, no approval needed)
- Endpoints: `https://mcp.swiggy.com/{food|im}`
- Logs in with a **real Swiggy account** through OAuth in the browser.
- Real restaurants, real menus, real location.
- **Any order placed is REAL**: it gets delivered, it shows up in the Swiggy phone app, and it's charged.

### B. Staging (Builders Club, after approval)
- Endpoints: `https://mcp-staging.swiggy.com/{food|im}`
- Same tool shapes as production, but backed by **seeded fake data**. No real orders, no deliveries, no charges.
- Safe for testing the full flow, including checkout and tracking.
- Nothing shows up in the Swiggy phone app. All verification happens in our own app and logs.

Make the server base URL an **environment variable** (for example `SWIGGY_MCP_BASE=https://mcp.swiggy.com` or `https://mcp-staging.swiggy.com`) so switching environments is a one-line change. Never hardcode it.

---

## 5. Connecting

### For exploration in Claude Code (this CLI)
```bash
claude mcp add --transport http swiggy-food https://mcp.swiggy.com/food
claude mcp add --transport http swiggy-im   https://mcp.swiggy.com/im
```
The first call opens a browser for Swiggy login. Use `/mcp` inside Claude Code to check connection status.

Once staging access is granted, add the staging servers alongside the others:
```bash
claude mcp add --transport http swiggy-food-staging https://mcp-staging.swiggy.com/food
claude mcp add --transport http swiggy-im-staging   https://mcp-staging.swiggy.com/im
```

### From our web app's backend
- Use the official MCP client SDK (`@modelcontextprotocol/sdk` for TypeScript, or the `mcp` package for Python) with the Streamable HTTP transport.
- Every tool call goes through the same loop: pick a tool → JSON-RPC call to `{base}/{server}` → server returns `{ success, data }` → read the result and decide the next call.
- Handle OAuth according to the Swiggy docs. Keep tokens and any credentials in `.env`, which must be in `.gitignore`. Never commit them and never print them in logs.

---

## 6. Testing rules

**Hard rule: on production, never call a tool that places, confirms or pays for an order.** Read-only tools (search, menus, item lookup, viewing a cart) are fine. Building a cart is fine. Checkout is not. If you're unsure whether a tool has side effects, read its description and ask before calling it.

How to test each part:

| What | Where | How |
|---|---|---|
| Restaurant / dish discovery | Production | Real search near the test address. Check that results make sense for each sickness state. |
| Instamart item search + cart | Production | Search and add to cart only. Never check out. |
| Full checkout / order tracking | Staging only | Run the whole flow end to end. If staging isn't available yet, show a **simulated** "order placed" screen in our app. |
| Prescription reading | Local | Test on sample prescription images in `test-data/prescriptions/` (made-up or fully anonymised, never real patient data). Check every extracted medicine against the image. |
| Partner med shop order | Simulated | A mock service in our app. Clearly label it as mock in the code. |

Other rules:
- Add a **dry-run / mock mode** flag so the whole journey can be demoed without any live calls if the network or auth fails during recording.
- Log every MCP call (tool name, server, arguments, success or failure), but **never log tokens**.
- If an MCP call fails, show a clear message in the UI. Don't silently fall back to fake data unless mock mode is on.

---

## 7. What to build

A web app that shows this journey from start to finish:

1. Student opens the app and turns on **Mom Mode**.
2. Picks how they're feeling.
3. Sees **sick-friendly dishes** from nearby restaurants (real Swiggy Food MCP data), filtered and ranked for that state.
4. Optionally **uploads a prescription**, reviews the extracted medicines (with a confirm/edit step, since a wrong medicine is a safety issue), and sends it to a partner med shop (simulated).
5. Gets **recovery-essentials suggestions** from Instamart (real MCP search) and adds them to a cart.
6. Sees an order summary and a tracking view (staging or simulated).

Keep it simple and demo-focused. The prototype has to look good in a short screen-recorded video, so prioritise a clean, clear journey over extra features.

### Stack and approach
We decide the stack and the extraction approach (OCR, RAG and so on) ourselves. Ask before choosing a framework or adding a major dependency.

---

## 8. Working rules for you (Claude Code)

- Read this file and the Mom Mode PDF before starting.
- Explain things in plain, simple English.
- Before running any command that could lose work (git reset, force push, deleting files), stop and explain what it will do.
- Ask before calling any Swiggy tool that might have side effects.
- Keep `docs/swiggy-tools.md` up to date with the tools we actually use and what each one returns.
