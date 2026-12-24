"""The Partner, Storefront and OAuth clients: where a key may go, how long a call
may take, and what an error may say."""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import pickle
import traceback
from typing import Any, Callable, Optional

import httpx
import pytest
from courier_stub import Reply, Stub, ok

from waysdrop import AsyncWaysdropClient, WaysdropClient, WaysdropError
from waysdrop.courier import CourierClient
from waysdrop.errors import infer_key_type, validate_api_key
from waysdrop.oauth import OAuthClient, OAuthError

KEY = "wsp_staging_" + "a" * 64
SECRET = "wdos_do_not_show"
CLIENT_ID = "wdo_staging_" + "b" * 32
PAGE = "<html>PRIVATE PAGE</html>"


def merchant(url: str, **options: Any) -> WaysdropClient:
    return WaysdropClient(KEY, base_url=url, **options)


def oauth(url: str, **options: Any) -> OAuthClient:
    return OAuthClient(CLIENT_ID, "https://example.com/callback", client_secret=SECRET, issuer=url, **options)


def asynchronous(url: str, **options: Any) -> Any:
    async def run() -> Any:
        client = AsyncWaysdropClient(KEY, base_url=url, **options)
        try:
            return await client.list_fleet_types()
        finally:
            await client.aclose()

    return asyncio.run(run())


Call = Callable[..., Any]
#: Every way a key, secret or token leaves these clients.
CALLS: dict[str, tuple[type, Call]] = {
    "partner read": (WaysdropError, lambda url, **o: merchant(url, **o).list_fleet_types()),
    "partner write": (WaysdropError, lambda url, **o: merchant(url, **o).create_delivery_request({})),
    "partner async": (WaysdropError, asynchronous),
    "storefront": (WaysdropError, lambda url, **o: merchant(url, **o).storefront.catalogue.list_stores()),
    "oauth token": (OAuthError, lambda url, **o: oauth(url, **o).exchange_code("c")),
    "oauth refresh": (OAuthError, lambda url, **o: oauth(url, **o).refresh_token("r")),
    "oauth revoke": (OAuthError, lambda url, **o: oauth(url, **o).revoke_token("r")),
    "oauth userinfo": (OAuthError, lambda url, **o: oauth(url, **o).get_user_info("token")),
    "oauth discovery": (OAuthError, lambda url, **o: oauth(url, **o).get_discovery()),
}


def failure(call: Callable[[], object]) -> Any:
    with pytest.raises(Exception) as caught:
        call()
    return caught.value


def everything_about(error: BaseException) -> str:
    text = "".join(traceback.format_exception(type(error), error, error.__traceback__))
    seen: Optional[BaseException] = error
    while seen is not None:
        text += repr(seen) + str(seen) + repr(vars(seen)) + str(getattr(seen, "doc", ""))
        seen = seen.__cause__ or seen.__context__
    return text


@pytest.mark.parametrize("name", CALLS)
def test_a_redirect_is_not_followed(name: str) -> None:
    kind, call = CALLS[name]
    client_class = httpx.AsyncClient if name == "partner async" else httpx.Client
    with Stub(lambda _r, _i: ok({})) as other:
        for status in (301, 302, 303, 307, 308):
            moved = Reply(status, "", {"Location": f"{other.base_url}/x?token=PRIVATE"})
            with Stub(lambda _r, _i: moved) as stub:
                # Even with an HTTP client that follows redirects.
                error = failure(lambda: call(stub.base_url, client=client_class(follow_redirects=True)))
                assert isinstance(error, kind), repr(error)
                assert error.status_code == status and str(status) in str(error)
                assert "PRIVATE" not in everything_about(error)
                assert len(stub.requests) == 1
        assert other.requests == []


