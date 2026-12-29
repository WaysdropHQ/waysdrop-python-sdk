import asyncio
import json
import pickle
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from waysdrop import (
    COMMON_ERROR_STATUS,
    DELIVERY_REQUEST_ERROR_STATUS,
    MULTI_STOP_ERROR_STATUS,
    STOREFRONT_ERROR_STATUS,
    STOREFRONT_WEBHOOK_EVENT_TYPES,
    AsyncWaysdropClient,
    RecipientPhoneRequiredError,
    WaysdropClient,
    WaysdropError,
    is_storefront_webhook_event,
    is_waysdrop_error,
)

API_KEY = "wsp_staging_" + "a" * 64
STORE = "0193b2f4-0000-7000-8000-00000000b001"
BRANCH = "0193b2f4-0000-7000-8000-00000000b002"
ORDER = "0193b2f4-0000-7000-8000-00000000f001"
TOKEN = "shopper-token-example"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "webhooks" / "v2"


def money(amount_minor: str, currency: str = "NGN") -> dict:
    return {"amountMinor": amount_minor, "currency": currency}


class Stub:
    """An httpx transport that answers `status` + `payload` (legacy envelope on 2xx) and records each request."""

    def __init__(self, status: int = 200, payload: Any = None, headers: Optional[dict] = None) -> None:
        self.requests: list[httpx.Request] = []
        self._status = status
        self._payload = {} if payload is None else payload
        self._headers = headers or {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        body = {"success": True, "message": "OK", "data": self._payload} if self._status < 300 else self._payload
        return httpx.Response(self._status, json=body, headers=self._headers)

    def client(self, **kwargs: Any) -> WaysdropClient:
        return WaysdropClient(API_KEY, client=httpx.Client(transport=httpx.MockTransport(self)), **kwargs)

    def async_client(self, **kwargs: Any) -> AsyncWaysdropClient:
        return AsyncWaysdropClient(API_KEY, client=httpx.AsyncClient(transport=httpx.MockTransport(self)), **kwargs)

    def lines(self) -> list[str]:
        return [f"{r.method} {r.url.path}" + (f"?{r.url.query.decode()}" if r.url.query else "") for r in self.requests]


def page(*items: Any) -> dict:
    return {"items": list(items), "page": {"limit": 20, "nextCursor": None}}


def api_error(status: int, message: str, details: dict, path: str) -> dict:
    """The `/api/stores` error body: legacy shape, machine code in `details.code`."""
    return {
        "statusCode": status,
        "correlationId": "corr-1",
        "method": "POST",
        "timestamp": "2026-12-21T10:00:00.000Z",
        "path": path,
        "message": message,
        "details": details,
    }


# 1. Catalogue reads: paths, query, no display currency, no shopper header, no body.
def test_catalogue_reads_hit_the_right_paths_and_never_add_the_display_currency():
    stub = Stub(200, page())
    sf = stub.client(display_currency="USD").storefront
    sf.catalogue.list_stores(limit=5, cursor="abc_-1")
    sf.catalogue.get_store(STORE)
    sf.catalogue.list_branches(STORE)
    sf.catalogue.list_offers(STORE, currency="GHS")
    sf.stock.list(STORE, BRANCH, limit=50)
    assert stub.lines() == [
        "GET /api/stores?limit=5&cursor=abc_-1",
        f"GET /api/stores/{STORE}",
        f"GET /api/stores/{STORE}/branches",
        f"GET /api/stores/{STORE}/offers?currency=GHS",
        f"GET /api/stores/{STORE}/branches/{BRANCH}/stock?limit=50",
    ]
    for req in stub.requests:
        assert req.headers["api-key"] == API_KEY
        assert "x-shopper-token" not in req.headers
        assert req.content == b""


# 2. list_products encodes tag (repeated), ids (comma list) and updated_since.
def test_list_products_encodes_tags_ids_and_updated_since():
    stub = Stub(200, page())
    stub.client().storefront.catalogue.list_products(
        STORE,
        q="trail shoe",
        category="Shoes",
        tags=[{"key": "range", "value": "Active"}, {"key": "fit", "value": "Wide & long"}],
        ids=["0193b2f4-0000-7000-8000-00000000e201", "0193b2f4-0000-7000-8000-00000000e202"],
        updated_since=datetime(2026, 12, 1, 1, 0, tzinfo=timezone(timedelta(hours=1))),
        currency="NGN",
        limit=10,
    )
    url = stub.requests[0].url
    q = parse_qs(url.query.decode())
    assert url.path == f"/api/stores/{STORE}/products"
    assert q["q"] == ["trail shoe"]
    assert q["tag"] == ["range=Active", "fit=Wide & long"]
    assert "tag=range%3DActive&tag=fit%3DWide+%26+long" in url.query.decode()
    assert q["ids"] == ["0193b2f4-0000-7000-8000-00000000e201,0193b2f4-0000-7000-8000-00000000e202"]
    assert q["updatedSince"] == ["2026-12-01T00:00:00.000Z"]
    assert q["limit"] == ["10"] and q["currency"] == ["NGN"]


def test_list_products_leaves_out_what_is_unset_and_takes_a_string_date():
    stub = Stub(200, page())
    sf = stub.client(display_currency="USD").storefront
    sf.catalogue.list_products(STORE, ids=[], tags=[])
    sf.catalogue.list_products(STORE, updated_since="2026-12-01T00:00:00Z")
    assert stub.lines() == [
        f"GET /api/stores/{STORE}/products",
        f"GET /api/stores/{STORE}/products?updatedSince=2026-12-01T00%3A00%3A00Z",
    ]


# 3. get_product escapes the id or slug.
def test_get_product_escapes_the_id_or_slug():
    stub = Stub(200, {})
    stub.client().storefront.catalogue.get_product(STORE, "trail shoe/2", currency="NGN")
    assert stub.requests[0].url.raw_path.decode() == f"/api/stores/{STORE}/products/trail%20shoe%2F2?currency=NGN"


# 4. stock.set sends PUT { items } with the Idempotency-Key and returns the row results unchanged.
def test_stock_set_sends_put_items_with_the_key_and_returns_the_row_results():
    result = {
        "updated": 1,
        "unchanged": 0,
        "conflicts": 1,
        "failed": 0,
        "items": [
            {"index": 0, "status": "UPDATED", "available": 7, "error": None},
            {
                "index": 1,
                "status": "CONFLICT",
                "available": 2,
                "error": {"code": "STOCK_CHANGED", "message": "The count changed."},
            },
        ],
    }
    stub = Stub(200, result)
    rows = [
        {"sku": "BX-M-BLK", "available": 7, "expected": 5},
        {"variantId": "0193b2f4-0000-7000-8000-00000000e301", "available": 4, "expected": 3},
    ]
    out = stub.client(display_currency="USD").storefront.stock.set(
        STORE, BRANCH, rows, idempotency_key="stock-2026-12-21T10:00"
    )
    assert out == result
    req = stub.requests[0]
    assert req.method == "PUT"
    assert req.url.path == f"/api/stores/{STORE}/branches/{BRANCH}/stock"
    assert req.url.query == b""
    assert req.headers["Idempotency-Key"] == "stock-2026-12-21T10:00"
    assert json.loads(req.content) == {"items": rows}


# 5. sync_products posts the body with the Idempotency-Key.
def test_sync_products_posts_the_body_with_the_key():
    stub = Stub(200, {"created": 0, "updated": 0, "unchanged": 0, "failed": 0, "items": []})
    body = {"products": [{"sku": "BX-M-BLK", "name": "Trail shoe", "price": money("2500000")}]}
    stub.client().storefront.catalogue.sync_products(STORE, body, idempotency_key="sync-1")
    req = stub.requests[0]
    assert req.method == "POST" and req.url.path == f"/api/stores/{STORE}/products/sync"
    assert req.headers["Idempotency-Key"] == "sync-1"
    assert json.loads(req.content) == body


# 6. A missing or malformed key fails before any request, on all four writes.
@pytest.mark.parametrize("key", ["", "has space", "x" * 256, "é", None, 7])
def test_a_bad_idempotency_key_sends_nothing(key):
    stub = Stub(200, {})
    sf = stub.client().storefront
    bad = (ValueError, TypeError)
    with pytest.raises(bad):
        sf.stock.set(STORE, BRANCH, [{"sku": "A", "available": 1}], idempotency_key=key)
    with pytest.raises(bad):
        sf.orders.create(STORE, {}, shopper_token=TOKEN, idempotency_key=key)
    with pytest.raises(bad):
        sf.returns.book(STORE, ORDER, {}, shopper_token=TOKEN, idempotency_key=key)
    with pytest.raises(bad):
        sf.catalogue.sync_products(STORE, {"products": []}, idempotency_key=key)
    assert stub.requests == []


def test_a_missing_idempotency_key_argument_is_a_type_error():
    sf = Stub().client().storefront
    with pytest.raises(TypeError):
        sf.catalogue.sync_products(STORE, {"products": []})


# 7. Sign-in: send_code, verify, then me with the token header, and the token is not in the URL.
def test_shopper_sign_in_then_me_with_the_token_header():
    stub = Stub(200, {})
    sf = stub.client().storefront
    sf.shoppers.send_code(STORE, {"phone": "+2348000000000", "shopperIp": "203.0.113.7"})
    sf.shoppers.verify(STORE, {"phone": "+2348000000000", "loginId": "login-1", "code": "123456"})
    sf.shoppers.me(STORE, shopper_token=TOKEN, limit=5)
    assert stub.lines() == [
        f"POST /api/stores/{STORE}/shoppers/login-code",
        f"POST /api/stores/{STORE}/shoppers/verify",
        f"GET /api/stores/{STORE}/shoppers/me?limit=5",
    ]
    assert json.loads(stub.requests[0].content) == {"phone": "+2348000000000", "shopperIp": "203.0.113.7"}
    assert "x-shopper-token" not in stub.requests[0].headers
    assert stub.requests[2].headers["X-Shopper-Token"] == TOKEN
    assert TOKEN not in str(stub.requests[2].url)


# 8. A required token that is missing or empty fails with zero requests.
def test_routes_that_need_a_shopper_reject_without_a_token_before_any_request():
    stub = Stub(200, {})
    sf = stub.client().storefront
    with pytest.raises(ValueError, match="sign the shopper in first"):
        sf.shoppers.me(STORE, shopper_token="")
    with pytest.raises(ValueError):
        sf.orders.create(STORE, {}, shopper_token="", idempotency_key="k1")
    with pytest.raises(ValueError):
        sf.returns.get(STORE, ORDER, shopper_token="")
    with pytest.raises(ValueError):
        sf.returns.quote(STORE, ORDER, {}, shopper_token="")
    with pytest.raises(TypeError):
        sf.shoppers.me(STORE)
    with pytest.raises(TypeError):
        sf.shoppers.me(STORE, shopper_token=None)
    assert stub.requests == []


# 9. orders.quote and orders.get send the header only when given.
def test_quote_and_order_reads_take_the_token_only_when_given():
    stub = Stub(200, {})
    sf = stub.client().storefront
    bag = {"items": [{"variantId": "v1", "quantity": 2}], "delivery": {"method": "PICKUP"}}
    sf.orders.quote(STORE, bag)
    sf.orders.quote(STORE, bag, shopper_token=TOKEN)
    sf.orders.get(STORE, ORDER)
    sf.orders.get(STORE, ORDER, shopper_token=TOKEN)
    assert [r.headers.get("X-Shopper-Token") for r in stub.requests] == [None, TOKEN, None, TOKEN]
    assert stub.requests[0].url.path == f"/api/stores/{STORE}/quote"
    assert stub.requests[2].url.path == f"/api/stores/{STORE}/orders/{ORDER}"
    assert json.loads(stub.requests[0].content) == bag


# 10. orders.create sends both headers and the body as given.
def test_orders_create_sends_both_headers_and_the_body():
    placed = {
        "orders": [],
        "total": money("2650000"),
        "dueNow": money("2650000"),
        "dueOnDelivery": money("0"),
        "paymentUrl": "https://pay.example/checkout/abc",
        "cancelUrlUsed": True,
        "payBefore": "2026-12-21T10:30:00.000Z",
    }
    stub = Stub(201, placed)
    body = {
        "items": [{"variantId": "v1", "quantity": 1}],
        "delivery": {"method": "DELIVERY", "address": {"address": "1 Example Road"}, "speed": "STANDARD"},
        "expectedTotalMinor": "2650000",
        "currency": "NGN",
        "returnUrl": "https://shop.example/thanks",
        "cancelUrl": "https://shop.example/bag",
    }
    out = stub.client().storefront.orders.create(
        STORE, body, shopper_token=TOKEN, idempotency_key="checkout-7f3a"
    )
    assert out == placed
    req = stub.requests[0]
    assert req.method == "POST" and req.url.path == f"/api/stores/{STORE}/orders"
    assert req.headers["X-Shopper-Token"] == TOKEN
    assert req.headers["Idempotency-Key"] == "checkout-7f3a"
    assert json.loads(req.content) == body


# 11. Returns: the three paths and headers.
def test_returns_status_quote_and_book_paths():
    stub = Stub(200, {})
    sf = stub.client().storefront
    sf.returns.get(STORE, ORDER, shopper_token=TOKEN)
    sf.returns.quote(STORE, ORDER, {"items": [{"orderItemId": "i1", "quantity": 1}], "reason": "DAMAGED"}, shopper_token=TOKEN)
    sf.returns.book(STORE, ORDER, {"quoteId": "q1", "reason": "DAMAGED"}, shopper_token=TOKEN, idempotency_key="return-q1")
    assert [f"{r.method} {r.url.path}" for r in stub.requests] == [
        f"GET /api/stores/{STORE}/orders/{ORDER}/return",
        f"POST /api/stores/{STORE}/orders/{ORDER}/return/quote",
        f"POST /api/stores/{STORE}/orders/{ORDER}/return",
    ]
    assert stub.requests[2].headers["Idempotency-Key"] == "return-q1"
    assert "idempotency-key" not in stub.requests[0].headers
    assert all(r.headers["X-Shopper-Token"] == TOKEN for r in stub.requests)


# Price offers: paths, headers and bodies; nothing is sent without a token or a key.
def test_price_offers_paths_headers_and_bodies():
    stub = Stub(200, {})
    po = stub.client(display_currency="USD").storefront.price_offers
    write = {"shopper_token": TOKEN, "idempotency_key": "offer-1"}
    po.bounds(STORE, variant_id="v1", quantity=2, shopper_token=TOKEN)
    po.list(STORE, shopper_token=TOKEN, limit=5)
    po.get(STORE, "o1", shopper_token=TOKEN)
    po.make(STORE, {"variantId": "v1", "quantity": 2, "unitPriceMinor": "900000"}, **write)
    po.accept(STORE, "o1", **write)
    po.counter(STORE, "o1", "950000", **write)
    po.decline(STORE, "o1", **write)
    po.decline(STORE, "o1", reason="OTHER", note="n", **write)
    po.withdraw(STORE, "o1", **write)
    at = f"/api/stores/{STORE}/price-offers"
    assert stub.lines() == [
        f"GET {at}/bounds?variantId=v1&quantity=2",
        f"GET {at}?limit=5",
        f"GET {at}/o1",
        f"POST {at}",
        f"POST {at}/o1/accept",
        f"POST {at}/o1/counter",
        f"POST {at}/o1/decline",
        f"POST {at}/o1/decline",
        f"POST {at}/o1/withdraw",
    ]
    assert all(r.headers["X-Shopper-Token"] == TOKEN for r in stub.requests)
    assert [r.headers.get("Idempotency-Key") for r in stub.requests] == [None] * 3 + ["offer-1"] * 6
    assert [json.loads(r.content) if r.content else None for r in stub.requests[3:]] == [
        {"variantId": "v1", "quantity": 2, "unitPriceMinor": "900000"},
        None,
        {"unitPriceMinor": "950000"},
        {},
        {"reason": "OTHER", "note": "n"},
        None,
    ]
    sent = len(stub.requests)
    with pytest.raises(ValueError):
        po.get(STORE, "o1", shopper_token="")
    with pytest.raises(ValueError):
        po.accept(STORE, "o1", shopper_token=TOKEN, idempotency_key="bad key")
    assert len(stub.requests) == sent


# 12. Errors: details.code, extras and Retry-After come through.
def test_errors_carry_the_code_extras_and_retry_after():
    path = f"/api/stores/{STORE}/orders"
    stub = Stub(409, api_error(409, "The total changed.", {"code": "TOTAL_CHANGED", "total": money("2700000")}, path))
    with pytest.raises(WaysdropError) as exc:
        stub.client().storefront.orders.create(STORE, {}, shopper_token=TOKEN, idempotency_key="k")
    err = exc.value
    assert is_waysdrop_error(err, "TOTAL_CHANGED")
    assert err.status_code == 409 and err.path == path
    assert err.details is not None and err.details["total"] == money("2700000")

    limited = Stub(429, api_error(429, "Too many codes.", {"code": "LOGIN_RATE_LIMITED"}, path), {"Retry-After": "60"})
    with pytest.raises(WaysdropError) as exc:
        limited.client().storefront.shoppers.send_code(STORE, {"email": "shopper@example.com"})
    assert exc.value.code == "LOGIN_RATE_LIMITED" and exc.value.retry_after_seconds == 60


# 13. STOREFRONT_ERROR_STATUS agrees with MULTI_STOP_ERROR_STATUS on shared codes.
def test_storefront_error_status_agrees_with_multi_stop():
    assert len(STOREFRONT_ERROR_STATUS) == 71
    for code, status in STOREFRONT_ERROR_STATUS.items():
        assert 400 <= status < 600, code
        if code in MULTI_STOP_ERROR_STATUS and code != "PRICING_UNAVAILABLE":
            assert MULTI_STOP_ERROR_STATUS[code] == status, code
    # The one code with another status on deliveries.
    assert (MULTI_STOP_ERROR_STATUS["PRICING_UNAVAILABLE"], STOREFRONT_ERROR_STATUS["PRICING_UNAVAILABLE"]) == (422, 503)
    assert STOREFRONT_ERROR_STATUS["SHOPPER_TOKEN_INVALID"] == 401
    assert STOREFRONT_ERROR_STATUS["STORE_NOT_TRADING"] == 403
    assert STOREFRONT_ERROR_STATUS["PAYMENT_START_FAILED"] == 503
    # Checkout confirm and buy-now session create answer 409, not 422.
    assert STOREFRONT_ERROR_STATUS["INSUFFICIENT_STOCK"] == 409


# 14. Webhooks: the five fixtures parse into the typed event; the type check accepts each and refuses the rest.
def test_webhook_fixtures_are_storefront_events():
    assert STOREFRONT_WEBHOOK_EVENT_TYPES == (
        "product.updated",
        "product.deleted",
        "inventory.updated",
        "offer.updated",
        "store.updated",
        "price_offer.updated",
    )
    for kind in STOREFRONT_WEBHOOK_EVENT_TYPES:
        event = json.loads((FIXTURES / f"{kind}.json").read_text())
        assert is_storefront_webhook_event(event)
        assert is_storefront_webhook_event(event, kind)
        assert event["type"] == kind and event["data"]["object"]["object"] == kind.split(".")[0]
        other = STOREFRONT_WEBHOOK_EVENT_TYPES[(STOREFRONT_WEBHOOK_EVENT_TYPES.index(kind) + 1) % 5]
        assert not is_storefront_webhook_event(event, other)
    inventory = json.loads((FIXTURES / "inventory.updated.json").read_text())["data"]["object"]
    assert inventory["id"] == f"{inventory['branchId']}:{inventory['variantId']}"
    assert json.loads((FIXTURES / "product.deleted.json").read_text())["data"]["object"]["status"] == "DELETED"
    assert not is_storefront_webhook_event({"type": "order.created"})
    assert not is_storefront_webhook_event(None)
    assert not is_storefront_webhook_event("store.updated")
    assert not is_storefront_webhook_event({})


# The async client has the same surface, with the same transport rules.
def test_async_client_has_the_same_storefront_surface():
    async def run() -> None:
        stub = Stub(200, page())
        client = stub.async_client(display_currency="USD")
        sf = client.storefront
        await sf.catalogue.list_stores(limit=5)
        await sf.stock.list(STORE, BRANCH)
        await sf.shoppers.me(STORE, shopper_token=TOKEN)
        with pytest.raises(ValueError):
            await sf.returns.book(STORE, ORDER, {}, shopper_token=TOKEN, idempotency_key="bad key")
        with pytest.raises(ValueError):
            await sf.shoppers.me(STORE, shopper_token="")
        await sf.price_offers.accept(STORE, "o1", shopper_token=TOKEN, idempotency_key="k")
        assert stub.lines() == [
            "GET /api/stores?limit=5",
            f"GET /api/stores/{STORE}/branches/{BRANCH}/stock",
            f"GET /api/stores/{STORE}/shoppers/me",
            f"POST /api/stores/{STORE}/price-offers/o1/accept",
        ]
        assert stub.requests[2].headers["X-Shopper-Token"] == TOKEN
        await client.aclose()

    asyncio.run(run())


# ---------------------------------------------------------------- order list and sign-out


def test_orders_list_sends_the_three_query_values_and_no_shopper_token():
    stub = Stub(200, {"items": [], "page": {"limit": 50, "nextCursor": "next_1"}})
    orders = stub.client(display_currency="USD").storefront.orders
    first = orders.list(STORE, updated_since=datetime(2026, 12, 10, 10, 0, tzinfo=timezone(timedelta(hours=1))), limit=50)
    orders.list(STORE, updated_since="2026-12-10T10:00:00+01:00", limit=50, cursor=first["page"]["nextCursor"])
    orders.list(STORE)
    at = f"/api/stores/{STORE}/orders"
    assert stub.lines() == [
        f"GET {at}?updatedSince=2026-12-10T09%3A00%3A00.000Z&limit=50",
        # Text goes as given; its `+` arrives as `+`.
        f"GET {at}?updatedSince=2026-12-10T10%3A00%3A00%2B01%3A00&limit=50&cursor=next_1",
        f"GET {at}",
    ]
    assert stub.requests[1].url.params["updatedSince"] == "2026-12-10T10:00:00+01:00"
    assert all("x-shopper-token" not in r.headers and r.content == b"" for r in stub.requests)


@pytest.mark.parametrize(
    "status,code", [(400, "VALIDATION_FAILED"), (400, "INVALID_CURSOR"), (404, "STORE_NOT_FOUND")]
)
def test_orders_list_errors(status, code):
    stub = Stub(status, api_error(status, "No.", {"code": code}, f"/api/stores/{STORE}/orders"))
    with pytest.raises(WaysdropError) as exc:
        stub.client().storefront.orders.list(STORE)
    assert (exc.value.status_code, exc.value.code) == (status, code)
    assert STOREFRONT_ERROR_STATUS.get(code, COMMON_ERROR_STATUS.get(code)) == status


def test_sign_out_posts_the_token_with_no_body_and_no_key():
    stub = Stub(200, {"signedOut": True})
    out = stub.client(display_currency="USD").storefront.shoppers.sign_out(STORE, shopper_token=TOKEN)
    assert out == {"signedOut": True}
    assert stub.lines() == [f"POST /api/stores/{STORE}/shoppers/sign-out"]
    req = stub.requests[0]
    assert req.headers["X-Shopper-Token"] == TOKEN
    assert req.content == b"" and "idempotency-key" not in req.headers


def test_sign_out_without_a_token_sends_nothing():
    stub = Stub(200, {})
    shoppers = stub.client().storefront.shoppers
    with pytest.raises(ValueError, match="sign the shopper in first"):
        shoppers.sign_out(STORE, shopper_token="")
    with pytest.raises(TypeError):
        shoppers.sign_out(STORE, shopper_token=None)
    with pytest.raises(TypeError):
        shoppers.sign_out(STORE)
    with pytest.raises(ValueError):
        shoppers.sign_out(STORE, shopper_token="two words")
    assert stub.requests == []


@pytest.mark.parametrize(
    "status,code,headers,wait",
    [(401, "SHOPPER_TOKEN_INVALID", {}, None), (503, "SERVICE_BUSY", {"Retry-After": "5"}, 5)],
)
def test_sign_out_failures_are_told_apart_and_not_retried(status, code, headers, wait):
    stub = Stub(status, api_error(status, "No.", {"code": code}, "/x"), headers)
    with pytest.raises(WaysdropError) as exc:
        stub.client().storefront.shoppers.sign_out(STORE, shopper_token=TOKEN)
    assert (exc.value.status_code, exc.value.code, exc.value.retry_after_seconds) == (status, code, wait)
    assert len(stub.requests) == 1


def test_async_orders_list_and_sign_out():
    async def run() -> None:
        stub = Stub(200, page())
        client = stub.async_client()
        await client.storefront.orders.list(STORE, updated_since="2026-12-10T09:00:00Z", limit=5, cursor="c1")
        await client.storefront.shoppers.sign_out(STORE, shopper_token=TOKEN)
        with pytest.raises(ValueError):
            await client.storefront.shoppers.sign_out(STORE, shopper_token="")
        assert stub.lines() == [
            f"GET /api/stores/{STORE}/orders?updatedSince=2026-12-10T09%3A00%3A00Z&limit=5&cursor=c1",
            f"POST /api/stores/{STORE}/shoppers/sign-out",
        ]
        assert stub.requests[1].headers["X-Shopper-Token"] == TOKEN
        await client.aclose()

    asyncio.run(run())


# ---------------------------------------------------------------- error fields and codes


def test_every_common_code_comes_through_with_next_step_and_correlation_id():
    assert COMMON_ERROR_STATUS == {
        "VALIDATION_FAILED": 400,
        **dict.fromkeys(
            [
                "API_KEY_MISSING",
                "API_KEY_WRONG_HEADER",
                "API_KEY_MALFORMED",
                "API_KEY_WRONG_TYPE",
                "API_KEY_INVALID",
                "API_KEY_WRONG_ENVIRONMENT",
                "API_KEY_IP_NOT_ALLOWED",
            ],
            401,
        ),
        "API_BILLING_UNPAID": 402,
        **dict.fromkeys(
            [
                "API_KEY_INACTIVE",
                "API_KEY_EXPIRED",
                "API_KEY_STORE_SUSPENDED",
                "API_KEY_ORIGIN_NOT_ALLOWED",
                "API_KEY_PUBLIC_NOT_ALLOWED",
                "API_KEY_ROUTE_NOT_ALLOWED",
                "SECRET_KEY_IN_BROWSER",
            ],
            403,
        ),
        "PAYLOAD_TOO_LARGE": 413,
        "UNSUPPORTED_MEDIA_TYPE": 415,
        "QUOTA_EXCEEDED": 429,
        "RATE_LIMITED": 429,
        "MAINTENANCE": 503,
        "SERVICE_BUSY": 503,
    }
    for code, status in COMMON_ERROR_STATUS.items():
        stub = Stub(status, api_error(status, "No.", {"code": code, "nextStep": "Do this."}, "/api/stores"))
        with pytest.raises(WaysdropError) as exc:
            stub.client().storefront.catalogue.list_stores()
        err = exc.value
        assert (err.status_code, err.code, err.next_step, err.correlation_id) == (status, code, "Do this.", "corr-1")
        assert err.errors == []


def test_the_new_storefront_and_delivery_request_codes():
    new = {
        400: ["INVALID_DELIVERY_SLOT", "INVALID_OPTIONS", "PROMO_INVALID"],
        403: ["ACCOUNT_BANNED", "ACCOUNT_CLOSED", "ACCOUNT_UNAVAILABLE", "IDENTITY_BLOCKED"],
        409: [
            "PRODUCT_UNAVAILABLE",
            "STORE_UNAVAILABLE",
            "PROMO_CONFLICT",
            "FLASH_SOLD_OUT",
            "FLASH_ENDED",
            "FLASH_LIMIT_REACHED",
            "OWN_STORE_PURCHASE",
        ],
        410: ["CHECKOUT_SESSION_EXPIRED"],
        422: [
            "PICKUP_UNAVAILABLE",
            "CHECKOUT_STORE_LIMIT",
            "ADDRESS_NOT_FOUND",
            "ADDRESS_OUT_OF_SERVICE_AREA",
            "STORE_OUT_OF_RANGE",
            "DELIVERY_UNAVAILABLE",
            "ROUTE_UNREACHABLE",
            "PACKAGE_TOO_HEAVY_FOR_TYPE",
            "PHONE_COUNTRY_UNAVAILABLE",
        ],
        503: ["PRICING_UNAVAILABLE", "MAPS_UPSTREAM_UNAVAILABLE"],
    }
    for status, codes in new.items():
        for code in codes:
            assert STOREFRONT_ERROR_STATUS[code] == status, code
    assert DELIVERY_REQUEST_ERROR_STATUS == {"PAYMENT_METHOD_NOT_SUPPORTED": 422, "DELIVERY_TYPE_NOT_SUPPORTED": 422}


@pytest.mark.parametrize("status,call", [(503, "quote"), (422, "return quote")])
def test_pricing_unavailable_keeps_the_status_of_the_answer(status, call):
    stub = Stub(status, api_error(status, "No price.", {"code": "PRICING_UNAVAILABLE"}, "/x"))
    sf = stub.client().storefront
    with pytest.raises(WaysdropError) as exc:
        if call == "quote":
            sf.orders.quote(STORE, {"items": []})
        else:
            sf.returns.quote(STORE, ORDER, {"items": [], "reason": "DAMAGED"}, shopper_token=TOKEN)
    assert (exc.value.status_code, exc.value.code) == (status, "PRICING_UNAVAILABLE")


def test_a_price_offer_limit_without_retry_after_has_no_wait():
    body = api_error(429, "Too many open offers.", {"code": "PRICE_OFFER_LIMIT", "limit": "TOO_MANY_LIVE"}, "/x")
    with pytest.raises(WaysdropError) as exc:
        Stub(429, body).client().storefront.price_offers.make(
            STORE, {"variantId": "v1", "quantity": 1, "unitPriceMinor": "1"}, shopper_token=TOKEN, idempotency_key="k"
        )
    assert exc.value.retry_after_seconds is None
    assert exc.value.details is not None and exc.value.details["limit"] == "TOO_MANY_LIVE"


TWO_FIELDS = [
    {"field": "items.0.quantity", "message": "must be a positive number"},
    {"field": "currency", "message": "must be a currency code"},
]


@pytest.mark.parametrize(
    "details,expected",
    [
        ({"errors": TWO_FIELDS}, TWO_FIELDS),
        ({}, []),
        ({"errors": None}, []),
        ({"errors": "items must not be empty"}, []),
        ({"errors": ["text", None, 3, {"field": "a"}, {"field": 1, "message": "m"}, TWO_FIELDS[0]]}, TWO_FIELDS[:1]),
    ],
    ids=["two", "absent", "null", "text", "bad entries"],
)
def test_validation_errors_are_always_a_list_of_field_and_message(details, expected):
    stub = Stub(400, api_error(400, "Check the fields.", {"code": "VALIDATION_FAILED", **details}, "/x"))
    with pytest.raises(WaysdropError) as exc:
        stub.client().storefront.orders.quote(STORE, {"items": []})
    assert exc.value.errors == expected


def test_an_unknown_code_keeps_its_fields():
    details = {"code": "SOMETHING_NEW", "nextStep": "Read the docs.", "shade": "blue"}
    with pytest.raises(WaysdropError) as exc:
        Stub(418, api_error(418, "New.", details, "/x")).client().storefront.orders.list(STORE)
    err = exc.value
    assert (err.status_code, err.code, err.next_step, err.details) == (418, "SOMETHING_NEW", "Read the docs.", details)


def test_the_correlation_id_comes_from_the_body_else_the_header():
    header = {"X-Correlation-Id": "from-header"}
    body = api_error(503, "Busy.", {"code": "MAINTENANCE"}, "/x")
    bare = {k: v for k, v in body.items() if k != "correlationId"}

    def html_502(request: httpx.Request) -> httpx.Response:
        return httpx.Response(502, text="<html>Bad gateway</html>", headers={**header, "Retry-After": "300"})

    def call(transport) -> WaysdropError:
        sf = WaysdropClient(API_KEY, client=httpx.Client(transport=httpx.MockTransport(transport))).storefront
        with pytest.raises(WaysdropError) as exc:
            sf.orders.list(STORE)
        return exc.value

    assert call(Stub(503, body, header)).correlation_id == "corr-1"
    assert call(Stub(503, bare, header)).correlation_id == "from-header"
    assert call(Stub(503, bare)).correlation_id is None
    proxy = call(html_502)
    assert (proxy.status_code, proxy.code, proxy.correlation_id, proxy.retry_after_seconds) == (
        502,
        None,
        "from-header",
        300,
    )

    async def run() -> None:
        client = AsyncWaysdropClient(API_KEY, client=httpx.AsyncClient(transport=httpx.MockTransport(html_502)))
        with pytest.raises(WaysdropError) as exc:
            await client.storefront.orders.list(STORE)
        assert exc.value.correlation_id == "from-header"
        await client.aclose()

    asyncio.run(run())


def test_an_error_survives_pickling():
    details = {"code": "RECIPIENT_PHONE_REQUIRED", "field": "dropoffs[1].recipient.phone", "nextStep": "Add it."}
    with pytest.raises(RecipientPhoneRequiredError) as exc:
        Stub(422, api_error(422, "Add the phone.", details, "/x")).client().storefront.orders.list(STORE)
    copy = pickle.loads(pickle.dumps(exc.value))
    assert type(copy) is RecipientPhoneRequiredError and str(copy) == "Add the phone."
    assert (copy.status_code, copy.code, copy.next_step, copy.correlation_id, copy.dropoff_index, copy.details) == (
        422,
        "RECIPIENT_PHONE_REQUIRED",
        "Add it.",
        "corr-1",
        1,
        details,
    )
