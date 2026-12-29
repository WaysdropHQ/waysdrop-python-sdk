import hashlib
import hmac
import json
import math
import random
import time
from pathlib import Path
from typing import Callable, Sequence

import pytest

import waysdrop
from waysdrop import (
    WEBHOOK_SIGNATURE_ERROR_REASONS,
    WEBHOOK_V2_DEFAULT_TOLERANCE_SECONDS,
    WebhookSignatureError,
    construct_webhook_event_v2,
    is_webhook_signature_error,
    verify_signature,
    verify_webhook_v2,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SPEC = json.loads((FIXTURES / "webhook-v2-signature.json").read_text())
SERVER = json.loads((FIXTURES / "webhook-v2-server-vectors.json").read_text())

T = 1764064800
BODY = '{"id":"evt_1","type":"ping"}'
S1 = "whsec_test_secret_1"
S2 = "whsec_test_secret_2"
SIG1 = "2d8c9de56f2119e98f2d7a387ed72076c1ac7cc613657e59acbcd83540bc523f"
ZEROS = "0" * 64


def at(sec: float) -> Callable[[], float]:
    return lambda: sec


def sign(secrets: Sequence[str], t: object, body: object) -> str:
    """Independent signer (the server's algorithm), for generated cases."""
    raw = body.encode("utf-8") if isinstance(body, str) else bytes(body)  # type: ignore[arg-type]
    return ",".join(
        [f"t={t}"]
        + ["v1=" + hmac.new(s.encode(), f"{t}.".encode() + raw, hashlib.sha256).hexdigest() for s in secrets]
    )


def outcome(fn: Callable[[], object]) -> str:
    """Runs fn and returns the reason it raised, or "OK"."""
    try:
        fn()
    except WebhookSignatureError as err:
        return err.reason
    return "OK"


# 0. the spec's constants
def test_reasons_match_the_specs_six_codes():
    assert sorted(WEBHOOK_SIGNATURE_ERROR_REASONS) == sorted(SPEC["errorCodes"])
    assert WEBHOOK_V2_DEFAULT_TOLERANCE_SECONDS == SPEC["defaultToleranceSec"]


# 1. every signing vector verifies, and our signer reproduces the header
@pytest.mark.parametrize("v", SPEC["signing"], ids=lambda v: v["name"])
def test_spec_signing_vector_verifies(v):
    verify_webhook_v2(v["rawBody"], v["header"], v["secrets"], now=at(v["timestamp"]))
    assert sign(v["secrets"], v["timestamp"], v["rawBody"]) == v["header"]


# 2. every verification vector gives `expected` (through construct, so INVALID_JSON is reachable)
@pytest.mark.parametrize("v", SPEC["verification"], ids=lambda v: v["name"])
def test_spec_verification_vector(v):
    assert (
        outcome(
            lambda: construct_webhook_event_v2(
                v["rawBody"],
                v["header"],
                v["secrets"],
                tolerance_seconds=v["toleranceSec"],
                now=at(v["now"]),
            )
        )
        == v["expected"]
    )


# 3. server-signer vectors: string and bytes, and each secret alone
@pytest.mark.parametrize("v", SERVER["vectors"], ids=lambda v: v["name"])
def test_server_signer_vector(v):
    data = bytes.fromhex(v["rawBodyHex"])
    assert data.decode("utf-8") == v["rawBody"]
    for body in (v["rawBody"], data, bytearray(data), memoryview(data)):
        verify_webhook_v2(body, v["header"], v["secrets"], now=at(v["timestamp"]))
    for s in v["secrets"]:
        verify_webhook_v2(v["rawBody"], v["header"], s, now=at(v["timestamp"]))


# 4. tampering and a wrong secret
def test_tampered_body_is_signature_mismatch():
    header = f"t={T},v1={SIG1}"
    assert outcome(lambda: verify_webhook_v2(BODY + " ", header, S1, now=at(T))) == "SIGNATURE_MISMATCH"
    flipped = bytearray(BODY.encode())
    flipped[5] ^= 1
    assert outcome(lambda: verify_webhook_v2(bytes(flipped), header, S1, now=at(T))) == "SIGNATURE_MISMATCH"


def test_wrong_secret_is_signature_mismatch():
    assert (
        outcome(lambda: verify_webhook_v2(BODY, f"t={T},v1={SIG1}", ["whsec_wrong"], now=at(T)))
        == "SIGNATURE_MISMATCH"
    )


# 5. tolerance
def test_old_and_future_timestamps_are_refused_and_the_boundary_is_inclusive():
    header = f"t={T},v1={SIG1}"
    assert outcome(lambda: verify_webhook_v2(BODY, header, S1, now=at(T + 300))) == "OK"
    assert outcome(lambda: verify_webhook_v2(BODY, header, S1, now=at(T - 300))) == "OK"
    for skew in (301, -301):
        assert (
            outcome(lambda: verify_webhook_v2(BODY, header, S1, now=at(T + skew)))
            == "TIMESTAMP_OUT_OF_TOLERANCE"
        )
    assert (
        outcome(lambda: verify_webhook_v2(BODY, header, S1, tolerance_seconds=10, now=at(T + 11)))
        == "TIMESTAMP_OUT_OF_TOLERANCE"
    )
    # Default clock: a header from 2025 is long expired.
    assert outcome(lambda: verify_webhook_v2(BODY, header, S1)) == "TIMESTAMP_OUT_OF_TOLERANCE"
    # A current header with the default clock verifies.
    verify_webhook_v2(BODY, sign([S1], math.floor(time.time()), BODY), S1)


# 9. leading zero: the MAC covers t as sent
def test_the_mac_covers_t_as_sent_leading_zeros_are_not_the_same_t():
    assert outcome(lambda: verify_webhook_v2(BODY, f"t=0{T},v1={SIG1}", S1, now=at(T))) == "SIGNATURE_MISMATCH"
    verify_webhook_v2(BODY, sign([S1], f"0{T}", BODY), S1, now=at(T))


# 6. rotation
def test_rotation_two_v1_either_secret_alone_or_both():
    header = sign([S1, S2], T, BODY)
    for secrets in ([S1], [S2], [S1, S2], [S2, S1], ["whsec_x", S2]):
        verify_webhook_v2(BODY, header, secrets, now=at(T))
    # Header from before the rotation, receiver already holds both secrets.
    verify_webhook_v2(BODY, sign([S1], T, BODY), [S2, S1], now=at(T))
    assert (
        outcome(lambda: verify_webhook_v2(BODY, header, ["whsec_x", "whsec_y"], now=at(T)))
        == "SIGNATURE_MISMATCH"
    )


# 7. malformed headers
MALFORMED = [
    "garbage",
    "t=",
    f"v1={SIG1}",
    f"t={T}",
    f"t={T},",
    f",t={T},v1={SIG1}",
    f"t={T},=x,v1={SIG1}",
    f"t={T},v1",
    f"t=-1,v1={SIG1}",
    f"t=1.5,v1={SIG1}",
    f"t=0x10,v1={SIG1}",
    f"t=1234567890123,v1={SIG1}",
    f"t={T},t={T},v1={SIG1}",
    f"t= {T},v1={SIG1}",
    f"t={T}, v1={SIG1}",
    f"t={T},v1={SIG1[1:]}",
    f"t={T},v1={SIG1}0",
    f"t={T},v1={SIG1.upper()}",
    f"t={T},v1={'z' * 64}",
    f"t={T},v1={SIG1}," + "x" * 1024,
    # Not in the spec list: a trailing newline and non-ASCII digits are not digits.
    f"t={T}\n,v1={SIG1}",
    f"t={T},v1={SIG1}\n",
    f"t={T},v1={SIG1},x=\u00e9",
    f"t={T},v1={SIG1},x=" + "\u00e9" * 600,
    f"t={T}\u0663,v1={SIG1}",
]


@pytest.mark.parametrize("header", MALFORMED)
def test_malformed_headers(header):
    assert outcome(lambda: verify_webhook_v2(BODY, header, S1, now=at(T))) == "MALFORMED_HEADER"


# 8. skipping
def test_unknown_schemes_and_bad_v1_are_skipped_and_at_most_8_v1_are_compared():
    verify_webhook_v2(BODY, f"v2=ab,t={T},x=y,v1={ZEROS},v1={SIG1}", S1, now=at(T))
    decoys = [f"v1={ZEROS}"] * 8
    assert (
        outcome(lambda: verify_webhook_v2(BODY, ",".join([f"t={T}", *decoys, f"v1={SIG1}"]), S1, now=at(T)))
        == "SIGNATURE_MISMATCH"
    )
    verify_webhook_v2(BODY, ",".join([f"t={T}", *decoys[1:], f"v1={SIG1}"]), S1, now=at(T))


# 10. order of checks
def test_check_order_header_then_secrets_then_format_then_time_then_mac():
    assert outcome(lambda: verify_webhook_v2(BODY, None, [], now=at(T))) == "MISSING_HEADER"
    assert outcome(lambda: verify_webhook_v2(BODY, None, S1, now=at(T))) == "MISSING_HEADER"
    assert outcome(lambda: verify_webhook_v2(BODY, "", S1, now=at(T))) == "MISSING_HEADER"
    assert outcome(lambda: verify_webhook_v2(BODY, "garbage", [], now=at(T))) == "NO_SECRETS"
    assert (
        outcome(lambda: verify_webhook_v2(BODY, f"t=1,v1={ZEROS}", S1, now=at(T)))
        == "TIMESTAMP_OUT_OF_TOLERANCE"
    )


# 11. secrets and options
@pytest.mark.parametrize("none", [None, "", [""], [], [None], ()])
def test_no_usable_secret_is_no_secrets(none):
    assert outcome(lambda: verify_webhook_v2(BODY, f"t={T},v1={SIG1}", none, now=at(T))) == "NO_SECRETS"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"tolerance_seconds": -1, "now": at(T)},
        {"tolerance_seconds": math.nan, "now": at(T)},
        {"tolerance_seconds": math.inf, "now": at(T)},
        {"now": at(math.nan)},
        {"now": at(math.inf)},
    ],
)
def test_bad_options_are_a_value_error_not_a_pass(kwargs):
    with pytest.raises(ValueError):
        verify_webhook_v2(BODY, f"t={T},v1={SIG1}", S1, **kwargs)


