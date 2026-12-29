"""A reused idempotency key, `condition`, `credit`, and the new error codes."""

import json
import pickle
from typing import Any, Optional

import httpx
import pytest

from waysdrop import (
    CANCEL_DELIVERY_ERROR_STATUS,
    COMMON_ERROR_STATUS,
    MULTI_STOP_ERROR_STATUS,
    PAYMENT_ERROR_STATUS,
    WaysdropClient,
    WaysdropError,
    is_waysdrop_error,
    waysdrop_error_from,
)

KEY = "wsp_staging_" + "a" * 64
STORE = "0193b2f4-0000-7000-8000-00000000b001"


class Stub:
    def __init__(self, status: int, payload: Any) -> None:
        self.requests: list[httpx.Request] = []
        self._status = status
        self._payload = payload

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        body = {"success": True, "data": self._payload} if self._status < 300 else self._payload
        return httpx.Response(self._status, json=body)

    def client(self) -> WaysdropClient:
        return WaysdropClient(KEY, client=httpx.Client(transport=httpx.MockTransport(self)))


def test_a_reused_idempotency_key_is_a_409_sent_once() -> None:
    stub = Stub(409, {"statusCode": 409, "message": "Used.", "details": {"code": "IDEMPOTENCY_KEY_REUSED"}})
    with pytest.raises(WaysdropError) as caught:
        stub.client().create_delivery_request({}, idempotency_key="k-1")
    assert (caught.value.status_code, caught.value.code) == (409, "IDEMPOTENCY_KEY_REUSED")
    assert is_waysdrop_error(caught.value, "IDEMPOTENCY_KEY_REUSED")
    assert len(stub.requests) == 1


@pytest.mark.parametrize("product", [{"condition": "NEW"}, {"condition": "USED"}, {"condition": None}, {}])
def test_a_products_condition_is_read(product: dict) -> None:
    client = Stub(200, product).client()
    assert client.storefront.catalogue.get_product(STORE, "shoes") == product


@pytest.mark.parametrize("fields", [{"condition": "USED"}, {"condition": None}, {}])
def test_a_synced_condition_is_sent_as_given(fields: dict) -> None:
    stub = Stub(200, {"items": []})
    product: Any = {"sku": "BX-1", **fields}
    stub.client().storefront.catalogue.sync_products(STORE, {"products": [product]}, idempotency_key="k-2")
    assert json.loads(stub.requests[0].content) == {"products": [{"sku": "BX-1", **fields}]}


@pytest.mark.parametrize("answer", [{"credit": {"minor": "1000000", "currency": "NGN"}}, {"credit": None}, {}])
def test_the_checkouts_credit_is_read(answer: dict) -> None:
    assert Stub(200, answer).client().create_payment_checkout({"amount": 10000}) == answer


def test_the_new_codes_have_their_statuses() -> None:
    assert COMMON_ERROR_STATUS["API_KEY_STORE_SUSPENDED"] == 403
    assert MULTI_STOP_ERROR_STATUS["CURRENCY_UNAVAILABLE"] == 422
    assert MULTI_STOP_ERROR_STATUS["PAYMENT_UNAVAILABLE"] == 422
    assert PAYMENT_ERROR_STATUS == {"PAYMENT_UNAVAILABLE": 422, "TOP_UP_OVER_MAXIMUM": 422}
    assert CANCEL_DELIVERY_ERROR_STATUS == {"DELIVERY_NOT_CANCELLABLE": 409}


ERRORS = [{"field": "url", "message": "bad"}]


@pytest.mark.parametrize("details", [None, {"code": "VALIDATION_FAILED"}])
def test_an_error_with_top_errors_survives_pickle(details: Optional[dict]) -> None:
    body: dict = {"message": "x", "errors": ERRORS}
    if details is not None:
        body["details"] = dict(details)
    err = waysdrop_error_from(body, status_code=400)
    assert body.get("details") == details  # the body itself is not changed
    revived = pickle.loads(pickle.dumps(err))
    assert revived.errors == ERRORS
    assert revived.details == {**(details or {}), "errors": ERRORS}


def test_details_errors_and_the_top_quota_win() -> None:
    body = {
        "message": "x",
        "errors": [{"field": "top", "message": "top"}],
        "quota": {"limit": 1},
        "details": {"errors": ERRORS, "quota": {"limit": 2}},
    }
    err = waysdrop_error_from(body, status_code=400)
    assert (err.errors, err.quota) == (ERRORS, {"limit": 1})
    assert waysdrop_error_from({"details": {"quota": "soon"}}, status_code=429).quota is None
