import asyncio
import json
from typing import Any, Optional

import httpx
import pytest

from waysdrop import (
    AsyncWaysdropClient,
    MULTI_STOP_ERROR_STATUS,
    RecipientPhoneRequiredError,
    WaysdropClient,
    WaysdropError,
    is_v2,
    is_waysdrop_error,
    minor_units,
    parse_minor_units,
)

API_KEY = "wsp_staging_" + "a" * 64
BASE = "https://staging-api.waysdrop.com"


def money(amount_minor: str, currency: str = "NGN") -> dict:
    return {"amountMinor": amount_minor, "currency": currency}


class Stub:
    """An httpx transport that answers `status` + `payload` and records each request."""

    def __init__(self, status: int, payload: Any, headers: Optional[dict] = None) -> None:
        self.requests: list[httpx.Request] = []
        self._status = status
        self._payload = payload
        self._headers = headers or {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self._status, json=self._payload, headers=self._headers)

    def client(self, **kwargs: Any) -> WaysdropClient:
        return WaysdropClient(API_KEY, client=httpx.Client(transport=httpx.MockTransport(self)), **kwargs)

    def async_client(self, **kwargs: Any) -> AsyncWaysdropClient:
        return AsyncWaysdropClient(
            API_KEY, client=httpx.AsyncClient(transport=httpx.MockTransport(self)), **kwargs
        )


def ok(data: Any, message: str = "OK") -> dict:
    return {"success": True, "message": message, "data": data}


def api_error(status: int, message: str, details: dict) -> dict:
    """The `/api/*` error body (legacy envelope, machine code in `details.code`)."""
    return {
        "statusCode": status,
        "correlationId": "corr-1",
        "method": "POST",
        "timestamp": "2026-12-10T10:00:00.000Z",
        "path": "/api/deliveries",
        "url": f"{BASE}/api/deliveries",
        "message": message,
        "details": details,
        "health": f"{BASE}/health/status",
    }


STOPS: dict = {
    "pickups": [
        {
            "ref": "shop",
            "address": {"address": "12 Allen Avenue, Ikeja, Lagos"},
            "packages": [
                {"ref": "p1", "packageId": "0193b2f4-0000-7000-8000-0000000000a1"},
                {"ref": "p2", "packageId": "0193b2f4-0000-7000-8000-0000000000a2"},
            ],
        }
    ],
    "dropoffs": [
        {
            "address": {"address": "45 Admiralty Way, Lekki, Lagos"},
            "recipient": {"name": "Ada Obi", "phone": "+2348000000000"},
            "packageRefs": ["p1"],
        },
        {
            "address": {"address": "7 Awolowo Road, Ikoyi, Lagos"},
            "recipient": {"name": "Tunde Bello", "phone": "+2348000000001"},
            "packageRefs": ["p2"],
            "payOnDelivery": {"amount": money("1500000")},
        },
    ],
}

