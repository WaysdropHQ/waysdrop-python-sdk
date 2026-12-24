"""`construct_courier_event` against the contract's signature cases and event examples."""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from typing import Any, Callable, Optional

import pytest

from waysdrop.courier import (
    COURIER_EVENT_TYPES,
    WebhookSignatureError,
    construct_courier_event,
)

FIXTURES = Path(__file__).resolve().parents[1] / "contract" / "courier" / "fixtures" / "webhooks" / "v2"
T = 1764064800


def at(second: float) -> Callable[[], float]:
    return lambda: second


def sign(secret: str, body: bytes, t: int = T) -> str:
    return hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()


def reason(body: Any, header: Optional[str], secrets: Any, now: float = T, **options: Any) -> str:
    try:
        construct_courier_event(body, header, secrets, now=at(now), **options)
    except WebhookSignatureError as error:
        return error.reason
    return "OK"


def test_every_case_of_the_contracts_signature_file() -> None:
    cases = json.loads((FIXTURES / "signature.json").read_text(encoding="utf-8"))["verification"]
    assert len(cases) > 20
    for case in cases:
        got = reason(
            case["rawBody"], case["header"], case["secrets"], case["now"], tolerance_seconds=case["toleranceSec"]
        )
        assert got == case["expected"], case["name"]


@pytest.mark.parametrize("kind", COURIER_EVENT_TYPES)
def test_each_event_as_sent_and_refused_when_one_byte_changed(kind: str) -> None:
    body = (FIXTURES / f"{kind}.json").read_bytes()
    header = f"t={T},v1={sign('whsec_a', body)}"
    event = construct_courier_event(body, header, "whsec_a", now=at(T))
    assert event["type"] == kind
    assert event == json.loads(body)
    changed = bytearray(body)
    changed[len(body) // 2] ^= 1
    assert reason(changed, header, "whsec_a") == "SIGNATURE_MISMATCH"


def test_while_a_secret_changes_the_old_and_the_new_one_both_work() -> None:
    body = b"{}"
    both = f"t={T},v1={sign('whsec_new', body)},v1={sign('whsec_old', body)}"
    assert reason(body, both, "whsec_new") == "OK"
    assert reason(body, both, "whsec_old") == "OK"
    assert reason(body, f"t={T},v1={sign('whsec_old', body)}", ["whsec_new", "whsec_old"]) == "OK"
    assert reason(body, both, ["whsec_new", None]) == "OK"
    assert reason(body, both, "whsec_other") == "SIGNATURE_MISMATCH"
    assert reason(body, both, [None, ""]) == "NO_SECRETS"
    assert reason(body, None, "whsec_new") == "MISSING_HEADER"


def test_300_seconds_old_is_accepted_301_is_not_and_the_time_cannot_be_changed() -> None:
    header = f"t={T},v1={sign('s', b'{}')}"
    assert reason("{}", header, "s", T + 300) == "OK"
    assert reason("{}", header, "s", T - 300) == "OK"
    assert reason("{}", header, "s", T + 301) == "TIMESTAMP_OUT_OF_TOLERANCE"
    assert reason("{}", header.replace(str(T), str(T + 1000)), "s", T + 1000) == "SIGNATURE_MISMATCH"


def test_the_websites_test_button_the_contracts_ping_is_one_of_the_types() -> None:
    body = (FIXTURES / "ping.json").read_bytes()
    event = construct_courier_event(body, f"t={T},v1={sign('whsec_a', body)}", "whsec_a", now=at(T))
    assert "ping" in COURIER_EVENT_TYPES
    assert event["type"] == "ping"
    assert event["livemode"] is True
    assert event["data"]["object"]["object"] == "ping"


def test_a_type_this_version_does_not_know_still_comes_through() -> None:
    body = json.dumps({"id": "evt_1", "type": "job.something_new", "data": {"object": {"x": 1}}}).encode()
    event = construct_courier_event(body, f"t={T},v1={sign('whsec_a', body)}", "whsec_a", now=at(T))
    assert event == json.loads(body)
    assert event["type"] not in COURIER_EVENT_TYPES


def test_parsed_json_instead_of_the_raw_body_says_how_to_fix_it() -> None:
    with pytest.raises(TypeError, match="request.get_data"):
        construct_courier_event({"id": "evt_1"}, "t=1,v1=a", "s")  # type: ignore[arg-type]
