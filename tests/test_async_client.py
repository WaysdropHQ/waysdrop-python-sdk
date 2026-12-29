"""`AsyncWaysdropClient` has every call of `WaysdropClient`, and they stay the same."""

from __future__ import annotations

import asyncio
import inspect
from typing import Any, Callable

import httpx
import pytest
from courier_stub import CORRELATION_ID, Reply, Stub, api_error, in_turn, ok

from waysdrop import (
    AsyncStorefrontApi,
    AsyncWaysdropClient,
    AsyncWebhooksApi,
    StorefrontApi,
    WaysdropClient,
    WaysdropError,
    WebhooksApi,
)

KEY = "wsp_staging_" + "a" * 64
RENAMED = {"close": "aclose"}
STOPS: Any = {"pickups": [], "dropoffs": []}
ORDER: Any = {"items": []}
WRITE = {"shopper_token": "t", "idempotency_key": "k"}

#: Every call of the client, once each, with all its arguments. Sync and async alike.
CALLS: dict[str, Callable[[Any], Any]] = {
    "list_countries": lambda c: c.list_countries(search="ni", limit=2),
    "list_states": lambda c: c.list_states(search="la", limit=2),
    "list_cities": lambda c: c.list_cities(search="ik", limit=2),
    "get_route": lambda c: c.get_route({"lat": 1}, {"lat": 2}),
    "list_fleet_types": lambda c: c.list_fleet_types(),
    "get_pricing": lambda c: c.get_pricing({"x": 1}, currency="GHS"),
    "create_delivery_request": lambda c: c.create_delivery_request({"x": 1}, currency="GHS", idempotency_key="k"),
    "cancel_delivery_request": lambda c: c.cancel_delivery_request("d/1"),
    "resend_collection_link": lambda c: c.resend_collection_link("d/1"),
    "create_or_update_package": lambda c: c.create_or_update_package({"packageId": "p"}, currency="GHS"),
    "delete_package": lambda c: c.delete_package("p 1"),
    "list_packages": lambda c: c.list_packages(currency="GHS"),
    "upload_images": lambda c: c.upload_images([b"GIF89a rest"]),
    "get_wallet": lambda c: c.get_wallet(),
    "create_payment_checkout": lambda c: c.create_payment_checkout({"amount": 1}),
    "get_account": lambda c: c.get_account(),
    "get_exchange_rate": lambda c: c.get_exchange_rate("NGN", "USD"),
    "convert_currency": lambda c: c.convert_currency(10.5, "NGN", "USD"),
    "list_deliveries": lambda c: c.list_deliveries(
        status="DELIVERED", search="s", page=2, limit=5, currency="GHS", external_reference="o/1"
    ),
    "get_delivery": lambda c: c.get_delivery("d/1"),
    "quote_multi_stop_delivery": lambda c: c.quote_multi_stop_delivery(STOPS),
    "create_multi_stop_delivery": lambda c: c.create_multi_stop_delivery({"quoteId": "q"}, idempotency_key="k"),
    "get_payment_by_external_reference": lambda c: c.get_payment_by_external_reference("r/1"),
    "storefront.catalogue.list_stores": lambda c: c.storefront.catalogue.list_stores(limit=1),
    "storefront.catalogue.get_store": lambda c: c.storefront.catalogue.get_store("s"),
    "storefront.catalogue.list_branches": lambda c: c.storefront.catalogue.list_branches("s"),
    "storefront.catalogue.list_products": lambda c: c.storefront.catalogue.list_products("s", q="shoe"),
    "storefront.catalogue.get_product": lambda c: c.storefront.catalogue.get_product("s", "p"),
    "storefront.catalogue.list_offers": lambda c: c.storefront.catalogue.list_offers("s"),
    "storefront.catalogue.sync_products": lambda c: c.storefront.catalogue.sync_products(
        "s", {"products": []}, idempotency_key="k"
    ),
    "storefront.stock.list": lambda c: c.storefront.stock.list("s", "b"),
    "storefront.stock.set": lambda c: c.storefront.stock.set("s", "b", [], idempotency_key="k"),
    "storefront.shoppers.send_code": lambda c: c.storefront.shoppers.send_code("s", {"email": "a@example.com"}),
    "storefront.shoppers.verify": lambda c: c.storefront.shoppers.verify(
        "s", {"email": "a@example.com", "loginId": "l", "code": "000000"}
    ),
    "storefront.shoppers.me": lambda c: c.storefront.shoppers.me("s", shopper_token="t"),
    "storefront.shoppers.sign_out": lambda c: c.storefront.shoppers.sign_out("s", shopper_token="t"),
    "storefront.orders.quote": lambda c: c.storefront.orders.quote("s", ORDER, shopper_token="t"),
    "storefront.orders.create": lambda c: c.storefront.orders.create("s", ORDER, **WRITE),
    "storefront.orders.get": lambda c: c.storefront.orders.get("s", "o"),
    "storefront.orders.list": lambda c: c.storefront.orders.list("s", limit=1),
    "storefront.returns.get": lambda c: c.storefront.returns.get("s", "o", shopper_token="t"),
    "storefront.returns.quote": lambda c: c.storefront.returns.quote("s", "o", ORDER, shopper_token="t"),
    "storefront.returns.book": lambda c: c.storefront.returns.book("s", "o", ORDER, **WRITE),
    "storefront.price_offers.bounds": lambda c: c.storefront.price_offers.bounds("s", quantity=1, shopper_token="t"),
    "storefront.price_offers.make": lambda c: c.storefront.price_offers.make("s", ORDER, **WRITE),
    "storefront.price_offers.list": lambda c: c.storefront.price_offers.list("s", shopper_token="t"),
    "storefront.price_offers.get": lambda c: c.storefront.price_offers.get("s", "o", shopper_token="t"),
    "storefront.price_offers.accept": lambda c: c.storefront.price_offers.accept("s", "o", **WRITE),
    "storefront.price_offers.counter": lambda c: c.storefront.price_offers.counter("s", "o", "1", **WRITE),
    "storefront.price_offers.decline": lambda c: c.storefront.price_offers.decline("s", "o", **WRITE),
    "storefront.price_offers.withdraw": lambda c: c.storefront.price_offers.withdraw("s", "o", **WRITE),
    "webhooks.list_event_types": lambda c: c.webhooks.list_event_types(),
    "webhooks.create_endpoint": lambda c: c.webhooks.create_endpoint({"url": "u", "enabledEvents": ["*"]}),
    "webhooks.list_endpoints": lambda c: c.webhooks.list_endpoints(),
    "webhooks.get_endpoint": lambda c: c.webhooks.get_endpoint("e"),
    "webhooks.update_endpoint": lambda c: c.webhooks.update_endpoint("e", {"description": None}),
    "webhooks.delete_endpoint": lambda c: c.webhooks.delete_endpoint("e"),
    "webhooks.rotate_secret": lambda c: c.webhooks.rotate_secret("e", expires_in_seconds=0),
    "webhooks.ping": lambda c: c.webhooks.ping("e"),
    "webhooks.list_deliveries": lambda c: c.webhooks.list_deliveries("e", limit=1, status="failed"),
    "webhooks.replay": lambda c: c.webhooks.replay("e", {"from": "a", "to": "b"}),
    "webhooks.get_delivery": lambda c: c.webhooks.get_delivery("d"),
    "webhooks.resend_delivery": lambda c: c.webhooks.resend_delivery("d"),
}