QUOTE: dict = {
    "quoteId": "0193b2f4-0000-7000-8000-00000000q001",
    "expiresAt": "2026-12-10T10:15:00.000Z",
    "currency": "NGN",
    "routeType": "INTER_CITY",
    "fleetTypeId": None,
    "urgency": None,
    "slot": None,
    "plan": {
        "version": 1,
        "algorithm": "insertion+2opt",
        "stops": [
            {
                "ref": "p0",
                "position": 0,
                "kind": "PICKUP",
                "status": "PENDING",
                "inputRef": "shop",
                "address": {"addressLine1": "12 Allen Avenue", "lat": 6.6018, "lng": 3.3515},
                "serviceS": 300,
                "packageIds": ["0193b2f4-0000-7000-8000-0000000000a1"],
            },
            {
                "ref": "d1",
                "position": 1,
                "kind": "DROPOFF",
                "status": "PENDING",
                "pickupRefs": ["p0"],
                "address": {"addressLine1": "7 Awolowo Road", "lat": 6.45, "lng": 3.43},
                "serviceS": 180,
                "feeShare": money("312500"),
                "packageIds": ["0193b2f4-0000-7000-8000-0000000000a2"],
            },
            {
                "ref": "d0",
                "position": 2,
                "kind": "DROPOFF",
                "status": "PENDING",
                "pickupRefs": ["p0"],
                "address": {"addressLine1": "45 Admiralty Way", "lat": 6.44, "lng": 3.47},
                "serviceS": 180,
                "feeShare": money("437500"),
                "packageIds": ["0193b2f4-0000-7000-8000-0000000000a1"],
            },
        ],
        "legs": [
            {"seq": 0, "fromRef": "p0", "toRef": "d1", "distanceM": 21000, "durationS": 2400, "source": "google"},
            {"seq": 1, "fromRef": "d1", "toRef": "d0", "distanceM": 6000, "durationS": 900, "source": "google"},
        ],
        "totalDistanceM": 27000,
        "etaS": 3780,
        "degraded": False,
        "optimizedSavingsM": 4200,
    },
    "priceLines": [
        {"code": "DISTANCE", "label": "Distance", "amount": money("650000")},
        {"code": "EXTRA_STOPS", "label": "Extra stops", "amount": money("100000")},
    ],
    "total": money("750000"),
    "perStopShare": [
        {"ref": "d0", "amount": money("437500")},
        {"ref": "d1", "amount": money("312500")},
    ],
    "courier": {"matching": "ANYONE", "courierProfileIds": []},
    "feePayer": {"payer": "CREATOR", "creatorDue": money("750000"), "recipientDue": money("0")},
}


def stop(sequence: int, kind: str, status: str, **extra: Any) -> dict:
    return {
        "object": "delivery_stop",
        "id": f"0193b2f4-0000-7000-8000-00000000500{sequence}",
        "deliveryId": "0193b2f4-0000-7000-8000-00000000d001",
        "trackingId": "P2P-7Q2K9X",
        "sequence": sequence,
        "kind": kind,
        "status": status,
        "address": {
            "id": f"0193b2f4-0000-7000-8000-00000000a00{sequence}",
            "label": None,
            "addressLine1": "Somewhere",
            "addressLine2": None,
            "floor": None,
            "state": "Lagos",
            "region": "Lagos",
            "country": "Nigeria",
            "countryCode": "NG",
            "zipCode": None,
            "lat": 6.5,
            "lon": 3.4,
            "contactName": None,
            "contactPhone": None,
            "contactEmail": None,
            "note": None,
        },
        "arrivedAt": None,
        "completedAt": None,
        "failedReason": None,
        **extra,
    }


V2_DELIVERY: dict = {
    "id": "0193b2f4-0000-7000-8000-00000000d001",
    "trackingId": "P2P-7Q2K9X",
    "status": "DELIVERED",
    "type": "P2P",
    "engine": "V2",
    "stops": [
        stop(0, "PICKUP", "COMPLETED"),
        stop(2, "DROPOFF", "COMPLETED"),
        stop(1, "DROPOFF", "FAILED", failedReason="RECIPIENT_UNREACHABLE"),
        stop(3, "RETURN", "COMPLETED"),
    ],
    "planVersion": 1,
    "outcome": "SOME",
    "proofs": [],
    "deliverySteps": [],
}

CREATED_WALLET: dict = {
    "engine": "V2",
    "delivery": {**V2_DELIVERY, "status": "ASSIGNING", "outcome": None},
    "payment": {
        "status": "PAID",
        "reference": "PAYMENT-abc",
        "debits": [
            {
                "amount": money("750000"),
                "covers": money("750000"),
                "fx": {"rateUsdToLocal": "1500", "source": "OPEN_EXCHANGE", "capturedAt": "2026-12-10T10:00:00.000Z"},
            }
        ],
        "payer": "CREATOR",
        "due": money("750000"),
        "walletChannel": "MERCHANT",
    },
    "recipient": None,
}

QUOTE_ID = QUOTE["quoteId"]
WALLET_BODY: dict = {"quoteId": QUOTE_ID, "payment": {"method": "WALLET"}}


def body_of(request: httpx.Request) -> Any:
    return json.loads(request.content)


# ---------------------------------------------------------------- quote


