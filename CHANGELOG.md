# Changelog

## Unreleased

Nothing you wrote for 2.6.0 has to change.

- **Who brings a delivery.** `delivery.*` webhooks have a new field, `method`: `courier`, `warehouse`, `store`, or null (a store order not accepted yet, one the shopper collects, or one from before the field). With `store`, the store brings the order itself: `courier` is null and `delivery.assigned` is not sent. New values can be added, so keep a default branch. Type: `DeliveryMethod`, for `event["data"]["object"]["method"]`.

## 2.6.0 (API 3.1.0) - 2026-12-29

Nothing you wrote for 2.5.0 has to change. Everything is on `WaysdropClient` and `AsyncWaysdropClient`.

- **Set up webhooks from code.** `client.webhooks`: `list_event_types`, `create_endpoint`, `list_endpoints`, `get_endpoint`, `update_endpoint`, `delete_endpoint`, `rotate_secret`, `ping`, `list_deliveries`, `get_delivery`, `resend_delivery` and `replay`. Choose which address of yours gets which events, see what was sent, and send it again up to 28 days back. Secret key only; none of it is billed. The answers with a secret are plain dicts: don't log them.
- **Upload package photos.** `client.upload_images(files)` takes 1 to 7 images (bytes, a binary file or a `pathlib.Path`) and gives back an address for each, to use as a package's `image`. A file over 9 MB, a HEIC photo, or a file that is not an image raises `ValueError` before anything is sent.
- **An idempotency key used again with another body is refused.** The API now answers 409 `IDEMPOTENCY_KEY_REUSED` on `create_delivery_request` too, as on `create_multi_stop_delivery`, and nothing is created or charged. Before, it gave the first delivery back. To retry, send the same body with the same key. For a new delivery, use a new key.
- **New error codes.** `API_KEY_STORE_SUSPENDED` in `COMMON_ERROR_STATUS`; `PAYMENT_UNAVAILABLE` and `CURRENCY_UNAVAILABLE` in `MULTI_STOP_ERROR_STATUS` (`create_delivery_request` returns them too). New lists: `PAYMENT_ERROR_STATUS` (`TOP_UP_OVER_MAXIMUM`, `PAYMENT_UNAVAILABLE`), `CANCEL_DELIVERY_ERROR_STATUS` and `WEBHOOK_ERROR_STATUS`.
- `err.errors` and `err.quota` are also filled where the API sends them in the other of its two places, as on `client.webhooks`. The wrong fields are then in `err.details["errors"]` too.
- **New or used.** `condition` on Storefront products and on `catalogue.sync_products`: `NEW`, `USED` or `None`.
- `credit` on `create_payment_checkout`: what your wallet gets when the payment is made.
- Fields the API already took, in the bodies you pass: `pinSource`, `gpsAccuracyM`, `gpsFixAt`, `landmark` and `deliveryInstructions` on an origin or destination; `courierIds`; `packageType` and `items` on `get_pricing`. `isStale` and `fromSnapshot` are typed on display amounts.
- Docs: leave `callbackUrl` out. Only Waysdrop's own pages are accepted there.

## 2.5.0 (API 3.1.0) - 2026-12-24

2.4.0 was not published on its own; its changes are in 2.5.0.

- **Courier API** as `CourierClient` and `AsyncCourierClient` in `waysdrop.courier`, for courier companies with their own `wsc_` key. All 29 operations, each with the operation's own name in snake case; practice jobs with a test key.
    - Every write gets an `Idempotency-Key`, the same one on each retry. Sent again, after `Retry-After`: lost connections, timeouts, `429`, `503` `SERVICE_BUSY`, `INTERNAL_ERROR`, `IDEMPOTENCY_REQUEST_IN_PROGRESS`, and a proxy's `500`, `502`, `503` or `504`.
    - `CourierError` with `code`, `next_step`, `status_code`, `details`, `correlation_id`, `retry_after_seconds` and `idempotency_key`; `COURIER_ERRORS`; `is_courier_error`.
    - Lists: `for job in courier.list_jobs()` for every item, `.page()` for one page.
    - `upload_proof` and `upload_vehicle_photo` take `bytes`, a binary file or a `pathlib.Path`.
    - `stop=threading.Event()` ends a call and its waits; asyncio tasks are cancelled as usual.
    - `construct_courier_event` checks a webhook and gives one of ten typed events, `ping` included.
    - The types are made from the API contract (`python contract/generate.py`), with its words as docstrings.