def public_methods(cls: type) -> dict[str, Callable[..., Any]]:
    return {name: f for name, f in inspect.getmembers(cls, inspect.isfunction) if not name.startswith("_")}


def storefront_groups(api: type) -> dict[str, type]:
    return {name: type(group) for name, group in vars(api(lambda _call: None)).items()}


def assert_same_surface(sync: type, asynchronous: type) -> list[str]:
    """Same method names and signatures, each async one a coroutine. The names."""
    ours = {RENAMED.get(name, name): f for name, f in public_methods(sync).items()}
    theirs = public_methods(asynchronous)
    assert sorted(ours) == sorted(theirs), sync.__name__
    for name, method in theirs.items():
        assert inspect.iscoroutinefunction(method), name
        assert inspect.signature(method) == inspect.signature(ours[name]), name
    return [name for name in public_methods(sync) if name not in RENAMED]


def test_both_clients_have_the_same_public_methods_and_signatures() -> None:
    names = assert_same_surface(WaysdropClient, AsyncWaysdropClient)
    sync_groups, async_groups = storefront_groups(StorefrontApi), storefront_groups(AsyncStorefrontApi)
    assert sorted(sync_groups) == sorted(async_groups)
    for group, cls in sync_groups.items():
        names += [f"storefront.{group}.{name}" for name in assert_same_surface(cls, async_groups[group])]
    names += [f"webhooks.{name}" for name in assert_same_surface(WebhooksApi, AsyncWebhooksApi)]
    # A new call must be added to CALLS, so that the tests below send it through both clients.
    assert sorted(names) == sorted(CALLS)

    def options(cls: type) -> list[inspect.Parameter]:
        return [p for name, p in inspect.signature(cls.__init__).parameters.items() if name != "client"]

    assert options(WaysdropClient) == options(AsyncWaysdropClient)