# 12. errors never leak
def test_errors_never_carry_the_secret_the_header_or_the_body():
    secret = "whsec_do_not_leak_me"
    with pytest.raises(WebhookSignatureError) as info:
        verify_webhook_v2("secret body text", f"t={T},v1={SIG1}", secret, now=at(T))
    err = info.value
    text = f"{err} {err!r} {err.args} {err.__dict__}"
    for leaked in (secret, SIG1, "secret body text"):
        assert leaked not in text
    assert err.reason == "SIGNATURE_MISMATCH"
    assert is_webhook_signature_error(err)
    assert is_webhook_signature_error(err, "SIGNATURE_MISMATCH")
    assert not is_webhook_signature_error(err, "NO_SECRETS")
    assert not is_webhook_signature_error(ValueError("x"))


# 13. construct
def test_construct_returns_the_parsed_event():
    ping = next(v for v in SPEC["signing"] if v["name"] == "ping-fixture-body")
    event = construct_webhook_event_v2(
        ping["rawBody"].encode(), ping["header"], ping["secrets"], now=at(ping["timestamp"])
    )
    assert event["type"] == "ping"
    assert event["data"]["object"]["object"] == "ping"  # type: ignore[index]
    assert event["sequence"] == 24


@pytest.mark.parametrize("body", ["not json", "", "{", '{"id":"e"} x', "\ufeff{}", "NaN"])
def test_construct_signed_but_not_json_is_invalid_json(body):
    assert (
        outcome(lambda: construct_webhook_event_v2(body, sign([S1], T, body), S1, now=at(T)))
        == "INVALID_JSON"
    )


