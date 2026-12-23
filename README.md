# waysdrop (Python SDK)

Official Waysdrop SDK for Python 3.10+.

Partner API (`/api/*`), webhook helpers, and **OAuth** (Sign in with Waysdrop). OAuth lives in `waysdrop.oauth` and is independent of the Partner API client.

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
    correlation_id="req-123",
) as client:
    account = client.get_account()
```

Async variant: `AsyncWaysdropClient` (currently exposes `get_account`, `list_fleet_types`, `quote_multi_stop_delivery` and `create_multi_stop_delivery`; extend as needed or use sync client for full coverage).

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

`err.code` is `details.code` (`MULTI_STOP_ERROR_STATUS` lists the multi-stop codes with their status), `err.field` and `err.reason` are `details.field` and `details.reason`, and `err.retry_after_seconds` comes from `Retry-After`. New codes can appear: fall back on `err.status_code`.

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

### Deliveries

| Method                                                        | HTTP                           | Returns                  |
| ------------------------------------------------------------- | ------------------------------ | ------------------------ |
| `create_delivery_request(body, currency=, idempotency_key=)` | `POST /api/request`            | `CreateDeliveryResponse` |
| `cancel_delivery_request(delivery_id)`                        | `POST /api/request/:id/cancel` | `CancelDeliveryResponse` |
| `list_deliveries(status=, search=, page=, limit=, currency=)` | `GET /api/deliveries`          | `ListDeliveriesResponse` |
| `get_delivery(delivery_id, currency=)`                        | `GET /api/deliveries/:id`      | `DeliveryDetail`         |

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
    idempotency_key=order.waysdrop_key,  # optional: one per delivery, the same on every retry
)
```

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

# 3. Book it within 15 minutes. One idempotency key per booking; reuse it on every retry.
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
| `orders.quote(store_id, body, *, shopper_token=None)`                      | `POST .../quote`                        | `StorefrontBagQuote`                     |
| `orders.create(store_id, body, *, shopper_token, idempotency_key)`         | `POST .../orders`                       | `StorefrontOrderPlaced`                  |
| `orders.get(store_id, order_id, *, shopper_token=None)`                    | `GET .../orders/{orderId}`              | `StorefrontOrder`                        |
| `price_offers.bounds(store_id, *, variant_id?, product_id?, quantity, shopper_token)` | `GET .../price-offers/bounds` | `StorefrontPriceOfferBounds` |
| `price_offers.make(store_id, body, *, shopper_token, idempotency_key)`    | `POST .../price-offers`                 | `StorefrontPriceOffer`                   |
| `price_offers.list(store_id, *, shopper_token, limit?, cursor?)`          | `GET .../price-offers`                  | `StorefrontPage[StorefrontPriceOffer]`   |
| `price_offers.get(store_id, offer_id, *, shopper_token)`                  | `GET .../price-offers/{offerId}`        | `StorefrontPriceOffer`                   |
| `price_offers.accept` / `counter` / `decline` / `withdraw`                | `POST .../price-offers/{offerId}/...`   | `StorefrontPriceOffer`                   |
| `returns.get(store_id, order_id, *, shopper_token)`                        | `GET .../orders/{orderId}/return`       | `StorefrontReturn`                       |
| `returns.quote(store_id, order_id, body, *, shopper_token)`                | `POST .../orders/{orderId}/return/quote` | `StorefrontReturnQuote`                 |
| `returns.book(store_id, order_id, body, *, shopper_token, idempotency_key)` | `POST .../orders/{orderId}/return`     | `StorefrontReturn`                       |

A store that is suspended, inactive or switched off answers `403 STORE_NOT_TRADING` on every call except `catalogue.list_stores` (`is_waysdrop_error(err, "STORE_NOT_TRADING")`).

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

- **One thing per request shape** (for a type checker; the SDK sends what you give it): a stock row names one of `sku`, `variantId` and `productId` (the server answers `ONE_IDENTIFIER` otherwise); a bag item is a `variantId` (with an optional `productId`) or a `productId` alone; a delivery is `StorefrontDeliveryNow` (no date or slot), `StorefrontDeliveryScheduled` (`date` and `slot`) or `StorefrontPickup` (`branchId` and `notes` only); a sign-in contact is exactly one of `phone` and `email`.
- **Row results are not errors:** `stock.set` and `catalogue.sync_products` answer 200 even when rows fail; read each row's `status` and `error`.
- **Errors:** `STOREFRONT_ERROR_STATUS` maps each `details.code` to its HTTP status; `err.retry_after_seconds` is the `Retry-After` of a 429.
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
payment = client.get_payment_by_external_reference("order-123")
```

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
- Pass every live secret during a rotation (current and previous): the header carries one `v1` per active secret, and every secret is compared with every `v1` in constant time. Empty or unset secrets are skipped (none left is `NO_SECRETS`).
- The timestamp must be within `tolerance_seconds` (default 300, both past and future). `now` returns unix **seconds**, for tests. A bad option raises `ValueError`, never passes.
- The error message never contains the body, the header, a signature or a secret. Do not log them either.
- `is_webhook_signature_error(err, reason=None)` checks the type and optionally the reason. The legacy `verify_signature` is unchanged.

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

See `examples/oauth/` and [OAuth docs](https://docs.waysdrop.com/get-started/oauth).

---

## License

MIT
