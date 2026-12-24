#!/usr/bin/env python3
import sys
import json
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "waysdrop"


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SRC / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def bootstrap_package() -> None:
    pkg = importlib.util.module_from_spec(
        importlib.util.spec_from_loader("waysdrop", loader=None)
    )
    sys.modules["waysdrop"] = pkg
    types_mod = load_module("waysdrop.types", "types.py")
    sys.modules["waysdrop.types"] = types_mod
    oauth_pkg = importlib.util.module_from_spec(
        importlib.util.spec_from_loader("waysdrop.oauth", loader=None)
    )
    sys.modules["waysdrop.oauth"] = oauth_pkg
    oauth_types = load_module("waysdrop.oauth.types", "oauth/types.py")
    sys.modules["waysdrop.oauth.types"] = oauth_types


bootstrap_package()
errors = load_module("waysdrop_errors", "errors.py")
money = load_module("waysdrop_money", "money.py")
webhooks = load_module("waysdrop_webhooks", "webhooks.py")
oauth_errors = load_module("waysdrop_oauth_errors", "oauth/errors.py")
oauth_pkce = load_module("waysdrop_oauth_pkce", "oauth/pkce.py")
oauth_authorize = load_module("waysdrop_oauth_authorize", "oauth/authorize.py")

FIXTURE = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "signature.json").read_text()
)


def test_validate_api_key():
    try:
        errors.validate_api_key("bad")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    errors.validate_api_key(FIXTURE["apiKey"])


def test_infer_base_url():
    assert errors.infer_base_url(FIXTURE["apiKey"]) == "https://staging-api.waysdrop.com"


def test_verify_signature():
    assert webhooks.verify_signature(FIXTURE["rawBody"], FIXTURE["signature"], FIXTURE["apiKey"])
    assert not webhooks.verify_signature(FIXTURE["rawBody"], "bad", FIXTURE["apiKey"])


def test_parse_webhook():
    parsed = webhooks.parse_webhook(FIXTURE["rawBody"])
    assert parsed["event"] == "p2p.delivery.created"
    assert parsed["data"]["trackingId"] == "P2P-TEST-001"


def test_waysdrop_error():
    err = errors.WaysdropError("quota", status_code=429, quota={"limit": 1000})
    assert err.status_code == 429
    assert err.code is None


def test_waysdrop_error_code_for_removed_size():
    err = errors.WaysdropError(
        "Package size is no longer accepted. Send weight {value, unit} instead",
        status_code=400,
        details={"code": "PACKAGE_SIZE_REMOVED", "field": "size"},
    )
    assert err.code == "PACKAGE_SIZE_REMOVED"


def test_recipient_phone_required_error():
    err = errors.waysdrop_error_from(
        {
            "statusCode": 422,
            "message": "Add the phone",
            "details": {"code": "RECIPIENT_PHONE_REQUIRED", "field": "dropoffs[2].recipient.phone", "reason": "DROP_CODE_UNREACHABLE"},
        },
        status_code=422,
        retry_after="2",
    )
    assert isinstance(err, errors.RecipientPhoneRequiredError)
    assert isinstance(err, errors.WaysdropError)
    assert (err.field, err.reason, err.dropoff_index, err.retry_after_seconds) == (
        "dropoffs[2].recipient.phone",
        errors.DROP_CODE_UNREACHABLE,
        2,
        2,
    )
    assert errors.is_waysdrop_error(err, "RECIPIENT_PHONE_REQUIRED")
    bare = errors.waysdrop_error_from({"details": {"code": "RECIPIENT_PHONE_REQUIRED"}}, status_code=422)
    assert (bare.field, bare.dropoff_index) == ("dropoffs.recipient.phone", None)


def test_base_error_reads_field_reason_and_retry_after():
    err = errors.waysdrop_error_from(
        {"message": "x", "details": {"code": "STOPS_INVALID_INPUT", "field": "dropoffs", "reason": "COURIERS_DIFFER"}},
        status_code=400,
        retry_after="Wed, 21 Oct 2026 07:28:00 GMT",
    )
    assert not isinstance(err, errors.RecipientPhoneRequiredError)
    assert (err.field, err.reason, err.retry_after_seconds) == ("dropoffs", "COURIERS_DIFFER", None)
    assert not errors.is_waysdrop_error(err, "QUOTE_EXPIRED")
    assert len(errors.MULTI_STOP_ERROR_STATUS) == 32