def test_construct_signed_invalid_utf8_bytes_is_invalid_json():
    body = b'{"a":"\xff"}'
    assert (
        outcome(lambda: construct_webhook_event_v2(body, sign([S1], T, body), S1, now=at(T)))
        == "INVALID_JSON"
    )


@pytest.mark.parametrize("body", [b"\xef\xbb\xbf{}", b"[NaN]", b"[Infinity]", b'{"a":-Infinity}'])
def test_construct_bom_nan_and_infinity_bytes_are_invalid_json(body):
    assert (
        outcome(lambda: construct_webhook_event_v2(body, sign([S1], T, body), S1, now=at(T)))
        == "INVALID_JSON"
    )


def test_construct_verifies_before_parsing():
    assert (
        outcome(lambda: construct_webhook_event_v2("not json", f"t={T},v1={SIG1}", S1, now=at(T)))
        == "SIGNATURE_MISMATCH"
    )


# 14. seeded random loop
def test_property_random_bodies_secrets_and_times_round_trip_any_change_fails():
    rng = random.Random(0x5EED)

    def rand_bytes(n: int) -> bytes:
        return bytes(rng.randrange(256) for _ in range(n))

    for _ in range(300):
        body = rand_bytes(rng.randrange(512))
        secrets = ["whsec_" + rand_bytes(32).hex() for _ in range(1 + rng.randrange(3))]
        t = rng.randrange(2**31)
        header = sign(secrets, t, body)
        verify_webhook_v2(body, header, secrets[rng.randrange(len(secrets))], now=at(t + rng.randrange(601) - 300))

        if body:
            tampered = bytearray(body)
            tampered[rng.randrange(len(body))] ^= 1 << rng.randrange(8)
            assert outcome(lambda: verify_webhook_v2(bytes(tampered), header, secrets, now=at(t))) == "SIGNATURE_MISMATCH"
        appended = body + rand_bytes(1)
        assert outcome(lambda: verify_webhook_v2(appended, header, secrets, now=at(t))) == "SIGNATURE_MISMATCH"
        assert outcome(lambda: verify_webhook_v2(body, header, secrets[0] + "x", now=at(t))) == "SIGNATURE_MISMATCH"
        assert (
            outcome(lambda: verify_webhook_v2(body, header.replace(f"t={t}", f"t={t + 1}", 1), secrets, now=at(t)))
            == "SIGNATURE_MISMATCH"
        )


# legacy verifier unchanged, both on the root export
def test_the_legacy_verify_signature_is_unchanged_and_both_are_exported():
    key = "wsp_staging_" + "a" * 64
    sig = hmac.new(key.encode(), BODY.encode(), hashlib.sha256).hexdigest()
    assert verify_signature(BODY, sig, key) is True
    assert verify_signature(BODY, f"t={T},v1={sig}", key) is False
    assert waysdrop.verify_webhook_v2 is verify_webhook_v2
    assert waysdrop.WebhookSignatureError is WebhookSignatureError


@pytest.mark.parametrize("method", ["store", None, "drone"])
def test_delivery_method_comes_through_known_null_or_unknown(method):
    body = json.dumps(
        {"id": "evt_m", "type": "delivery.collected", "data": {"object": {"object": "delivery", "id": "d1", "method": method}}}
    )
    event = construct_webhook_event_v2(body, sign([S1], T, body), S1, now=at(T))
    read: "waysdrop.DeliveryMethod | None" = event["data"]["object"]["method"]
    assert read == method