def answered(seen: list[tuple[object, ...]]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        sent = {k: v for k, v in request.headers.items() if k != "user-agent"}
        content = request.content
        # A form's boundary is random, so it is written the same way for both clients.
        boundary = sent.get("content-type", "").partition("boundary=")[2]
        if boundary:
            sent["content-type"] = sent["content-type"].replace(boundary, "B")
            content = content.replace(boundary.encode(), b"B")
        seen.append(
            (request.method, request.url.raw_path.decode(), sent, content, request.extensions["timeout"])
        )
        return httpx.Response(200, json={"success": True, "data": {"id": "x"}})

    return httpx.MockTransport(handler)


@pytest.mark.parametrize(
    "options", [{}, {"display_currency": "NGN", "correlation_id": "cid"}], ids=["plain", "all options"]
)
def test_every_call_sends_the_same_request_from_both_clients(options: dict[str, str]) -> None:
    sent: list[tuple[object, ...]] = []
    sent_async: list[tuple[object, ...]] = []
    # Clients with no time limit of their own: the SDK's applies.
    sync = WaysdropClient(KEY, client=httpx.Client(transport=answered(sent), timeout=None), **options)

    async def run() -> None:
        http = httpx.AsyncClient(transport=answered(sent_async), timeout=None)
        async with AsyncWaysdropClient(KEY, client=http, **options) as client:
            for name, call in CALLS.items():
                expected = call(sync)
                assert await call(client) == expected, name
                ours, theirs = sent[-1], sent_async[-1]
                assert theirs == ours, name
        assert http.is_closed

    asyncio.run(run())
    assert len(sent) == len(sent_async) == len(CALLS)


def test_no_async_call_follows_a_redirect_with_the_key() -> None:
    async def run(base_url: str) -> None:
        # Even with an HTTP client that follows redirects.
        async with AsyncWaysdropClient(
            KEY, base_url=base_url, client=httpx.AsyncClient(follow_redirects=True)
        ) as client:
            for name, call in CALLS.items():
                with pytest.raises(WaysdropError) as caught:
                    await call(client)
                assert caught.value.status_code == 307, name
                assert "PRIVATE" not in str(caught.value) and KEY not in repr(vars(caught.value))

    with Stub(lambda _r, _i: ok({})) as other:
        moved = Reply(307, "", {"Location": f"{other.base_url}/x?token=PRIVATE"})
        with Stub(lambda _r, _i: moved) as stub:
            asyncio.run(run(stub.base_url))
            assert len(stub.requests) == len(CALLS)
        assert other.requests == []


def test_a_bad_id_or_key_is_refused_by_the_async_client_before_sending() -> None:
    async def run(client: AsyncWaysdropClient) -> None:
        for bad in ("", ".", ".."):
            for call in (
                client.cancel_delivery_request,
                client.resend_collection_link,
                client.delete_package,
                client.get_delivery,
                client.get_payment_by_external_reference,
            ):
                with pytest.raises(ValueError, match="can't be empty"):
                    await call(bad)
        with pytest.raises(ValueError, match="idempotency_key"):
            await client.create_delivery_request({}, idempotency_key="has space")
        with pytest.raises(ValueError, match="idempotency_key"):
            await client.create_multi_stop_delivery({"quoteId": "q"}, idempotency_key="")

    with Stub(lambda _r, _i: ok({})) as stub:
        asyncio.run(run(AsyncWaysdropClient(KEY, base_url=stub.base_url)))
        assert stub.requests == []


def test_an_async_call_gives_the_data_of_the_answer() -> None:
    async def run(base_url: str) -> object:
        async with AsyncWaysdropClient(KEY, base_url=base_url) as client:
            return await client.create_delivery_request({"packages": []}, currency="NGN")

    with Stub(lambda _r, _i: ok({"id": "d1", "payment": {"status": "PAID"}}, 201)) as stub:
        assert asyncio.run(run(stub.base_url)) == {"id": "d1", "payment": {"status": "PAID"}}
        request = stub.requests[0]
        assert (request.method, request.path, request.query) == ("POST", "/api/request", [("currency", "NGN")])
        assert request.json == {"packages": [], "currency": "NGN"}
        assert request.headers["api-key"] == KEY and "idempotency-key" not in request.headers


def test_an_async_error_has_its_fields() -> None:
    fields = [{"field": "packages", "message": "must not be empty"}]

    async def run(base_url: str) -> None:
        async with AsyncWaysdropClient(KEY, base_url=base_url) as client:
            await client.create_delivery_request({})

    with Stub(lambda _r, _i: api_error(400, "VALIDATION_FAILED", {"errors": fields})) as stub:
        with pytest.raises(WaysdropError) as caught:
            asyncio.run(run(stub.base_url))
    error = caught.value
    assert (error.status_code, error.code, error.errors) == (400, "VALIDATION_FAILED", fields)
    assert (error.next_step, error.correlation_id) == ("What to do about VALIDATION_FAILED.", CORRELATION_ID)


def test_an_async_write_is_retried_by_you_after_503_with_the_same_key() -> None:
    busy = api_error(503, "SERVICE_BUSY", headers={"Retry-After": "1"})

    async def run(base_url: str) -> object:
        async with AsyncWaysdropClient(KEY, base_url=base_url) as client:
            with pytest.raises(WaysdropError) as caught:
                await client.create_delivery_request({"x": 1}, idempotency_key="order-1")
            assert (caught.value.status_code, caught.value.code, caught.value.retry_after_seconds) == (
                503,
                "SERVICE_BUSY",
                1,
            )
            # The SDK sent it once: nothing is retried for you.
            assert len(stub.requests) == 1
            return await client.create_delivery_request({"x": 1}, idempotency_key="order-1")

    with Stub(in_turn(busy, ok({"id": "d1"}, 201))) as stub:
        assert asyncio.run(run(stub.base_url)) == {"id": "d1"}
        assert [r.headers["idempotency-key"] for r in stub.requests] == ["order-1", "order-1"]
        assert stub.requests[0].raw == stub.requests[1].raw