def test_error_fields_from_the_body():
    body = {
        "message": "Check the fields.",
        "correlationId": "corr-1",
        "details": {
            "code": "VALIDATION_FAILED",
            "nextStep": "Fix the fields.",
            "errors": [{"field": "limit", "message": "at most 50"}, {"field": "x"}, "text"],
        },
    }
    err = errors.waysdrop_error_from(body, status_code=400, correlation_id="from-header")
    assert err.errors == [{"field": "limit", "message": "at most 50"}]
    assert (err.next_step, err.correlation_id) == ("Fix the fields.", "corr-1")
    bare = errors.waysdrop_error_from({"details": {"errors": None}}, status_code=400, correlation_id="from-header")
    assert (bare.errors, bare.next_step, bare.correlation_id) == ([], None, "from-header")


def test_common_and_storefront_codes():
    assert errors.COMMON_ERROR_STATUS["SERVICE_BUSY"] == 503
    assert errors.STOREFRONT_ERROR_STATUS["PHONE_COUNTRY_UNAVAILABLE"] == 422
    assert errors.STOREFRONT_ERROR_STATUS["PRICING_UNAVAILABLE"] == 503
    assert errors.MULTI_STOP_ERROR_STATUS["PRICING_UNAVAILABLE"] == 422


def test_minor_units():
    assert money.minor_units(1_500_000, "NGN") == {"amountMinor": "1500000", "currency": "NGN"}
    assert money.parse_minor_units({"amountMinor": "9007199254740993", "currency": "NGN"}) == 9007199254740993
    for bad in (-1, 1.5, True, 10**18):
        try:
            money.minor_units(bad, "NGN")
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
    for bad in ("1.5", "01"):
        try:
            money.parse_minor_units({"amountMinor": bad, "currency": "NGN"})
            raise AssertionError("expected ValueError")
        except ValueError:
            pass


def test_package_types_have_weight_not_size():
    types_mod = sys.modules["waysdrop.types"]
    assert set(types_mod.PackageWeightUnit.__args__) == {"kg", "g", "lb", "t", "l"}
    assert not hasattr(types_mod, "PackageSize")
    assert "size" not in types_mod.DeliveryPackage.__annotations__
    assert "weightDetail" in types_mod.DeliveryPackage.__annotations__
    assert types_mod.CreatePackageBody.__required_keys__ >= {"name", "quantity", "weight"}
    assert types_mod.EditPackageBody.__required_keys__ == {"packageId"}


OAUTH_FIXTURE = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "oauth.json").read_text()
)


def test_oauth_client_id():
    try:
        oauth_errors.validate_client_id("bad")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    oauth_errors.validate_client_id(OAUTH_FIXTURE["clientId"])


def test_oauth_pkce_vector():
    assert (
        oauth_pkce.generate_code_challenge(OAUTH_FIXTURE["code_verifier"], "S256")
        == OAUTH_FIXTURE["code_challenge"]
    )


def test_oauth_build_authorize_url():
    pair = oauth_pkce.generate_pkce_pair()
    discovery = OAUTH_FIXTURE["discovery"]
    url = oauth_authorize.build_authorize_url(
        discovery["authorization_endpoint"],
        OAUTH_FIXTURE["clientId"],
        OAUTH_FIXTURE["redirectUri"],
        scope="openid profile",
        state="xyz",
        pkce=pair,
    )
    assert "client_id=" in url
    assert "code_challenge=" in url


if __name__ == "__main__":
    test_validate_api_key()
    test_infer_base_url()
    test_verify_signature()
    test_parse_webhook()
    test_waysdrop_error()
    test_waysdrop_error_code_for_removed_size()
    test_recipient_phone_required_error()
    test_base_error_reads_field_reason_and_retry_after()
    test_error_fields_from_the_body()
    test_common_and_storefront_codes()
    test_minor_units()
    test_package_types_have_weight_not_size()
    test_oauth_client_id()
    test_oauth_pkce_vector()
    test_oauth_build_authorize_url()
    print("all tests passed")