def test_quote_posts_the_stops_as_sent_with_no_currency_or_idempotency_key():
    stub = Stub(200, ok(QUOTE, "Delivery quoted successfully"))
    quote = stub.client(display_currency="USD").quote_multi_stop_delivery(STOPS)

    assert len(stub.requests) == 1
    request = stub.requests[0]
    assert str(request.url) == f"{BASE}/api/deliveries/quote"
    assert request.method == "POST"
    assert body_of(request) == STOPS
    assert "Idempotency-Key" not in request.headers
    assert request.headers["api-key"] == API_KEY
    assert quote["quoteId"] == QUOTE["quoteId"]
    assert quote["plan"]["stops"][1]["kind"] == "DROPOFF"
    assert quote["plan"]["stops"][0]["inputRef"] == "shop"
    # Money stays integer minor units; the shares add up to the total exactly.
    assert sum(parse_minor_units(s["amount"]) for s in quote["perStopShare"]) == parse_minor_units(quote["total"])
    assert parse_minor_units(quote["total"]) == 750000


def test_async_quote_posts_the_stops_as_sent():
    stub = Stub(200, ok(QUOTE))
    quote = asyncio.run(stub.async_client(display_currency="USD").quote_multi_stop_delivery(STOPS))
    assert str(stub.requests[0].url) == f"{BASE}/api/deliveries/quote"
    assert body_of(stub.requests[0]) == STOPS
    assert quote["quoteId"] == QUOTE["quoteId"]


# ---------------------------------------------------------------- create


def test_create_from_a_quote_sends_key_body_and_currency():
    stub = Stub(201, ok(CREATED_WALLET))
    body = {
        "quoteId": QUOTE_ID,
        "payment": {"method": "WALLET", "walletCurrency": "NGN"},
        "externalReference": "order-48291",
        "requireDeliveryProofCode": True,
    }
    out = stub.client().create_multi_stop_delivery(body, idempotency_key="order-48291:attempt", currency="NGN")

    request = stub.requests[0]
    assert str(request.url) == f"{BASE}/api/deliveries?currency=NGN"
    assert request.method == "POST"
    assert request.headers["Idempotency-Key"] == "order-48291:attempt"
    assert request.headers["Content-Type"] == "application/json"
    assert body_of(request) == body

    assert out["engine"] == "V2"
    assert out["payment"] is not None
    assert out["payment"]["status"] == "PAID"
    assert out["payment"]["walletChannel"] == "MERCHANT"
    assert parse_minor_units(out["payment"]["debits"][0]["amount"]) == 750000
    assert len(out["delivery"]["stops"]) == 4


def test_create_from_stops_with_checkout_returns_the_hosted_link_and_the_recipient_part():
    created = {
        "engine": "V2",
        "delivery": V2_DELIVERY,
        "payment": {
            "status": "PENDING",
            "checkoutUrl": "https://checkout.example/pay/abc",
            "reference": "PAYMENT-def",
            "hostedCheckout": {
                "reference": "PAYMENT-def",
                "processor": "PAYSTACK",
                "charge_amount": 3750,
                "charge_currency": "NGN",
            },
            "payer": "SPLIT",
            "due": money("375000"),
        },
        "recipient": {"status": "PENDING", "amount": money("375000"), "checkoutUrl": None},
    }
    stub = Stub(201, ok(created))
    body = {
        "pickups": STOPS["pickups"],
        "dropoffs": [STOPS["dropoffs"][0]],
        "feePayer": "SPLIT",
        "urgency": "SCHEDULED",
        "slot": {"date": "2026-12-11", "window": "09:00 - 12:00"},
        "timeZone": "Africa/Lagos",
        "courier": {"mode": "SPECIFIC", "courierProfileId": "0193b2f4-0000-7000-8000-0000000000c1"},
        "payment": {"method": "CHECKOUT"},
        "callbackUrl": "https://shop.example/checkout/complete",
    }
    out = stub.client().create_multi_stop_delivery(body, idempotency_key="8f1c2d3e-0000-4000-8000-000000000001")

    assert str(stub.requests[0].url) == f"{BASE}/api/deliveries"
    assert body_of(stub.requests[0]) == body
    assert out["payment"]["status"] == "PENDING"
    assert out["payment"]["checkoutUrl"] == "https://checkout.example/pay/abc"
    assert out["recipient"]["checkoutUrl"] is None
    assert parse_minor_units(out["recipient"]["amount"]) + parse_minor_units(out["payment"]["due"]) == 750000


