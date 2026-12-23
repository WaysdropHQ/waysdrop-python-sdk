import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from waysdrop import (
    MULTI_STOP_ERROR_STATUS,
    STOREFRONT_ERROR_STATUS,
    STOREFRONT_WEBHOOK_EVENT_TYPES,
    AsyncWaysdropClient,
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
    assert len(STOREFRONT_ERROR_STATUS) == 45
    for code, status in STOREFRONT_ERROR_STATUS.items():
        assert 400 <= status < 600, code
        if code in MULTI_STOP_ERROR_STATUS:
            assert MULTI_STOP_ERROR_STATUS[code] == status, code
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