- **Fixes in the Partner, Storefront and OAuth clients:**
    - Redirects are never followed, also with your own `httpx` client that follows them: the key, client secret and tokens stay with Waysdrop. A 3xx raises `WaysdropError` or `OAuthError` with its status. `OAuthClient` used to return `{}` for one.
    - An answer that is not JSON (a proxy's HTML page) raises `WaysdropError` or `OAuthError` with the status, not a `JSONDecodeError`. `get_discovery` now raises `OAuthError`, not `httpx.HTTPStatusError`.
    - Printing, `vars()` and logging no longer show the API key or the client secret. A client that holds one can't be pickled.
    - A key, client secret, access token or shopper token with a space or line break raises `ValueError` before anything is sent.
    - An id in a path is encoded. An empty id, `.` or `..` raises `ValueError`; before, `cancel_delivery_request` and `delete_package` sent ids as they were, so one with `/` or `..` reached another route with your key.
    - A `base_url` or `issuer` that is not a full `http` or `https` address raises `ValueError` when the client is made, not on the first call. Before, the HTTP library put it in its error message. A key with a trailing line break was accepted.
    - Every call has a time limit (`timeout`), also with your own `httpx` client that has none.
- The package now has `py.typed`, so mypy and other type checkers read its type hints.
- **Price offers in the Storefront API.** `storefront.price_offers`: `bounds`, `make`, `list`, `get`, `accept`, `counter`, `decline`, `withdraw`, on both clients. A signed-in shopper offers your store a lower price on a product whose `takesPriceOffers` is true. Every call takes `shopper_token`; those that change something also take `idempotency_key` and need a phone sign-in. Your store answers in Waysdrop.
- **Buy at the agreed price.** `priceOfferId` on the items of `orders.quote` and `orders.create`, when the offer's `canOrder` is true. It is sold at the agreed price or refused (`PRICE_OFFER_UNAVAILABLE`), never at the full price instead. Quote lines and order items have `priceSource` (`LIST`, `OFFER`, `PRICE_OFFER`) and `priceOfferId`.
- **Webhook `price_offer.updated`**, typed (`StorefrontPriceOfferUpdatedEvent`).
- New error codes: `PRICE_OFFER_NOT_FOUND`, `PRICE_OFFER_CHANGED`, `PRICE_OFFER_REFUSED`, `PRICE_OFFER_LIMIT`, `PRICE_OFFER_UNAVAILABLE`, `PRICE_OFFER_IN_USE`.
- **Your orders, without a shopper.** `storefront.orders.list(store_id, updated_since=, limit=, cursor=)`: the orders of a store and its branches placed with any of your API keys, newest first. Use `updated_since` to catch up after your server was down.
- **Sign a shopper out.** `storefront.shoppers.sign_out(store_id, shopper_token=)` ends the token at once.
- **How long a sign-in lasts.** A shopper token ends 30 minutes after its last use, at the latest 2 hours after sign-in: `expiresAt` and `sessionEndsAt` on `shoppers.verify` and `shoppers.me`.
- **Sell from a branch.** Stock rows have `branchProductId` and `branchVariantId`: quote and order with them.
- **Match payments.** `checkoutId` and `paymentReference` on placed orders, order lists and orders.
- **Clearer errors.** `WaysdropError` has `errors` (each wrong field of a `VALIDATION_FAILED`), `next_step` and `correlation_id`, and `waysdrop_error_from` takes `correlation_id=`. `COMMON_ERROR_STATUS` lists the codes any `/api/*` call can return, and `DELIVERY_REQUEST_ERROR_STATUS` the two only `create_delivery_request` returns. `STOREFRONT_ERROR_STATUS` has every code a quote, an order, a sign-in or a price offer can answer; `PRICING_UNAVAILABLE` is 503 there, and 422 on deliveries and return quotes.
- **`create_delivery_request` answers are typed further:** `engine`, `payment` (`DeliveryRequestPayment`) and `quote["total"]`.
- **Deprecated:** `fx["source"]` of a wallet debit on `create_multi_stop_delivery`. It is still sent; don't use it.
- Also new on Storefront answers: `closedUntil` on stores and branches, `closedUntil` and `closedUntilLabel` on a quote's `opening`, `lon` on a branch's `location`, `kind` on a quote's offers and progress, and the refund states `DECLINED` and `NEEDS_SUPPORT`. A quote line issue's `reason` is typed as it is sent: `None` when it is not about a price offer.
- Docs: `STORE_NOT_TRADING` does not stop reads of orders, returns, price offers and `shoppers.me`.
- **`AsyncWaysdropClient` has every call of `WaysdropClient`**, `create_delivery_request` included, with the same names, arguments, errors and idempotency keys. It also works with `async with`. It had four.
- **Fix:** `get_exchange_rate` and `convert_currency` send `from`. They sent `from_`, so the API refused every call.
- **Fix:** `WaysdropError`, `OAuthError` and `WebhookSignatureError` can be pickled, so they survive a queue or another process.
- **Resend the collection link.** `resend_collection_link(delivery_id)` on both clients sends the pickup contact a new link to confirm the courier's code (`ResendCollectionLinkResponse`); error codes in `COLLECTION_LINK_ERROR_STATUS`.
- **Fix:** `AsyncWaysdropClient.get_account` and `list_fleet_types` add the client's `display_currency`, as `WaysdropClient` does. They left it out.

## 2.4.0 (API 3.1.0) - 2026-12-23

- **Safe retries on `create_delivery_request`.** The optional `idempotency_key=` sends `Idempotency-Key` on `POST /api/request`. Use one per delivery and send the same key on every retry: a repeat returns the first delivery and charges nothing again. Never reuse a key for another delivery. The key is `^[A-Za-z0-9_.:-]{1,255}$`, checked before any request, as on the other calls. Calls without a key are unchanged, and every one of them creates a delivery. A malformed key raises `ValueError` (`TypeError` when it is not a string).

## 2.3.0 (API 3.1.0) - 2026-12-21

- **Webhooks v2 verification:** `verify_webhook_v2(raw_body, header, secret_or_secrets, *, tolerance_seconds=300, now=None)` and `construct_webhook_event_v2(...)` (verify, then parse into `WebhookEventV2`) check the `Waysdrop-Signature` header (`t=<unix seconds>,v1=<hex>[,v1=<hex>]`) against the raw body with `hmac.compare_digest`. Several secrets are accepted for a rotation. A failure raises `WebhookSignatureError` with `.reason` (`MISSING_HEADER`, `NO_SECRETS`, `MALFORMED_HEADER`, `TIMESTAMP_OUT_OF_TOLERANCE`, `SIGNATURE_MISMATCH`, `INVALID_JSON`); bad options raise `ValueError`. Same algorithm and vectors as the Node SDK. `verify_signature` (the v1 API-key webhooks) is unchanged.

## 2.2.0 (API 3.1.0)

- **Storefront API** as `client.storefront` on `WaysdropClient` and `AsyncWaysdropClient`, grouped as `catalogue` (stores, branches, products, offers, product sync), `stock` (read, and set with `expected`), `shoppers` (sign-in code, verify, `me`), `orders` (quote, create, get) and `returns` (get, quote, book). `TypedDict`s for every request, response and row result (a stock row, a bag item, a delivery and a sign-in contact are unions of the valid shapes).
- The shopper token is passed per call (`shopper_token=`, sent as `X-Shopper-Token`); routes that need it raise before any request without one. `stock.set`, `catalogue.sync_products`, `orders.create` and `returns.book` need an `idempotency_key`, checked the same way.
- `STOREFRONT_ERROR_STATUS` (each Storefront `details.code` with its HTTP status). A store that is suspended, inactive or switched off is `403 STORE_NOT_TRADING` on every call except `catalogue.list_stores`.
- Storefront webhook v2 types: `STOREFRONT_WEBHOOK_EVENT_TYPES`, `StorefrontWebhookEvent` and `is_storefront_webhook_event`.
- Docs: `expected` on a stock row is compared with the listed `available` (min(product, variant) for a variant capped by its product), read under the lock, and a `CONFLICT` row carries that current figure. The offers list holds only live offers your store pays for (audiences `EVERYONE` and `PAST_BUYERS`), so a page can be short.

## 2.1.0 (API 3.0.0)

- **Multi-stop deliveries:** `quote_multi_stop_delivery(body)` (`POST /api/deliveries/quote`) and `create_multi_stop_delivery(body, *, idempotency_key, currency=None)` (`POST /api/deliveries`, `Idempotency-Key` required and checked before any request), on `WaysdropClient` and `AsyncWaysdropClient`. Strict request `TypedDict`s: a quote **or** stops, `WALLET` with `walletCurrency` or `CHECKOUT` with `callbackUrl`, `SCHEDULED` only with a `slot`, and a `CourierChoice` union that requires each mode's id.
- **Typed errors:** `RecipientPhoneRequiredError` (422 `RECIPIENT_PHONE_REQUIRED`, with `field`, `reason` and `dropoff_index`), `MULTI_STOP_ERROR_STATUS`, `is_waysdrop_error(err, code)`, and `WaysdropError.field`, `.reason` and `.retry_after_seconds` (from `Retry-After`). The async client now keeps the error `path` too.
- **Money:** `MoneyWire` / `MoneyInput` in integer minor units (strings), with `parse_minor_units` (to `int`) and `minor_units` (from `int`).
- **Reads:** `DeliveryDetail` gains `engine`, and on `V2` `stops` (`DeliveryStop`, the same object as `delivery.stop.*` webhooks), `planVersion` and `outcome` (`is_v2`). `ListDeliveriesResponse["data"]` is now `list[DeliveryListItem]` (the summary the API returns, with `engine` and `stopCount`); it was typed as `list[DeliveryDetail]`. `get_delivery` percent-encodes the id.
- **Type fixes to match the server:** `DeliveryType` is `P2P | ORDER | ERRAND` (`STORE` and `PERSONAL` never existed); `RouteType` is the server's enum (`INTRA_CITY` never existed; `INTER_REGION`, `INTER_CONTINENT` added); `DeliveryStatus` drops `ACCEPTED` and gains `REASSIGNING`, `PACKAGE_ASSIGNED`, `ORDER_*` and `AWAITING_CONFIRMATION`.
- **Fix: Python 3.9 and 3.10.** The package declares 3.9+ but imported `NotRequired` from `typing`, which has it only from 3.11, so `import waysdrop` failed on 3.9 and 3.10. It now comes from `typing_extensions` when `typing` lacks it, and `typing_extensions>=4.7.0` is a dependency on Python below 3.11 (`pyproject.toml`).
- `waysdrop.__version__` was stale (`1.2.0`); it now matches the package version.

## 2.0.0 (API 3.0.0)

- **Breaking:** package `size` is removed (`PackageSize` and `DeliveryPackage.size` are gone; the API answers a body carrying it with `400 PACKAGE_SIZE_REMOVED`).
- `create_or_update_package` takes a typed `CreatePackageBody | EditPackageBody`; create requires `weight: {"value", "unit"}` (`kg`, `g`, `lb`, `t` or `l`; 1 l counts as 0.98 kg).
- `DeliveryPackage.weightDetail`: the weight as entered.
- `WaysdropError.code`: the API's machine-readable code from `details.code`.

## 1.1.0

- OAuth submodule (`waysdrop.oauth`) — `OAuthClient`, PKCE, discovery, token, userinfo, revoke

## 1.0.1

- Comprehensive README with full API reference and examples
- Fix corrupted sync client method definitions

## 1.0.0

- Initial release: Partner API client (18 endpoints) + webhook verify/parse
- Typed response models and webhook event discriminated unions
