# waysdrop (Python SDK)

Official Waysdrop SDK for Python 3.9+.

Partner API (`/api/*`), webhook helpers, and **OAuth** (Sign in with Waysdrop). OAuth lives in `waysdrop.oauth` and is independent of the Partner API client.

Running a courier company on Waysdrop? See the [Courier API](#courier-api-run-a-courier-company): its own import (`waysdrop.courier`), client and `wsc_` key.

## Install

```bash
pip install waysdrop
```

## Authentication

API keys are sent as the `api-key` header. Created in the [API dashboard](https://api-dashboard.waysdrop.com).

| Key type | Prefix                                        | Default base URL                                                                |
| -------- | --------------------------------------------- | ------------------------------------------------------------------------------- |
| Secret   | `wsp_live_` / `wsp_staging_` + 64 hex         | staging → `https://staging-api.waysdrop.com`, live → `https://api.waysdrop.com` |
| Public   | `wsp_pub_live_` / `wsp_pub_staging_` + 64 hex | same                                                                            |

```python
from waysdrop import infer_key_type, validate_api_key

validate_api_key("wsp_staging_...")
infer_key_type("wsp_pub_live_" + "a" * 64)  # "public"
```

### Public API keys (v1.2+)

Public keys work in the browser on quote/geo and payment routes (configure **allowed origins** in the dashboard): countries, route, pricing, FX, `POST /api/payments/checkout`, and `GET /api/payments/by-external-reference/{ref}`. Deliveries, wallet, and packages require the **secret** key on your backend.

## Client

```python
from waysdrop import WaysdropClient

with WaysdropClient(
    api_key="wsp_staging_...",
    display_currency="NGN",
    correlation_id="req-7f3a9c21",  # optional: 8 to 64 letters, digits, _ or -
) as client:
    account = client.get_account()
```

`AsyncWaysdropClient` has the same calls, with the same arguments and errors, awaited.

```python
import asyncio

from waysdrop import AsyncWaysdropClient


async def main() -> None:
    async with AsyncWaysdropClient(api_key="wsp_staging_...") as client:
        deliveries = await client.list_deliveries(limit=5)
        print(deliveries["meta"]["total"])


asyncio.run(main())
```

Errors raise `WaysdropError` with `status_code`, `message`, `details`, `quota`, `code`, `field`, `reason` and `retry_after_seconds`. `RECIPIENT_PHONE_REQUIRED` raises the subclass `RecipientPhoneRequiredError`.

```python
from waysdrop import RecipientPhoneRequiredError, WaysdropError, is_waysdrop_error

try:
    client.create_multi_stop_delivery(body, idempotency_key=key)
except RecipientPhoneRequiredError as err:
    print(f"Add a phone to drop-off {err.dropoff_index}", err.field)
except WaysdropError as err:
    if is_waysdrop_error(err, "INSUFFICIENT_FUNDS"):
        ...  # Top up the merchant wallet; nothing was charged.
    elif is_waysdrop_error(err, "IDEMPOTENCY_REQUEST_IN_PROGRESS"):
        ...  # Retry the same call, with the same key, after err.retry_after_seconds.
    else:
        print(err.status_code, err.code, err.field, err.reason, err)
```

No client follows a redirect, because your key would go along: a 3xx answer is an error, and so is an answer that is not JSON (a proxy's HTML page). Its `status_code` says which.

`err.code` is `details.code` (`MULTI_STOP_ERROR_STATUS` lists the codes of creating a delivery with their status), `err.field` and `err.reason` are `details.field` and `details.reason`, and `err.retry_after_seconds` comes from `Retry-After`. New codes can appear: fall back on `err.status_code`.

---

## API reference

### Account

| Method          | HTTP               | Returns          |
| --------------- | ------------------ | ---------------- |
| `get_account()` | `GET /api/account` | `AccountSummary` |

```python
account = client.get_account()
```

### Locations

| Method                            | HTTP                 | Parameters       | Returns                 |
| --------------------------------- | -------------------- | ---------------- | ----------------------- |
| `list_countries(search=, limit=)` | `GET /api/countries` | optional filters | `list[CountryLocation]` |
| `list_states(search=, limit=)`    | `GET /api/states`    | optional filters | `list[StateLocation]`   |
| `list_cities(search=, limit=)`    | `GET /api/cities`    | optional filters | `list[CityLocation]`    |

```python
countries = client.list_countries(search="nigeria", limit=10)
```

### Routing & pricing

| Method                           | HTTP                   | Returns             |
| -------------------------------- | ---------------------- | ------------------- |
| `get_route(origin, destination)` | `POST /api/route`      | `RouteDataResponse` |
| `list_fleet_types()`             | `GET /api/fleet-types` | `list[FleetType]`   |
| `get_pricing(body, currency=)`   | `POST /api/pricing`    | `PricingResponse`   |

```python
route = client.get_route(
    {"address": "Ikeja, Lagos"},
    {"address": "Lekki, Lagos"},
)
pricing = client.get_pricing(
    {
        "origin": {"address": "Ikeja, Lagos"},
        "destination": {"address": "Lekki, Lagos"},
        "packagesId": ["package-uuid"],
        "courierSelection": "ANYONE",
    },
    currency="NGN",
)
```

### Packages

| Method                                      | HTTP                      | Returns                 |
| ------------------------------------------- | ------------------------- | ----------------------- |
| `create_or_update_package(body, currency=)` | `POST /api/package`       | `DeliveryPackage`       |
| `delete_package(package_id)`                | `DELETE /api/package/:id` | `None`                  |
| `list_packages(currency=)`                  | `GET /api/packages`       | `list[DeliveryPackage]` |

#### Photos of a package

| SDK method             | HTTP                                  | Returns                |
| ---------------------- | ------------------------------------- | ---------------------- |
| `upload_images(files)` | `POST /file/bulk-upload?use=delivery` | `UploadImagesResponse` |

Upload the photo first, then save its address on the package:

```python
from pathlib import Path

image = client.upload_images([Path("shoes.jpg")])["urls"][0]
if not isinstance(image, str):
    raise RuntimeError("The photo was not saved. Send it again.")

client.create_or_update_package(
    {
        "name": "Shoes",
        "quantity": 1,
        "weight": {"value": "1.2", "unit": "kg"},
        "image": image,  # within 24 hours of the upload
    }
)
```

- **What you can send:** 1 to 7 images of up to 9 MB each, as JPG, PNG, WebP, GIF or AVIF. An image is its bytes, a binary file (opened with `"rb"`) or a `pathlib.Path`. A plain text is refused: a path that comes from someone else could read any file on your server.
- **iPhone photos** are often HEIC files, which are not accepted. Turn them into a JPG or PNG first.
- **A wrong file is refused before anything is sent**, with a `ValueError` that says which one and why (a `TypeError` for something that is no file). The API checks again, and answers with status 400, 413 or 415.
- **`urls` has one entry per image, in your order.** One that could not be saved is `{"error": "UPLOAD_FAILED"}`: send that one again.
- **Photos are private.** An address opens for 15 to 30 minutes, so don't save it to show later.
- Each upload is one billed call, however many images it has. Seven large photos can take longer than 30 seconds to send: give the client a longer `timeout`.

### Deliveries

| Method                                                        | HTTP                           | Returns                  |
| ------------------------------------------------------------- | ------------------------------ | ------------------------ |
| `create_delivery_request(body, currency=, idempotency_key=)` | `POST /api/request`            | `CreateDeliveryResponse` |
| `cancel_delivery_request(delivery_id)`                        | `POST /api/request/:id/cancel` | `CancelDeliveryResponse` |
| `list_deliveries(status=, search=, page=, limit=, currency=)` | `GET /api/deliveries`          | `ListDeliveriesResponse` |
| `get_delivery(delivery_id, currency=)`                        | `GET /api/deliveries/:id`      | `DeliveryDetail`         |
| `resend_collection_link(delivery_id)`                         | `POST /api/deliveries/:id/collection-link` | `ResendCollectionLinkResponse` |

**Retry without a second delivery.** Pass an `idempotency_key`: a text of your own that names this one delivery. Use a new one for each delivery, and the same one, with the same body, on every retry. You then get the first delivery back and pay once. The same key with another body is a 409 `IDEMPOTENCY_KEY_REUSED`: nothing is created or charged. Without a key, every call creates a delivery.

```python
created = client.create_delivery_request(
    {
        "origin": {"address": "Ikeja, Lagos"},
        "destination": {"address": "Lekki, Lagos"},
        "packagesId": [pkg["id"]],
        "type": "PICKUP",
        "courierSelection": "ANYONE",
        "destinationContactName": "Jane Doe",
        "destinationContactPhone": "+2348012345678",
        "destinationContactEmail": "jane@example.com",
    },
    currency="NGN",
    idempotency_key=order.waysdrop_key,  # optional: one per delivery, the same key and body on every retry
)
```

`resend_collection_link` sends the pickup contact a new link to confirm the courier's code (the old one stops working), for a contact who did not get it: 1 a minute and 5 a day per pickup. It raises `COLLECTION_NOT_READY` before a courier takes the delivery (the link then goes out by itself), `COLLECTION_LINK_NOT_NEEDED` (`err.reason`: `FINISHED`, `NO_LINK_USED` or `NO_CONTACT`) and `COLLECTION_LINK_LIMIT` (wait `err.retry_after_seconds`); `COLLECTION_LINK_ERROR_STATUS` has each status.

### Multi-stop deliveries

Up to 10 pickups and 20 drop-offs (21 stops) as **one delivery for one courier**. Quote first (free), then book the quote, or book the stops directly. Secret key only. Both methods exist on `WaysdropClient` and `AsyncWaysdropClient`.

| SDK method                                                               | HTTP                         | Returns                   |
| ------------------------------------------------------------------------ | ---------------------------- | ------------------------- |
| `quote_multi_stop_delivery(body)`                                        | `POST /api/deliveries/quote` | `MultiStopQuote`          |
| `create_multi_stop_delivery(body, *, idempotency_key, currency=None)`    | `POST /api/deliveries`       | `MultiStopDeliveryResult` |

```python
import uuid

from waysdrop import RecipientPhoneRequiredError, is_v2, minor_units, parse_minor_units

# 1. Packages carry their weight: {"value", "unit"} with kg, g, lb, t or l.
shoes = client.create_or_update_package({"name": "Shoes", "quantity": 1, "weight": {"value": "1.2", "unit": "kg"}})
rice = client.create_or_update_package({"name": "Rice", "quantity": 2, "weight": {"value": "25", "unit": "kg"}})

# 2. Quote: refs name your pickups and packages; each package is collected once and delivered once.
quote = client.quote_multi_stop_delivery(
    {
        "pickups": [
            {
                "ref": "shop",
                "address": {"address": "12 Allen Avenue, Ikeja, Lagos"},
                "packages": [
                    {"ref": "shoes", "packageId": shoes["id"]},
                    {"ref": "rice", "packageId": rice["id"]},
                ],
            }
        ],
        "dropoffs": [
            {
                "address": {"address": "45 Admiralty Way, Lekki, Lagos"},
                "recipient": {"name": "Ada Obi", "phone": "+2348000000000"},
                "packageRefs": ["shoes"],
            },
            {
                "address": {"address": "7 Awolowo Road, Ikoyi, Lagos"},
                "recipient": {"name": "Tunde Bello", "phone": "+2348000000001"},
                "packageRefs": ["rice"],
                # Collect NGN 15,000.00 for the goods before handing over.
                "payOnDelivery": {"amount": minor_units(1_500_000, "NGN")},
            },
        ],
    }
)
print(quote["total"])  # {"amountMinor": "750000", "currency": "NGN"}: integer minor units
print(parse_minor_units(quote["total"]))  # 750000

# 3. Book it within 15 minutes. One idempotency key per booking: send the same key and the same body on every retry.
idempotency_key = str(uuid.uuid4())
try:
    booked = client.create_multi_stop_delivery(
        {"quoteId": quote["quoteId"], "payment": {"method": "WALLET"}, "externalReference": "order-48291"},
        idempotency_key=idempotency_key,
    )
    if booked["payment"] and booked["payment"]["status"] == "PENDING":
        ...  # CHECKOUT: send your customer to booked["payment"]["checkoutUrl"]
    delivery = client.get_delivery(booked["delivery"]["id"])
    if is_v2(delivery):
        for stop in delivery["stops"]:
            print(stop["kind"], stop["status"])
except RecipientPhoneRequiredError as err:
    ...  # A drop-off needs its delivery code but has no phone: err.field, err.dropoff_index
```

- **Idempotency key:** the same key with another body is a 409 `IDEMPOTENCY_KEY_REUSED`, and nothing is booked. Use a new key for a new booking.
- **Either/or:** send `quoteId` (the price you were quoted) **or** `pickups` and `dropoffs` (priced now). The `TypedDict`s (`CreateFromQuote`, `CreateFromStops`) refuse, for a type checker, a stop option beside a `quoteId`, `callbackUrl` with `WALLET`, and a `SCHEDULED` time without a `slot`. Nothing is checked at runtime beyond the idempotency key.
- **Delivery codes:** each drop-off completes with its recipient's code, so each needs `recipient.phone` (or `address.contactPhone`). `requireDeliveryProofCode: False` turns codes off, except when any drop-off has `payOnDelivery`. Otherwise the create is a 422 `RecipientPhoneRequiredError`. The quote checks only pay-on-delivery drops, because the code setting comes with the create.
- **One courier:** drop-offs with a different `fleetTypeId`, timing or `courier` are 400 `STOPS_INVALID_INPUT` (`err.reason`: `VEHICLES_DIFFER`, `TIMING` or `COURIERS_DIFFER`). Book them as separate deliveries.
- **Money** is `MoneyWire` (`amountMinor` is an integer string). Use `parse_minor_units` and `minor_units`; never parse it as a float.
- **Reads:** `get_delivery` returns `engine`; `is_v2(delivery)` narrows to a V2 delivery with `stops` (visiting order), `planVersion` and `outcome` (`ALL`, `SOME` or `NONE` of the drop-offs completed, once delivered). `list_deliveries` items have `engine` and `stopCount`.

### Storefront (sell your own store on your own site)

`client.storefront` is the Storefront API (`/api/stores`, API 3.1.0): your account's own stores only, secret key only, from your server. It is on `WaysdropClient` and on `AsyncWaysdropClient` (the same calls, awaited). Lists are pages of `{"items": [...], "page": {"limit", "nextCursor"}}`; pass `nextCursor` back as `cursor`. Money is `{"amountMinor", "currency"}` (use `parse_minor_units`). These routes never take the client's `display_currency`: pass `currency` where a call has it. Pass the shopper token per call as `shopper_token` (sent as `X-Shopper-Token`, never in the URL); a missing or empty one, or a malformed `idempotency_key`, raises before any request.

| SDK method                                                                 | HTTP                                    | Returns                                  |
| -------------------------------------------------------------------------- | --------------------------------------- | ---------------------------------------- |
| `catalogue.list_stores(*, limit, cursor)`                                  | `GET /api/stores`                       | `StorefrontPage[StorefrontStore]`        |
| `catalogue.get_store(store_id)`                                            | `GET /api/stores/{storeId}`             | `StorefrontStore`                        |
| `catalogue.list_branches(store_id, *, limit, cursor)`                      | `GET .../branches`                      | `StorefrontPage[StorefrontBranch]`       |
| `catalogue.list_products(store_id, *, limit, cursor, q, category, tags, ids, updated_since, currency)` | `GET .../products` | `StorefrontPage[StorefrontProduct]` |
| `catalogue.get_product(store_id, id_or_slug, *, currency)`                 | `GET .../products/{idOrSlug}`           | `StorefrontProduct`                      |
| `catalogue.list_offers(store_id, *, limit, cursor, currency)`              | `GET .../offers`                        | `StorefrontPage[StorefrontOffer]`        |
| `catalogue.sync_products(store_id, body, *, idempotency_key)`              | `POST .../products/sync`                | `StorefrontProductSyncResult`            |
| `stock.list(store_id, branch_id, *, limit, cursor)`                        | `GET .../branches/{branchId}/stock`     | `StorefrontPage[StorefrontBranchStock]`  |
| `stock.set(store_id, branch_id, rows, *, idempotency_key)`                 | `PUT .../branches/{branchId}/stock`     | `StorefrontStockPushResult`              |
| `shoppers.send_code(store_id, body)`                                       | `POST .../shoppers/login-code`          | `StorefrontLoginCodeSent`                |
| `shoppers.verify(store_id, body)`                                          | `POST .../shoppers/verify`              | `StorefrontShopperSession`               |
| `shoppers.me(store_id, *, shopper_token, limit, cursor)`                   | `GET .../shoppers/me`                   | `StorefrontShopper`                      |
| `shoppers.sign_out(store_id, *, shopper_token)`                            | `POST .../shoppers/sign-out`            | `StorefrontSignedOut`                    |
| `orders.quote(store_id, body, *, shopper_token=None)`                      | `POST .../quote`                        | `StorefrontBagQuote`                     |
| `orders.create(store_id, body, *, shopper_token, idempotency_key)`         | `POST .../orders`                       | `StorefrontOrderPlaced`                  |
| `orders.get(store_id, order_id, *, shopper_token=None)`                    | `GET .../orders/{orderId}`              | `StorefrontOrder`                        |
| `orders.list(store_id, *, updated_since, limit, cursor)`                   | `GET .../orders`                        | `StorefrontPage[StorefrontOrderListItem]` |
| `price_offers.bounds(store_id, *, variant_id?, product_id?, quantity, shopper_token)` | `GET .../price-offers/bounds` | `StorefrontPriceOfferBounds` |
| `price_offers.make(store_id, body, *, shopper_token, idempotency_key)`    | `POST .../price-offers`                 | `StorefrontPriceOffer`                   |
| `price_offers.list(store_id, *, shopper_token, limit?, cursor?)`          | `GET .../price-offers`                  | `StorefrontPage[StorefrontPriceOffer]`   |
| `price_offers.get(store_id, offer_id, *, shopper_token)`                  | `GET .../price-offers/{offerId}`        | `StorefrontPriceOffer`                   |
| `price_offers.accept` / `counter` / `decline` / `withdraw`                | `POST .../price-offers/{offerId}/...`   | `StorefrontPriceOffer`                   |
| `returns.get(store_id, order_id, *, shopper_token)`                        | `GET .../orders/{orderId}/return`       | `StorefrontReturn`                       |
| `returns.quote(store_id, order_id, body, *, shopper_token)`                | `POST .../orders/{orderId}/return/quote` | `StorefrontReturnQuote`                 |
| `returns.book(store_id, order_id, body, *, shopper_token, idempotency_key)` | `POST .../orders/{orderId}/return`     | `StorefrontReturn`                       |

A product's `condition` is `NEW`, `USED`, or `None` when the store has not said. In `catalogue.sync_products`, leave it out to keep it, or send `None` to clear it.

A store that is suspended, inactive or switched off answers `403 STORE_NOT_TRADING` (`is_waysdrop_error(err, "STORE_NOT_TRADING")`). These calls still work: `catalogue.list_stores`, `shoppers.me`, `shoppers.sign_out`, `orders.get`, `orders.list`, `returns`, and reading price offers.

```python
import uuid
from waysdrop import WaysdropClient, is_waysdrop_error

sf = WaysdropClient(api_key).storefront
store_id = "0193b2f4-0000-7000-8000-00000000b001"

# Stock: send `expected` (the count you read) so a sale on Waysdrop since then is never undone.
pushed = sf.stock.set(
    store_id, store_id, [{"sku": "BX-M-BLK", "available": 7, "expected": 5}], idempotency_key=str(uuid.uuid4())
)
for row in pushed["items"]:
    if row["status"] == "CONFLICT":
        ...  # row["index"]: Waysdrop's count is now row["available"]; read again

# Sign the shopper in, quote, order.
sent = sf.shoppers.send_code(store_id, {"phone": "+2348000000000", "shopperIp": request_ip})
session = sf.shoppers.verify(store_id, {"phone": "+2348000000000", "loginId": sent["loginId"], "code": code})
token = session["shopperToken"]

items = [{"variantId": "0193b2f4-0000-7000-8000-00000000e301", "quantity": 1}]
delivery = {"method": "DELIVERY", "address": {"address": "1 Example Road, Ikeja"}, "speed": "STANDARD"}
quote = sf.orders.quote(store_id, {"items": items, "delivery": delivery}, shopper_token=token)

checkout_key = str(uuid.uuid4())  # one per checkout, reused on every retry
try:
    placed = sf.orders.create(
        store_id,
        {
            "items": items,
            "delivery": delivery,
            "expectedTotalMinor": quote["expectedTotalMinor"],
            "currency": quote["currency"],
            "returnUrl": "https://shop.example/thanks",
            "cancelUrl": "https://shop.example/bag",
        },
        shopper_token=token,
        idempotency_key=checkout_key,
    )
    # send the shopper to placed["paymentUrl"]; on return, read the order: the return is not proof of payment
except Exception as err:
    if is_waysdrop_error(err, "TOTAL_CHANGED"):
        ...  # quote again and show the new total
    else:
        raise
```

**Sign-in.** A shopper token ends 30 minutes after its last use (`expiresAt`), and at the latest 2 hours after sign-in (`sessionEndsAt`). It never changes. On staging the code is always `000000`. When the shopper signs out of your site, end the token:

```python
from waysdrop import WaysdropError

try:
    sf.shoppers.sign_out(store_id, shopper_token=token)
except WaysdropError as err:
    # SHOPPER_TOKEN_INVALID: it had ended already. Anything else: it may still work, so send it again.
    if err.code != "SHOPPER_TOKEN_INVALID":
        raise
```

**Orders you missed.** Webhooks tell you when an order changes. If your server was down, ask for what changed since your last good read:

```python
from datetime import datetime, timedelta, timezone

started = datetime.now(timezone.utc)
updated_since = last_read_at - timedelta(minutes=1)  # a minute back, so nothing is missed
cursor = None
while True:
    # Same `updated_since` on every page.
    orders = sf.orders.list(store_id, updated_since=updated_since, limit=50, cursor=cursor)
    for order in orders["items"]:
        save_order(order)  # an order can come twice: save by order["orderId"]
    cursor = orders["page"]["nextCursor"]
    if cursor is None:
        break
last_read_at = started
```

It lists the orders of the store and its branches placed with any of your account's API keys, newest first, without anything about the shopper.

**Match the payment.** `orders.create` gives a `checkoutId` and a `paymentReference`. Save them: the shopper comes back to your `returnUrl` with `?ref=<paymentReference>`, and orders carry both. Coming back is not proof of payment.

**Sell from a branch.** The store's own product ids sell from the main store. To sell from a branch, quote and order with the ids of its stock row:

```python
rows = sf.stock.list(store_id, branch_id)["items"]  # one page: follow nextCursor for more
row = next((r for r in rows if r["sku"] == "BX-M-BLK" and r["stockState"] != "SOLD_OUT"), None)
if row is not None:
    variant_id = row.get("branchVariantId")  # None for a product without variants
    if variant_id:
        item = {"variantId": variant_id, "quantity": 1}
    else:
        item = {"productId": row["branchProductId"], "quantity": 1}
    from_branch = sf.orders.quote(store_id, {"items": [item]})
```

**When a call fails.** Every refusal is a `WaysdropError`: branch on `err.code`, and for a code you don't know go by `err.status_code`.

```python
try:
    sf.orders.quote(store_id, {"items": items, "delivery": delivery})
except WaysdropError as err:
    for problem in err.errors:  # each wrong field of a VALIDATION_FAILED
        log.warning("%s: %s", problem["field"], problem["message"])
    # next_step is for you and your team: never show it to a shopper.
    log.warning("%s %s %s (%s) call %s", err.status_code, err.code, err, err.next_step, err.correlation_id)
```

`STOREFRONT_ERROR_STATUS` lists the Storefront codes with their status, `COMMON_ERROR_STATUS` those any `/api/*` call can return, `PAYMENT_ERROR_STATUS` those of `create_payment_checkout`, `DELIVERY_REQUEST_ERROR_STATUS` those only `create_delivery_request` returns, `CANCEL_DELIVERY_ERROR_STATUS` and `COLLECTION_LINK_ERROR_STATUS` those of cancelling and of the collection link, and `WEBHOOK_ERROR_STATUS` those of `client.webhooks`:

| Status | `err.code` | What to do |
| ------ | ---------- | ---------- |
| 400 | `VALIDATION_FAILED` | Fix the fields in `err.errors`. It is empty when no single field is wrong, such as a body that is not JSON: read the message. |
| 401, 403 | `API_KEY_...`, `SECRET_KEY_IN_BROWSER` | The key is missing, wrong, expired, switched off or not allowed here. `err.next_step` says what to do. |
| 402 | `API_BILLING_UNPAID` | Top up your merchant wallet. |
| 403 | `API_KEY_STORE_SUSPENDED` | Waysdrop suspended a store of your account. Contact support. The same key works again when the suspension ends. |
| 409 | `IDEMPOTENCY_KEY_REUSED` | This key was used with another body. Nothing was done. To retry, send the first body again; for something new, use a new key. |
| 422 | `PAYMENT_UNAVAILABLE` | We can't open a payment page for this amount or country. Nothing was created or charged. |
| 413, 415 | `PAYLOAD_TOO_LARGE`, `UNSUPPORTED_MEDIA_TYPE` | Change the request. Sending it again does not help. |
| 429 | `RATE_LIMITED`, `QUOTA_EXCEEDED`, and the Storefront's limits | Wait `err.retry_after_seconds`. Only a `PRICE_OFFER_LIMIT` with `err.details["limit"]` `TOO_MANY_LIVE` has none: an open offer must be answered or withdrawn first. |
| 503 | `MAINTENANCE` | Nothing was done. Send it again after `err.retry_after_seconds`, with the same idempotency key. |
| 503 | `SERVICE_BUSY` | The problem is on our side. Keep the shopper token, and try again after `err.retry_after_seconds`, with the same idempotency key. |

`err.next_step` is always there on a refused key, a 429, `MAINTENANCE` and `SERVICE_BUSY`. Log `err.correlation_id`, and send it to Waysdrop support when you need help. Nothing is retried for you. `PRICING_UNAVAILABLE` is 503 on a Storefront quote, order or price offer (try again in a moment), and 422 on deliveries and return quotes (the route can't be priced).

- **One thing per request shape** (for a type checker; the SDK sends what you give it): a stock row names one of `sku`, `variantId` and `productId` (the server answers `ONE_IDENTIFIER` otherwise); a bag item is a `variantId` (with an optional `productId`) or a `productId` alone; a delivery is `StorefrontDeliveryNow` (no date or slot), `StorefrontDeliveryScheduled` (`date` and `slot`) or `StorefrontPickup` (`branchId` and `notes` only); a sign-in contact is exactly one of `phone` and `email`.
- **Row results are not errors:** `stock.set` and `catalogue.sync_products` answer 200 even when rows fail; read each row's `status` and `error`.
- **Webhooks (v2):** `STOREFRONT_WEBHOOK_EVENT_TYPES` (`product.updated`, `product.deleted`, `inventory.updated`, `offer.updated`, `store.updated`, `price_offer.updated`). After you verify the signature of the raw body, `is_storefront_webhook_event(event, "inventory.updated")` narrows a parsed event (a type check only). An `inventory.updated` id is `<branchId>:<item id>`, not a UUID. On `store.updated`, read every list in `data["object"]["reload"]` again.

### Wallet & payments

| Method                                     | HTTP                                            | Returns                   |
| ------------------------------------------ | ----------------------------------------------- | ------------------------- |
| `get_wallet(currency=)`                    | `GET /api/wallet`                               | `MerchantWallet`          |
| `create_payment_checkout(body, currency=)` | `POST /api/payments/checkout`                   | `PaymentCheckoutResponse` |
| `get_payment_by_external_reference(ref)`   | `GET /api/payments/by-external-reference/{ref}` | deposit summary           |

Pass `externalReference` in the checkout / delivery request body for idempotent reconciliation.

```python
checkout = client.create_payment_checkout(
    {
        "amount": 10000,
        "customerEmail": "customer@example.com",
        "externalReference": "order-123",
    },
    currency="NGN",
)
# Send the payer to checkout["checkout_url"].
# checkout["credit"]: what your wallet gets, for example {"minor": "1000000", "currency": "NGN"} (NGN 10,000.00).
payment = client.get_payment_by_external_reference("order-123")
```

Leave `callbackUrl` out: only Waysdrop's own pages are accepted there. After paying, the payer sees Waysdrop's own "paid" page.

Two errors to expect, both 422, and nothing was charged: `PAYMENT_UNAVAILABLE` (we can't open a payment page for this amount or country) and `TOP_UP_OVER_MAXIMUM` (too much for one payment: `err.details["maximum"]` has the most you can ask for).

### FX

| Method                                                 | HTTP                     | Returns                   |
| ------------------------------------------------------ | ------------------------ | ------------------------- |
| `get_exchange_rate(from_currency, to_currency)`        | `GET /api/exchange-rate` | `ExchangeRateResponse`    |
| `convert_currency(amount, from_currency, to_currency)` | `GET /api/convert`       | `ConvertCurrencyResponse` |

---

## Webhooks

```python
from waysdrop import verify_signature, parse_webhook, is_webhook_event

raw = request.body  # bytes, unchanged
if not verify_signature(raw, request.headers.get("x-waysdrop-signature"), api_key):
    raise PermissionError("invalid signature")

envelope = parse_webhook(raw)
if is_webhook_event(envelope, "p2p.delivery.created"):
    tracking_id = envelope["data"]["trackingId"]
```

### Set up webhooks

A webhook is a message Waysdrop sends to your server when something happens, such as a delivery being collected. An **endpoint** is the address of yours it goes to. Set them up here, with `client.webhooks`, or in the dashboard. (The functions above and below check the signature of what you receive.) Secret key only; none of these calls is billed. `AsyncWaysdropClient` has the same calls, awaited.

| SDK method                                                   | HTTP                                             | Returns                  |
| ------------------------------------------------------------ | ------------------------------------------------ | ------------------------ |
| `webhooks.list_event_types()`                                | `GET /v2/webhooks/event-types`                   | `WebhookEventCatalogue`  |
| `webhooks.create_endpoint(body)`                             | `POST /v2/webhooks/endpoints`                    | `WebhookEndpointCreated` |
| `webhooks.list_endpoints()`                                  | `GET /v2/webhooks/endpoints`                     | `WebhookEndpointList`    |
| `webhooks.get_endpoint(endpoint_id)`                         | `GET /v2/webhooks/endpoints/{id}`                | `WebhookEndpoint`        |
| `webhooks.update_endpoint(endpoint_id, body)`                | `PATCH /v2/webhooks/endpoints/{id}`              | `WebhookEndpointUpdated` |
| `webhooks.delete_endpoint(endpoint_id)`                      | `DELETE /v2/webhooks/endpoints/{id}`             | `WebhookEndpointDeleted` |
| `webhooks.rotate_secret(endpoint_id, expires_in_seconds=)`   | `POST /v2/webhooks/endpoints/{id}/secret/rotate` | `WebhookSecretRotated`   |
| `webhooks.ping(endpoint_id)`                                 | `POST /v2/webhooks/endpoints/{id}/ping`          | `WebhookPingSent`        |
| `webhooks.list_deliveries(endpoint_id, limit=, cursor=, status=, event_type=)` | `GET /v2/webhooks/endpoints/{id}/deliveries` | `WebhookDeliveryPage` |
| `webhooks.replay(endpoint_id, {"from", "to", "types", "scope"})` | `POST /v2/webhooks/endpoints/{id}/replay`    | `WebhookReplayQueued`    |
| `webhooks.get_delivery(delivery_id)`                         | `GET /v2/webhooks/deliveries/{id}`               | `WebhookDeliveryDetail`  |
| `webhooks.resend_delivery(delivery_id)`                      | `POST /v2/webhooks/deliveries/{id}/resend`       | `WebhookDelivery`        |

```python
# 1. Add your address. Save the secret now: it is never shown again. Don't log the answer.
created = client.webhooks.create_endpoint(
    {
        "url": "https://shop.example/webhooks/waysdrop",
        "enabledEvents": ["delivery.collected", "delivery.delivered"],  # or ["*"] for everything
        "description": "Order updates",
    }
)
save_secret(created["secret"])  # your own function
endpoint_id = created["endpoint"]["id"]

# 2. Send a test event, and see how it went.
delivery_id = client.webhooks.ping(endpoint_id)["deliveryId"]
delivery = client.webhooks.get_delivery(delivery_id)
# "pending" for the first moments
print(delivery["status"], delivery["responseStatus"], delivery["errorCode"])
```

`create_endpoint` is not safe to repeat: every call makes an endpoint. When an answer got lost, look in `list_endpoints` first. An account can have 16.

**Your server was down?** Send the events of that time again, up to 28 days back and 7 days per call:

```python
from datetime import datetime, timedelta, timezone

to = datetime.now(timezone.utc)
since = to - timedelta(days=1)
while since is not None:
    queued = client.webhooks.replay(endpoint_id, {"from": since, "to": to, "scope": "undelivered"})
    since = queued["nextFrom"]  # not None: there is more
```

`scope: "undelivered"` sends only what your address never accepted. Your server can still get an event twice: skip an `event.id` you already handled.

**An endpoint can switch itself off:** when your address answers 410, or accepts nothing for 3 days. `disabledReason` says why. Switch it on with `update_endpoint(endpoint_id, {"status": "enabled"})`, then replay what you missed.

**Errors.** `WEBHOOK_ERROR_STATUS` lists them. When the key is refused, `err.code` is a general `UNAUTHENTICATED` or `FORBIDDEN`, and `err.reason` has the exact one, such as `API_KEY_EXPIRED`:

```python
from waysdrop import WaysdropError, is_waysdrop_error

try:
    client.webhooks.create_endpoint({"url": "http://shop.example/hook", "enabledEvents": ["*"]})
except WaysdropError as err:
    if not is_waysdrop_error(err, "WEBHOOK_URL_INVALID"):
        raise
    print(err.reason)  # "NOT_HTTPS"
```

### Webhooks v2 (`Waysdrop-Signature`)

v2 deliveries are signed per endpoint: the header is `t=<unix seconds>,v1=<hex>[,v1=<hex>]`, where `v1` is the lowercase hex HMAC-SHA256 (key: the whole `whsec_...` secret string, prefix included) of `"<t>.<raw body>"`. Verify the **raw** request body (the exact bytes received), never a re-serialised object.

```python
from waysdrop import WebhookSignatureError, construct_webhook_event_v2

try:
    event = construct_webhook_event_v2(
        request.body,  # bytes, unchanged
        request.headers.get("Waysdrop-Signature"),
        [os.environ.get("WAYSDROP_WEBHOOK_SECRET"), os.environ.get("WAYSDROP_WEBHOOK_SECRET_PREVIOUS")],
    )
except WebhookSignatureError as err:
    # err.reason: MISSING_HEADER, NO_SECRETS, MALFORMED_HEADER,
    # TIMESTAMP_OUT_OF_TOLERANCE, SIGNATURE_MISMATCH or INVALID_JSON
    return Response(status=400)
```

- `verify_webhook_v2(raw_body, header, secret_or_secrets, *, tolerance_seconds=300, now=None)` only verifies; `construct_webhook_event_v2` verifies, then parses the body (`INVALID_JSON` when it is signed but not JSON).
- Pass every live secret during a rotation (`client.webhooks.rotate_secret` makes one; current and previous): the header carries one `v1` per active secret, and every secret is compared with every `v1` in constant time. Empty or unset secrets are skipped (none left is `NO_SECRETS`).
- The timestamp must be within `tolerance_seconds` (default 300, both past and future). `now` returns unix **seconds**, for tests. A bad option raises `ValueError`, never passes.
- The error message never contains the body, the header, a signature or a secret. Do not log them either.
- `is_webhook_signature_error(err, reason=None)` checks the type and optionally the reason. The legacy `verify_signature` is unchanged.
- **Money in order events:** on `order.*`, `subtotal`, `deliveryFee` and `total` are in US dollars, and so is `amount` on `payment.*`. `charge` is the money in the shopper's currency: what they pay, or on a refund what they got back. It can be null or missing on an older order.

---

## Courier API (run a courier company)

For companies whose riders deliver on Waysdrop: get job requests, accept them, choose the rider, finish each stop. It has its own import, its own client and its own key. Nothing here uses the Partner API client.

```python
import os

from waysdrop.courier import CourierClient

courier = CourierClient(os.environ.get("WAYSDROP_COURIER_KEY"))

account = courier.get_courier_account()
print(account["company"]["name"], account["livemode"])
```

The company's owner makes the key on the courier website, under **API**. **The key decides everything:** `wsc_test_…` works with practice jobs, `wsc_live_…` with real ones. Going live means changing the key, nothing else. Keep it on your server, and never put it in an app or a web page.

| Argument      | Default                    | Meaning                                                                             |
| ------------- | -------------------------- | ----------------------------------------------------------------------------------- |
| `api_key`     | required                   | Your courier key                                                                    |
| `timeout`     | `30.0`                     | How long one try may take, in seconds                                               |
| `max_retries` | `2`                        | How often a call is sent again, when that is [safe](#retries-and-idempotency)        |
| `base_url`    | `https://api.waysdrop.com` | Another address, for example your own test server                                   |
| `client`      | a new `httpx.Client`       | Your own, for example for a proxy. You close it yourself                            |

The client keeps connections open: make one and reuse it, and close it with `courier.close()` or use it in a `with` block.

### One rule for every method

A method has the name of the API's operation in snake case, and takes: **the ids in the path, then the body, then keywords** for filters and options. So when a guide or an error says "use `getPickupCode`", the method is `get_pickup_code`. It returns the answer's `data`.

Bodies and answers are plain dicts with the API's own field names (`riderId`, `nextStopId`). Each one has a `TypedDict` in `waysdrop.courier`, so your editor offers the fields and says what they mean. Filters keep the API's names too: `list_jobs(riderId=rider_id)`.

| Work     | Methods                                                                                                                              |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Your key | `get_courier_account`                                                                                                                |
| Jobs     | `list_job_requests`, `accept_job`, `decline_job`, `assign_job`, `list_jobs`, `get_job`                                               |
| Stops    | `start_stop`, `arrive_at_stop`, `get_pickup_code`, `upload_proof`, `complete_stop`, `fail_stop`                                      |
| Riders   | `list_riders`, `invite_rider`, `get_rider`, `update_rider`, `remove_rider`, `send_rider_locations`                                   |
| Vehicles | `list_vehicle_types`, `upload_vehicle_photo`, `add_vehicle`, `list_vehicles`, `get_vehicle`, `update_vehicle`, `remove_vehicle`      |
| Practice | `create_practice_job`, `play_practice_event`, `list_practice_events`                                                                 |

Options, on every call: `timeout` (seconds), `stop` (a `threading.Event`; [see below](#stopping-a-call)) and `correlation_id` (your own id for the call). Writes also take `idempotency_key`.

Money is a whole number of minor units as text, with its currency: `{"amountMinor": "150000", "currency": "NGN"}` is 1,500.00 naira. Times are UTC, ISO 8601.

### Run a practice job

With a test key you can do the whole flow alone. Nobody is rung and no money moves.

```python
job_id = courier.create_practice_job({"scenario": "simple"})["jobId"]

# The request, with the riders who can take it.
request = courier.get_job(job_id)
assert request["object"] == "job_request"
rider_id = request["offers"][0]["riderId"]

courier.accept_job(job_id, {"riderId": rider_id})

# Now it is a job, with addresses, and `nextStopId` to work on.
job = courier.get_job(job_id)
if job["object"] == "job" and job["nextStopId"]:
    courier.arrive_at_stop(job["nextStopId"], {"riderId": rider_id, "location": job["practice"]["standHere"]})
```

[`examples/courier/practice_job.py`](examples/courier/practice_job.py) goes on to the end: the pickup code, every drop-off, and the events your system would get.

### Lists

A list can be read in two ways. Nothing is sent until you do one of them.

```python
# Every item. The next page is fetched when you get there.
for job in courier.list_jobs(state="PAST"):
    print(job["id"], job["status"])

# One page.
page = courier.list_jobs(limit=50).page()
next_cursor = page["page"]["nextCursor"]  # None on the last page
```

### Photos

`file` can be `bytes`, a binary file (opened with `"rb"`) or a `pathlib.Path`. JPG, PNG, WebP or AVIF, up to 9 MB.

```python
from pathlib import Path

proof = courier.upload_proof(
    {"riderId": rider_id, "stopId": stop_id, "kind": "PHOTO", "file": Path("handover.jpg")}
)
courier.complete_stop(
    stop_id, {"riderId": rider_id, "location": location, "code": code, "proofIds": [proof["id"]]}
)
```

A plain text is refused on purpose: a path that comes from someone else could read any file on your server.

### Retries and idempotency

Every write is sent with an `Idempotency-Key`, so Waysdrop never does it twice. The client makes one for each call and uses the same one when it tries again.

| What happened                                                  | Sent again?                                                                           |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| No connection, or no answer in time                            | Yes                                                                                   |
| `429`, or `503` `SERVICE_BUSY`                                 | Yes, after `Retry-After`. If that is over a minute, you get the error at once          |
| `500` `INTERNAL_ERROR`, or a proxy's `500`, `502`, `503`, `504` | Yes                                                                                   |
| `409` `IDEMPOTENCY_REQUEST_IN_PROGRESS` (our own first try)     | Yes                                                                                   |
| Anything else                                                  | No. That includes `CODE_UNAVAILABLE`: the receiver has a new code, so ask for it       |

The wait is `Retry-After` (or half a second), doubled each time, at most a minute, plus a random part of a second.

To be able to repeat an action after your program restarts, make the key yourself and save it first:

```python
import uuid

idempotency_key = str(uuid.uuid4())  # save it with the action, then:
courier.accept_job(job_id, {"riderId": rider_id}, idempotency_key=idempotency_key)
```

A failed write has the key it used in `err.idempotency_key`. After `REQUEST_TIMED_OUT`, `CONNECTION_FAILED`, `INTERNAL_ERROR` or `IDEMPOTENCY_REQUEST_IN_PROGRESS`, send the same call with that key.

`send_rider_locations` has no key: sending a position twice does no harm. Send `capturedAt`, so a late one is not taken for a new one.

### When a call fails

Every failure is a `CourierError`. Branch on `code`, never on `message`:

```python
from waysdrop.courier import CourierError

try:
    courier.complete_stop(stop_id, {"riderId": rider_id, "location": location, "code": code})
except CourierError as err:
    if err.code == "CODE_INVALID":
        print("Ask again. Tries left:", err.details.get("attemptsLeft"))
    else:
        print(err.code, err.next_step, err.correlation_id)
```

| Field                 | Meaning                                                                               |
| --------------------- | ------------------------------------------------------------------------------------- |
| `code`                | The stable name. `COURIER_ERRORS` lists them all, with what each means and what to do  |
| `message`             | What went wrong, for people                                                           |
| `next_step`           | What to do now                                                                        |
| `status_code`         | The HTTP status. `None` when there was no answer                                      |
| `details`             | More for your code, such as `errors` (each wrong field), `attemptsLeft` or `reason`    |
| `correlation_id`      | The id of this call. Log it, and send it to support                                   |
| `retry_after_seconds` | How long to wait, when Waysdrop said so                                               |
| `idempotency_key`     | The key of this write, to send the same action again                                  |
| `operation`           | The API's name of the method you called, such as `acceptJob`                          |

Three codes come from the SDK itself: `CONNECTION_FAILED`, `REQUEST_TIMED_OUT` and `UNEXPECTED_RESPONSE` (something else answered, such as a proxy). A mistake in the call, such as an empty id, is a `ValueError` or `TypeError`, and nothing is sent. An error never contains your key.

**New values can appear.** A newer API can send a state, code or event this version does not know. You get it as it is, so always have an `else`.

### Stopping a call

Give a call a `threading.Event`, and set it from another thread (a shutdown handler, for example). The call raises `CourierCallStopped`, also while it waits between tries. A request already on its way may still have happened: repeat it with the `idempotency_key` on the exception.

```python
import threading

from waysdrop.courier import CourierCallStopped

stop = threading.Event()  # call stop.set() elsewhere
try:
    courier.accept_job(job_id, {"riderId": rider_id}, stop=stop)
except CourierCallStopped as stopped:
    print("Stopped. Repeat with", stopped.idempotency_key)
```

### asyncio

`AsyncCourierClient` has the same methods, awaited. There is no `stop`: cancel the task, as with any coroutine. A write you may cancel needs your own `idempotency_key`.

```python
import os

from waysdrop.courier import AsyncCourierClient

async with AsyncCourierClient(os.environ.get("WAYSDROP_COURIER_KEY")) as courier:
    account = await courier.get_courier_account()
    async for request in courier.list_job_requests():
        print(request["id"])
    page = await courier.list_jobs().page()
```

### Courier webhooks

```python
import os

from flask import Flask, request

from waysdrop.courier import WebhookSignatureError, construct_courier_event

app = Flask(__name__)
# Anyone can post here, and the body is read before the signature is checked.
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024


@app.post("/webhooks/waysdrop")
def waysdrop_webhook():
    try:
        event = construct_courier_event(
            request.get_data(),  # the raw bytes, not request.json
            request.headers.get("Waysdrop-Signature"),
            [
                os.environ.get("WAYSDROP_WEBHOOK_SECRET"),
                os.environ.get("WAYSDROP_WEBHOOK_SECRET_PREVIOUS"),  # only while you replace the secret
            ],
        )
    except WebhookSignatureError:
        return "", 400
    save_once(event["id"], event)  # your own queue or database; the same event can come twice
    return "", 200  # within 10 seconds, then do the work
```

`event` is one of ten types (`COURIER_EVENT_TYPES`), `ping` included. Branch on `event["type"]`, and `event["data"]["object"]` has that event's fields. Events carry ids and states, never customer details: read the job with `get_job` and work with that. Always pass the raw bytes, not parsed JSON. A message more than 5 minutes old is refused.

The test button on the courier website sends `ping`: answer 2xx and do nothing else. Its `livemode` follows the address, so one sent to a live address has `livemode: True`. A type this version does not know still comes through: answer it 2xx too.

---

## Types

Import from `waysdrop`: `AccountSummary`, `PricingResponse`, `DeliveryDetail`, `WebhookEnvelope`, `WebhookEventName`, etc.

---

## OAuth (Sign in with Waysdrop)

Import from `waysdrop.oauth`. Client IDs: `wdo_live_<32 hex>` / `wdo_staging_<32 hex>`. Confidential apps pass `client_secret` (`wdos_…`).

| Method                                       | Description          |
| -------------------------------------------- | -------------------- |
| `get_discovery()`                            | OpenID configuration |
| `build_authorize_url(scope=, state=, pkce=)` | Authorization URL    |
| `exchange_code(code, code_verifier=)`        | Code → tokens        |
| `refresh_token(refresh_token)`               | Refresh access token |
| `revoke_token(token)`                        | Revoke token         |
| `get_user_info(access_token)`                | User profile         |

PKCE: `generate_pkce_pair()`, `generate_code_verifier()`, `generate_code_challenge()`.

```python
from waysdrop.oauth import OAuthClient, generate_pkce_pair

oauth = OAuthClient(
    "wdo_staging_…",
    "https://example.com/oauth/callback",
    client_secret="wdos_…",  # confidential apps only
)
pkce = generate_pkce_pair()
url = oauth.build_authorize_url(state="csrf", pkce=pkce)
# Redirect → on callback:
tokens = oauth.exchange_code(code, code_verifier=pkce["code_verifier"])
user = oauth.get_user_info(tokens["access_token"])
```

OAuth responses are raw JSON (not the Partner API envelope). Errors raise `OAuthError`.

See `examples/oauth/` and [OAuth docs](https://www.waysdrop.com/doc/get-started/oauth) (for partners: sign in with your Waysdrop account and ask for access).

---

## License

MIT
