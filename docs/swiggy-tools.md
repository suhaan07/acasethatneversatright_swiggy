# Swiggy MCP tools: what we use and what comes back

Checked live on 7 Dec 2026 against production (`https://mcp.swiggy.com`), using our own logged-in account and a campus address at IIT Kharagpur. Only read-only tools were called.

## Servers we connect to
| Server | Endpoint | Tools |
|---|---|---|
| Food | `{SWIGGY_MCP_BASE}/food` | 20 |
| Instamart | `{SWIGGY_MCP_BASE}/im` | 17 (one more than the docs list: `add_gift_pack_to_cart`) |

Dineout and Scenes also exist; Mom Mode doesn't use them.

## Safety: which tools may be called
The backend ([backend/swiggy_mcp.py](../backend/swiggy_mcp.py)) has a **hard allowlist**. Anything not on it can't be called.

| Class | Tools | Use in Mom Mode |
|---|---|---|
| ✅ **Read-only, allowlisted** | Food: `get_addresses`, `search_restaurants`, `search_menu`, `get_restaurant_menu` · Instamart: `get_addresses`, `search_products`, `your_go_to_items` | Used |
| ⚠️ Changes the real cart (not allowlisted) | Food: `update_food_cart`, `flush_food_cart`, `apply_food_coupon` · Instamart: `update_cart` (**replaces the whole cart**), `clear_cart`, `add_gift_pack_to_cart` | Not used. Our cart lives in the app. |
| ⚠️ Changes the account (not allowlisted) | `create_address`, `delete_address` (both servers) | Not used |
| ⛔ **Real order or money, never call** | Food: `place_food_order`, `confirm_order` · Instamart: `checkout`, `confirm_order` · both: `get_payment_options`, `check_payment_status` | Checkout is simulated in our app |
| Other read-only (not allowlisted yet) | Food: `fetch_food_coupons`, `get_food_cart`, `get_food_orders`, `get_food_order_details`, `track_food_order`, `get_food_delivery_status` · Instamart: `get_cart`, `get_orders`, `track_order`, `get_delivery_status` · both: `report_error` | Not needed yet |

## The tools we use

### `food/get_addresses` → `GET /api/addresses`
- Args: none (optional `page`, max 10 per page).
- Returns `addresses[]` with `id`, `addressLine` (starts with "Name: "), `addressTag`, `addressCategory`, and a masked `phoneNumber`. It also returns `resolution.defaultAddressId`, and `pagination` with `hasMore`.
- **Coordinates are never exposed**, so every other call takes `addressId`.

### `food/search_restaurants` → `GET /api/feed`, `GET /api/search`
- Args: `query` (**required, can't be empty**) and `addressId`, or lat/lng. Optional `offset`. Filters and sort keys only work if echoed from an earlier response.
- Returns `restaurants[]` with:
  - `id`, `name` (sponsored ones end in **" (Ad)"**), `cuisines[]`, `avgRating`, `totalRatings`
  - `costForTwo` (a string, "₹200 for two"), `areaName`, `distanceKm`
  - `deliveryTimeMinutes`, `deliveryTimeRange`, `imageUrl`, `availabilityStatus` (OPEN / CLOSED / UNAVAILABLE)
  - `freeDelivery`, `veg`
- Also returns `hasMore` and `nextOffset`.
- There's no "home feed" tool, so our home screen merges the results of several queries (`thali`, `south indian`, `biryani`, `chinese`). That gave 29 restaurants at campus.

### `food/search_menu` → `GET /api/search` (dishes)
- Args: `query`, `addressId`, and optionally `restaurantIdOfAddedItem` to scope to one restaurant, or `vegFilter`.
- Returns `items[]` with:
  - `menu_item_id`, `name`, `price`, `isVeg`, `inStock`, `imageUrl`, `rating`, `isBestseller`, `hasAddons`
  - `restaurant_id`, `restaurant_name`, `deliveryTimeRange`, `distanceKm`
- Variants and add-ons come back only when the search is scoped to one restaurant.

### `food/get_restaurant_menu` → `GET /api/menu/{id}`
- Args: `restaurantId`, `addressId`, `page`, `pageSize` (≤ 8 **categories** per page).
- Returns:
  - `restaurant{…, isOpen, slaString, costForTwoMessage}`
  - `categories[]`, each with `items[]` or nested `subcategories[]`. An item has `id`, `name`, `price`, `inStock`, `isVeg`, `isBestseller`, `rating`, `hasVariants`, `hasAddons`, `description` and `imageUrl`.
  - `hasMore` for further category pages.
- Each category returns at most 10 items (`hasMoreItems: true`). We currently show page 1 only, which is enough for the demo.

### `im/search_products` → `GET /api/products`
- Args: `query`, `addressId`.
- Returns `products[]` with `displayName`, `brand`, `isPromoted` (Ad), `badges`, and `variations[]`. Each variation has `spinId`, `skuId`, `quantityDescription`, `price{mrp, offerPrice}`, `imageUrl`, `sla` (e.g. 12 MINS) and `maxQuantity`.
- **At the IIT Kharagpur campus address it returns `products: []` for every query tried ("ORS", "banana").** At a Noida address the same "ORS" query returned about 20 products. Instamart doesn't serve the campus, and that's the gap Mom Mode's partner pharmacy fills. We show this honestly in the app as "Instamart isn't delivering here yet".

## Gotchas
- **Read `structured_content`, not the text.** The text content is a human summary ("Found 22 saved addresses…"), not JSON. In MCP Python SDK 2.x the fields are snake_case (`structured_content`, `is_error`).
- **Images:** Swiggy's CDN (`media-assets.swiggy.com/swiggy/image/upload/...`) accepts resize options. The backend inserts `fl_lossy,f_auto,q_auto,w_400/`, which makes images about 5× smaller.
- **Login:** OAuth 2.1 with PKCE and dynamic client registration. Our backend registers itself with redirect `http://localhost:8000/oauth/callback` and stores its token in `backend/.swiggy_auth.json` (gitignored). Food and Instamart each need their own login. This is separate from Claude Code's own MCP login.
- **Every call is logged** (server, tool, args, ok or failed, timing). Tokens are never logged, and OAuth callback URLs are filtered out of the access log.
- **Rate limits (learned the hard way, 7 Dec 2026):**
  - Swiggy doesn't publish numbers, only "per-user and aggregate caps" enforced at its gateway: a `429` with `Retry-After`, which reaches MCP as JSON-RPC error `-32000`.
  - About 16 parallel calls, with each one opening its own session, got us locked out for about 12 minutes. Spacing calls 20 s apart still hit the limit during the cooldown.
  - The docs say to use **one persistent session per user, not one per request**, to initialize servers one at a time, to avoid parallel bursts, to cache low-churn data, and to cap user-facing retries at 30 s.
  - The backend now does all of that: one long-lived session per server, at most 2 calls in flight, and 429-aware backoff. Results are **cached on disk for 6 h** (`backend/.mcp_cache.json`).
  - Calls Claude Code makes through its own Swiggy MCP use the same account, so they probably count toward the same per-user cap.
- **Before recording the video:** open the app once and click through the whole journey ahead of time, so everything shown is already cached. Then don't restart the backend or wait more than 6 h before recording. If you're locked out anyway, wait about 15 minutes or use `?mock=1`.