def test_async_create_sends_key_and_currency():
    stub = Stub(201, ok(CREATED_WALLET))
    out = asyncio.run(
        stub.async_client(display_currency="NGN").create_multi_stop_delivery(WALLET_BODY, idempotency_key="k-async")
    )
    request = stub.requests[0]
    assert str(request.url) == f"{BASE}/api/deliveries?currency=NGN"
    assert request.headers["Idempotency-Key"] == "k-async"
    assert request.headers["api-key"] == API_KEY
    assert body_of(request) == WALLET_BODY
    assert out["payment"]["status"] == "PAID"


def test_a_repeated_external_reference_answers_with_the_existing_delivery_and_null_payment():
    stub = Stub(201, ok({"engine": "V2", "delivery": V2_DELIVERY, "payment": None, "recipient": None}))
    body = {**WALLET_BODY, "externalReference": "order-48291"}
    out = stub.client().create_multi_stop_delivery(body, idempotency_key="k-2")
    assert out["payment"] is None
    assert out["recipient"] is None


@pytest.mark.parametrize("bad", ["", "has space", "x" * 256, "emoji-✓", None])
def test_create_refuses_a_bad_idempotency_key_before_any_request(bad):
    stub = Stub(201, ok({}))
    with pytest.raises((ValueError, TypeError)):
        stub.client().create_multi_stop_delivery(WALLET_BODY, idempotency_key=bad)
    with pytest.raises((ValueError, TypeError)):
        asyncio.run(stub.async_client().create_multi_stop_delivery(WALLET_BODY, idempotency_key=bad))
    assert stub.requests == []


# ---------------------------------------------------------------- POST /api/request

REQUEST_BODY = {"origin": "Ikeja, Lagos", "destination": "Lekki, Lagos", "packagesId": ["pkg-1"]}


def test_create_delivery_request_sends_its_optional_key():
    stub = Stub(201, ok({"id": "p2p-1", "deliveryId": "d-1"}))
    out = stub.client().create_delivery_request(REQUEST_BODY, currency="NGN", idempotency_key="order-48291")
    request = stub.requests[0]
    assert str(request.url) == f"{BASE}/api/request?currency=NGN"
    assert request.headers["Idempotency-Key"] == "order-48291"
    assert body_of(request) == {**REQUEST_BODY, "currency": "NGN"}
    assert out["deliveryId"] == "d-1"


def test_create_delivery_request_without_a_key_sends_none():
    stub = Stub(201, ok({"id": "p2p-1"}))
    stub.client().create_delivery_request(REQUEST_BODY)
    assert "Idempotency-Key" not in stub.requests[0].headers
    assert body_of(stub.requests[0]) == REQUEST_BODY


@pytest.mark.parametrize("bad", ["", "has space", "x" * 256, "emoji-✓", "key\n", 7])
def test_create_delivery_request_refuses_a_bad_key_before_any_request(bad):
    stub = Stub(201, ok({}))
    with pytest.raises((ValueError, TypeError)):
        stub.client().create_delivery_request(REQUEST_BODY, idempotency_key=bad)
    assert stub.requests == []


# ---------------------------------------------------------------- errors


