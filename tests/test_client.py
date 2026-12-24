import asyncio
import json
import pickle
from pathlib import Path

import httpx
import pytest
from courier_stub import Stub, api_error, ok

from waysdrop import COLLECTION_LINK_ERROR_STATUS, AsyncWaysdropClient, WaysdropClient
from waysdrop.errors import WaysdropError, infer_base_url, infer_key_type, validate_api_key
from waysdrop.oauth import OAuthError
from waysdrop.webhooks import WebhookSignatureError, parse_webhook, verify_signature

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SIGNATURE = json.loads((FIXTURES / "signature.json").read_text())


def test_validate_api_key():
    with pytest.raises(ValueError, match="Invalid API key"):
        validate_api_key("bad")
    validate_api_key(SIGNATURE["apiKey"])
    validate_api_key("wsp_pub_staging_" + "a" * 64)


def test_infer_key_type():
    assert infer_key_type(SIGNATURE["apiKey"]) == "secret"
    assert infer_key_type("wsp_pub_live_" + "a" * 64) == "public"


def test_infer_base_url():
    assert infer_base_url(SIGNATURE["apiKey"]) == "https://staging-api.waysdrop.com"
    assert infer_base_url("wsp_live_" + "a" * 64) == "https://api.waysdrop.com"
    assert infer_base_url("wsp_pub_staging_" + "a" * 64) == "https://staging-api.waysdrop.com"


def test_verify_signature():
    assert verify_signature(SIGNATURE["rawBody"], SIGNATURE["signature"], SIGNATURE["apiKey"])
    assert not verify_signature(SIGNATURE["rawBody"], "bad", SIGNATURE["apiKey"])


def test_parse_webhook():
    parsed = parse_webhook(SIGNATURE["rawBody"])
    assert parsed["event"] == "p2p.delivery.created"
    assert parsed["data"]["trackingId"] == "P2P-TEST-001"


def test_waysdrop_error():
    err = WaysdropError("quota", status_code=429, quota={"limit": 1000})
    assert err.status_code == 429
    assert err.quota == {"limit": 1000}


def test_exchange_rate_and_convert_name_the_currencies_from_and_to():
    queries: list[dict[str, str]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        queries.append(dict(request.url.params))
        return httpx.Response(200, json={})

    client = WaysdropClient(SIGNATURE["apiKey"], client=httpx.Client(transport=httpx.MockTransport(answer)))
    client.get_exchange_rate("NGN", "USD")
    client.convert_currency(10.5, "NGN", "USD")
    assert queries == [{"from": "NGN", "to": "USD"}, {"amount": "10.5", "from": "NGN", "to": "USD"}]


@pytest.mark.parametrize(
    "error",
    [
        OAuthError(400, error="invalid_grant", error_description="The code has expired."),
        OAuthError(502, message="The answer is not from the Waysdrop API."),
        OAuthError(500),
        WebhookSignatureError("SIGNATURE_MISMATCH"),
    ],
    ids=["oauth error", "oauth message", "oauth bare", "webhook signature"],
)
def test_the_other_errors_survive_pickling(error: Exception) -> None:
    copy = pickle.loads(pickle.dumps(error))
    assert type(copy) is type(error)
    assert (str(copy), copy.args, vars(copy)) == (str(error), error.args, vars(error))


def resend_with_both_clients(base_url: str) -> list[object]:
    """What `resend_collection_link` gives, or raises, on the sync and on the async client."""

    async def run() -> object:
        async with AsyncWaysdropClient(SIGNATURE["apiKey"], base_url=base_url, display_currency="NGN") as client:
            return await client.resend_collection_link("d1")

    client = WaysdropClient(SIGNATURE["apiKey"], base_url=base_url, display_currency="NGN")
    outcomes: list[object] = []
    for call in (lambda: client.resend_collection_link("d1"), lambda: asyncio.run(run())):
        try:
            outcomes.append(call())
        except WaysdropError as error:
            outcomes.append(error)
    return outcomes


def test_resend_collection_link_gives_where_it_went() -> None:
    sent = {"sentTo": ["SMS", "WHATSAPP"], "expiresAt": "2026-12-25T10:00:00.000Z"}
    with Stub(lambda _r, _i: ok(sent)) as stub:
        assert resend_with_both_clients(stub.base_url) == [sent, sent]
        for request in stub.requests:
            # No body, and no currency although the client has one: the answer has no money.
            assert (request.method, request.path) == ("POST", "/api/deliveries/d1/collection-link")
            assert (request.query, request.raw) == ([], b"")


def test_resend_collection_link_limit_says_how_long_to_wait() -> None:
    limit = api_error(429, "COLLECTION_LINK_LIMIT", {"retryAfterSec": 42})
    with Stub(lambda _r, _i: limit) as stub:
        for error in resend_with_both_clients(stub.base_url):
            assert isinstance(error, WaysdropError)
            assert error.code is not None and COLLECTION_LINK_ERROR_STATUS[error.code] == error.status_code == 429
            assert error.details is not None and error.details["retryAfterSec"] == 42
        # One request each: the SDK does not retry.
        assert len(stub.requests) == 2