@pytest.mark.parametrize("name", CALLS)
def test_an_answer_that_is_not_json_is_the_sdks_error_without_its_text(name: str) -> None:
    kind, call = CALLS[name]
    for status, body in ((502, PAGE), (200, PAGE), (500, "null"), (503, '"PRIVATE"')):
        with Stub(lambda _r, _i: Reply(status, body)) as stub:
            error = failure(lambda: call(stub.base_url))
            assert isinstance(error, kind), repr(error)
            assert error.status_code == status and str(status) in str(error)
            assert "PRIVATE" not in everything_about(error)


def test_retry_after_of_a_proxys_page_is_kept() -> None:
    with Stub(lambda _r, _i: Reply(503, PAGE, {"Retry-After": "7"})) as stub:
        assert failure(merchant(stub.base_url).list_fleet_types).retry_after_seconds == 7


def test_the_key_and_the_secret_are_sent_but_never_shown_with_the_client(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    with Stub(lambda _r, _i: ok([])) as stub:
        client = merchant(stub.base_url)
        auth = oauth(stub.base_url)
        client.list_fleet_types()
        auth.refresh_token("r")
        assert stub.requests[0].headers["api-key"] == KEY
        assert stub.requests[1].json["client_secret"] == SECRET
    things = [client, client.storefront, auth, AsyncWaysdropClient(KEY)]
    for thing in things:
        shown = repr(thing) + str(thing) + repr(vars(thing)) + json.dumps(vars(thing), default=repr)
        assert KEY not in shown and SECRET not in shown
        assert KEY not in str(copy.copy(thing).__dict__)
    for thing in (client, auth):
        assert isinstance(failure(lambda: pickle.dumps(thing)), TypeError)
    assert KEY not in caplog.text and SECRET not in caplog.text


def test_a_key_or_token_with_a_space_or_line_break_is_refused_before_sending_and_not_repeated() -> None:
    token = "SECRET-TOKEN"
    with Stub(lambda _r, _i: ok({})) as stub:
        for bad in (f"{token}\n", f" {token}", f"{token} x", f"{token}\r\nX: y", f"{token}é", ""):
            calls: list[Callable[[], object]] = [
                lambda: oauth(stub.base_url).get_user_info(bad),
                lambda: merchant(stub.base_url).storefront.shoppers.me("s", shopper_token=bad),
            ]
            for call in calls:
                error = failure(call)
                assert isinstance(error, ValueError) and token not in everything_about(error), repr(bad)
        for bad_key in (KEY + "\n", KEY + " ", " " + KEY):
            for check in (validate_api_key, infer_key_type, WaysdropClient, AsyncWaysdropClient):
                error = failure(lambda: check(bad_key))
                assert isinstance(error, ValueError) and "a" * 64 not in everything_about(error)
        assert stub.requests == []


def test_a_client_secret_that_cannot_be_sent_is_refused_when_the_client_is_made() -> None:
    for bad in ("PRIVATE key", "PRIVATE\n", "PRIVATE\u00e9"):
        with pytest.raises(ValueError) as caught:
            OAuthClient(CLIENT_ID, "https://example.com/callback", client_secret=bad)
        assert "PRIVATE" not in everything_about(caught.value)


def test_everything_waysdrop_issues_is_taken() -> None:
    hexes = "0123456789abcdef" * 4
    # A JWT, and a shopper token: base64url parts with dots.
    token = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiItXyJ9.AZaz09-_"
    with Stub(lambda _r, _i: ok({})) as stub:
        for kind in ("live", "staging", "pub_live", "pub_staging"):
            WaysdropClient(f"wsp_{kind}_{hexes}", base_url=stub.base_url).list_fleet_types()
        merchant(stub.base_url).storefront.shoppers.me("s", shopper_token=token)
        oauth(stub.base_url).get_user_info(token)
        # A public app has no secret.
        for secret in (None, ""):
            public = OAuthClient(CLIENT_ID, "https://example.com/cb", client_secret=secret, issuer=stub.base_url)
            public.refresh_token("r")
        assert len(stub.requests) == 8
        assert stub.requests[4].headers["x-shopper-token"] == token
        assert stub.requests[5].headers["authorization"] == f"Bearer {token}"
        assert "client_secret" not in stub.requests[7].json


@pytest.mark.parametrize("name", [n for n in CALLS if n != "partner async"])
def test_a_server_that_says_nothing_does_not_hold_a_call_up(name: str) -> None:
    _, call = CALLS[name]
    with Stub(lambda _r, _i: "hang") as stub:
        with pytest.raises(httpx.TimeoutException):
            call(stub.base_url, timeout=0.1)
        assert len(stub.requests) == 1


@pytest.mark.parametrize("name", [n for n in CALLS if n != "partner async"])
def test_every_call_has_a_time_limit_also_with_a_client_that_has_none(name: str) -> None:
    _, call = CALLS[name]
    seen: list[dict[str, Optional[float]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.extensions["timeout"])
        return httpx.Response(200, json={})

    transport = httpx.MockTransport(handler)
    for own_limit, expected in ((None, 30.0), (7.0, 7.0)):
        call("https://api.example.com", client=httpx.Client(transport=transport, timeout=own_limit))
        assert seen[-1] == dict.fromkeys(("connect", "read", "write", "pool"), expected)


# A call for every place an id goes into a path.
ID_CALLS: dict[str, Callable[[WaysdropClient, str], object]] = {
    "cancel": lambda c, i: c.cancel_delivery_request(i),
    "collection link": lambda c, i: c.resend_collection_link(i),
    "delete package": lambda c, i: c.delete_package(i),
    "delivery": lambda c, i: c.get_delivery(i),
    "payment": lambda c, i: c.get_payment_by_external_reference(i),
    "store": lambda c, i: c.storefront.catalogue.get_store(i),
    "product": lambda c, i: c.storefront.catalogue.get_product("s", i),
    "stock": lambda c, i: c.storefront.stock.list("s", i),
    "order": lambda c, i: c.storefront.orders.get("s", i),
    "return": lambda c, i: c.storefront.returns.get("s", i, shopper_token="t"),
    "offer": lambda c, i: c.storefront.price_offers.get("s", i, shopper_token="t"),
    "accept offer": lambda c, i: c.storefront.price_offers.accept("s", i, shopper_token="t", idempotency_key="k"),
}


@pytest.mark.parametrize("name", ID_CALLS)
def test_an_id_cannot_reach_another_route(name: str) -> None:
    with Stub(lambda _r, _i: ok({})) as stub:
        client = merchant(stub.base_url)
        for bad in ("", ".", ".."):
            with pytest.raises(ValueError, match="can't be empty"):
                ID_CALLS[name](client, bad)
        assert stub.requests == []
        # A slash, `?` or `#` stays inside the one segment.
        ID_CALLS[name](client, "../x?y#z")
        assert "..%2Fx%3Fy%23z" in stub.requests[0].path


BAD_ADDRESSES = (
    "not a url",
    "api.waysdrop.com",
    "http://",
    "ftp://example.com",
    "https://[PRIVATE",
    "https://example.com:99999",
    "https://exa mple.com",
    "https://example.com\n",
    "https://example.com?PRIVATE=1",
    "https://example.com#PRIVATE",
)


@pytest.mark.parametrize("address", BAD_ADDRESSES)
def test_a_bad_address_is_an_error_when_the_client_is_made(address: str) -> None:
    makers: tuple[Callable[[], object], ...] = (
        lambda: WaysdropClient(KEY, base_url=address),
        lambda: AsyncWaysdropClient(KEY, base_url=address),
        lambda: OAuthClient(CLIENT_ID, "https://example.com/callback", issuer=address),
        lambda: CourierClient("wsc_test_abc", base_url=address),
    )
    for make in makers:
        with pytest.raises(ValueError) as caught:
            make()
        assert "PRIVATE" not in str(caught.value)