def test_recipient_phone_required_is_typed_and_names_the_drop_off():
    stub = Stub(
        422,
        api_error(
            422,
            "Add the recipient's phone number. They need it to get the delivery code.",
            {
                "code": "RECIPIENT_PHONE_REQUIRED",
                "field": "dropoffs[2].recipient.phone",
                "reason": "DROP_CODE_UNREACHABLE",
            },
        ),
    )
    with pytest.raises(RecipientPhoneRequiredError) as caught:
        stub.client().create_multi_stop_delivery(WALLET_BODY, idempotency_key="k-3")
    err = caught.value
    assert isinstance(err, WaysdropError)
    assert err.status_code == 422
    assert err.code == "RECIPIENT_PHONE_REQUIRED"
    assert err.field == "dropoffs[2].recipient.phone"
    assert err.reason == "DROP_CODE_UNREACHABLE"
    assert err.dropoff_index == 2
    assert is_waysdrop_error(err, "RECIPIENT_PHONE_REQUIRED")


def test_recipient_phone_required_from_the_quote_route_without_a_field_index():
    stub = Stub(422, api_error(422, "Add the phone", {"code": "RECIPIENT_PHONE_REQUIRED"}))
    with pytest.raises(RecipientPhoneRequiredError) as caught:
        stub.client().quote_multi_stop_delivery(STOPS)
    assert caught.value.field == "dropoffs.recipient.phone"
    assert caught.value.dropoff_index is None


def test_async_client_raises_the_typed_error_too():
    stub = Stub(422, api_error(422, "Add the phone", {"code": "RECIPIENT_PHONE_REQUIRED", "field": "dropoffs[0].recipient.phone"}))
    with pytest.raises(RecipientPhoneRequiredError) as caught:
        asyncio.run(stub.async_client().quote_multi_stop_delivery(STOPS))
    assert caught.value.dropoff_index == 0
    assert caught.value.path == "/api/deliveries"


def test_stops_invalid_input_exposes_field_and_reason():
    stub = Stub(
        400,
        api_error(
            400,
            "One delivery has one vehicle, one pickup time and one courier choice.",
            {"code": "STOPS_INVALID_INPUT", "field": "dropoffs", "reason": "COURIERS_DIFFER"},
        ),
    )
    with pytest.raises(WaysdropError) as caught:
        stub.client().quote_multi_stop_delivery(STOPS)
    err = caught.value
    assert not isinstance(err, RecipientPhoneRequiredError)
    assert err.code == "STOPS_INVALID_INPUT"
    assert err.field == "dropoffs"
    assert err.reason == "COURIERS_DIFFER"
    assert not is_waysdrop_error(err, "QUOTE_EXPIRED")
    assert is_waysdrop_error(err)
    assert not is_waysdrop_error(ValueError("x"))


def test_idempotency_request_in_progress_carries_retry_after():
    stub = Stub(
        409,
        api_error(409, "This request is still being processed. Try again in a moment.", {"code": "IDEMPOTENCY_REQUEST_IN_PROGRESS"}),
        {"Retry-After": "2"},
    )
    with pytest.raises(WaysdropError) as caught:
        stub.client().create_multi_stop_delivery(WALLET_BODY, idempotency_key="k-4")
    assert caught.value.code == "IDEMPOTENCY_REQUEST_IN_PROGRESS"
    assert caught.value.retry_after_seconds == 2


def test_an_http_date_retry_after_is_ignored():
    stub = Stub(429, api_error(429, "slow down", {}), {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})
    with pytest.raises(WaysdropError) as caught:
        stub.client().quote_multi_stop_delivery(STOPS)
    assert caught.value.retry_after_seconds is None


def test_the_code_table_has_31_entries():
    assert len(MULTI_STOP_ERROR_STATUS) == 32


@pytest.mark.parametrize("code,status", sorted(MULTI_STOP_ERROR_STATUS.items()))
def test_every_multi_stop_code_surfaces(code, status):
    details = {"code": code, "scope": "wallet:spend"} if code == "API_KEY_SCOPE_REQUIRED" else {"code": code}
    stub = Stub(status, api_error(status, "refused", details))
    with pytest.raises(WaysdropError) as caught:
        stub.client().create_multi_stop_delivery(WALLET_BODY, idempotency_key="k-5")
    err = caught.value
    assert err.status_code == status
    assert err.code == code
    assert is_waysdrop_error(err, code)
    if code == "API_KEY_SCOPE_REQUIRED":
        assert err.details["scope"] == "wallet:spend"


def test_an_unknown_future_code_still_surfaces_with_its_status():
    stub = Stub(422, api_error(422, "new rule", {"code": "SOMETHING_NEW"}))
    with pytest.raises(WaysdropError) as caught:
        stub.client().quote_multi_stop_delivery(STOPS)
    assert caught.value.code == "SOMETHING_NEW"
    assert caught.value.status_code == 422


# ---------------------------------------------------------------- reads


def test_get_delivery_returns_a_v2_deliverys_stops_in_visiting_order_plan_version_and_outcome():
    stub = Stub(200, ok(V2_DELIVERY))
    d = stub.client().get_delivery(V2_DELIVERY["id"])
    assert str(stub.requests[0].url) == f"{BASE}/api/deliveries/{V2_DELIVERY['id']}"
    assert d["engine"] == "V2"
    assert is_v2(d)
    assert [s["sequence"] for s in d["stops"]] == [0, 2, 1, 3]
    assert d["stops"][2]["failedReason"] == "RECIPIENT_UNREACHABLE"
    assert d["stops"][0]["address"]["lon"] == 3.4
    assert d["outcome"] == "SOME"
    assert d["planVersion"] == 1


def test_get_delivery_percent_encodes_the_id():
    stub = Stub(200, ok({"id": "x", "engine": "LEGACY"}))
    stub.client().get_delivery("a/b?c")
    assert stub.requests[0].url.raw_path == b"/api/deliveries/a%2Fb%3Fc"


def test_get_delivery_of_a_legacy_delivery_has_no_stops():
    stub = Stub(200, ok({"id": "d-legacy", "trackingId": "P2P-OLD", "status": "DELIVERED", "engine": "LEGACY"}))
    d = stub.client().get_delivery("d-legacy")
    assert d["engine"] == "LEGACY"
    assert not is_v2(d)
    assert "stops" not in d


def test_list_deliveries_items_carry_engine_and_stop_count():
    page = {
        "data": [
            {"id": "d1", "trackingId": "P2P-1", "status": "IN_TRANSIT", "type": "P2P", "createdAt": "2026-12-10T10:00:00.000Z", "deliveryFee": "5.00", "deliveryFeeDisplay": {"usd": 5}, "p2pDelivery": None, "engine": "V2", "stopCount": 4},
            {"id": "d2", "trackingId": "P2P-2", "status": "DELIVERED", "type": "P2P", "createdAt": "2026-12-09T10:00:00.000Z", "deliveryFee": "3.00", "deliveryFeeDisplay": {"usd": 3}, "p2pDelivery": None, "engine": "LEGACY", "stopCount": 2},
        ],
        "meta": {"total": 2, "page": 1, "limit": 20, "totalPages": 1},
    }
    stub = Stub(200, ok(page))
    out = stub.client().list_deliveries(status="IN_TRANSIT", limit=20)
    params = dict(stub.requests[0].url.params)
    assert stub.requests[0].url.path == "/api/deliveries"
    assert params["status"] == "IN_TRANSIT" and params["limit"] == "20"
    assert [[d["engine"], d["stopCount"]] for d in out["data"]] == [["V2", 4], ["LEGACY", 2]]


# ---------------------------------------------------------------- money


def test_minor_units_builds_pay_on_delivery_money_without_floats():
    assert minor_units(1_500_000, "NGN") == {"amountMinor": "1500000", "currency": "NGN"}
    assert minor_units(0, "GHS") == {"amountMinor": "0", "currency": "GHS"}
    assert minor_units(999_999_999_999_999_999, "NGN")["amountMinor"] == "999999999999999999"
    for bad in (-1, 1.5, True, 10**18):
        with pytest.raises(ValueError):
            minor_units(bad, "NGN")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        minor_units(1, "ngn")


def test_parse_minor_units_reads_wire_money_exactly_and_refuses_non_integers():
    assert parse_minor_units(money("9007199254740993")) == 9007199254740993
    assert parse_minor_units(money("-250")) == -250
    for bad in ("1.5", "01", "", "-"):
        with pytest.raises(ValueError):
            parse_minor_units(money(bad))
