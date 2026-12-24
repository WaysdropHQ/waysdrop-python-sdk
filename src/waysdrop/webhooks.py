from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
import sys
import time
from typing import Any, Callable, Literal, Mapping, Optional, Sequence, Union

if sys.version_info >= (3, 11):
    from typing import TypedDict
else:
    from typing_extensions import TypedDict

from waysdrop.types import WebhookEnvelope, WebhookEventName


def verify_signature(
    raw_body: Union[bytes, str],
    signature_header: str | None,
    api_key: str,
) -> bool:
    if not signature_header:
        return False
    body = raw_body if isinstance(raw_body, bytes) else raw_body.encode("utf-8")
    import hmac
    import hashlib

    expected = hmac.new(api_key.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


def parse_webhook(raw_body: Union[bytes, str]) -> WebhookEnvelope:
    text = raw_body if isinstance(raw_body, str) else raw_body.decode("utf-8")
    payload = json.loads(text)
    if "event" not in payload or "data" not in payload:
        raise ValueError("Invalid webhook payload: expected { event, data }")
    return {
        "event": payload["event"],
        "data": payload["data"],
    }


def parse_webhook_event(raw_body: Union[bytes, str]) -> WebhookEnvelope:
    return parse_webhook(raw_body)


def is_webhook_event(envelope: WebhookEnvelope, event: WebhookEventName) -> bool:
    return envelope["event"] == event


# ------------------------------------------------------------ signature (v2)

#: The request header that carries the v2 signature.
WEBHOOK_V2_SIGNATURE_HEADER = "Waysdrop-Signature"

#: Default allowed clock difference between Waysdrop and you, in seconds.
WEBHOOK_V2_DEFAULT_TOLERANCE_SECONDS = 300

#: Why a v2 webhook was refused, in the order the checks run. The same six
#: codes in every Waysdrop SDK (`fixtures/webhooks/v2/signature.json`).
WebhookSignatureErrorReason = Literal[
    "MISSING_HEADER",
    "NO_SECRETS",
    "MALFORMED_HEADER",
    "TIMESTAMP_OUT_OF_TOLERANCE",
    "SIGNATURE_MISMATCH",
    "INVALID_JSON",
]

WEBHOOK_SIGNATURE_ERROR_REASONS: tuple[WebhookSignatureErrorReason, ...] = (
    "MISSING_HEADER",
    "NO_SECRETS",
    "MALFORMED_HEADER",
    "TIMESTAMP_OUT_OF_TOLERANCE",
    "SIGNATURE_MISMATCH",
    "INVALID_JSON",
)

_REASON_MESSAGE: Mapping[str, str] = {
    "MISSING_HEADER": "The Waysdrop-Signature header is missing or empty",
    "NO_SECRETS": "No webhook signing secret is configured",
    "MALFORMED_HEADER": "The Waysdrop-Signature header is malformed",
    "TIMESTAMP_OUT_OF_TOLERANCE": "The webhook timestamp is outside the allowed tolerance",
    "SIGNATURE_MISMATCH": "No signature in the header matches the body for any configured secret",
    "INVALID_JSON": "The signed webhook body is not valid JSON",
}


class WebhookSignatureError(Exception):
    """A v2 webhook was refused. Answer the request with 400 (or 401) and do not
    act on it. The message never contains the body, the header or a secret."""

    reason: WebhookSignatureErrorReason

    def __init__(self, reason: WebhookSignatureErrorReason) -> None:
        super().__init__(_REASON_MESSAGE[reason])
        self.reason = reason

    def __reduce__(self) -> Any:
        # The default way of pickling an exception would pass the message as `reason`.
        return type(self), (self.reason,), self.__dict__


def is_webhook_signature_error(
    err: object, reason: Optional[WebhookSignatureErrorReason] = None
) -> bool:
    """True when `err` is a `WebhookSignatureError`, optionally with this `reason`."""
    return isinstance(err, WebhookSignatureError) and (reason is None or err.reason == reason)


class WebhookEventAccountV2(TypedDict):
    id: str


class WebhookEventV2(TypedDict):
    """A verified v2 event. `type` is a plain string: Waysdrop adds types over
    time, so keep a default branch when you branch on it. Dedupe on `id`; drop an
    event whose `sequence` is lower than one already applied for the same
    `data["object"]["object"]` + `data["object"]["id"]`. For the Storefront
    types, narrow it with `is_storefront_webhook_event`.

    On `order.*`, `subtotal`, `deliveryFee` and `total` are in US dollars, and so is
    `amount` on `payment.*`; `charge` is the money in the shopper's currency (it can be
    None or missing on an older order)."""

    id: str
    type: str
    apiVersion: str
    createdAt: str
    livemode: bool
    account: WebhookEventAccountV2
    sequence: int
    data: Mapping[str, object]


#: One secret or several (current and previous during a rotation). Empty and
#: unset entries are skipped, so an unset env var is NO_SECRETS, not a crash.
WebhookSecretsV2 = Union[str, Sequence[Optional[str]], None]

_MAX_HEADER_LENGTH = 1024
_MAX_V1_SIGNATURES = 8
# `[0-9]`, not `\d` (which matches other scripts' digits), and fullmatch, not `$`
# (which allows a trailing newline).
_TIMESTAMP = re.compile(r"[0-9]{1,12}", re.ASCII)
_V1_HEX = re.compile(r"[0-9a-f]{64}", re.ASCII)


def _malformed() -> WebhookSignatureError:
    return WebhookSignatureError("MALFORMED_HEADER")


def _parse_signature_header(header: str) -> tuple[int, str, list[bytes]]:
    """`t=<1-12 digits>,v1=<64 lowercase hex>[,v1=...]`. Unknown keys (a future
    `v2=`) and v1 values that are not 64 lowercase hex are ignored; at most the
    first 8 usable v1 values are kept. No whitespace is trimmed. A part without
    a key (`=` missing or first), a repeated or bad `t`, no `t`, or no usable
    v1 is malformed. O(header length), bounded by 1024.

    Returns the timestamp, the `t` digits as sent (the MAC covers that text) and
    the signatures as raw bytes."""
    # Any non-ASCII character is malformed, so the character count is the byte count.
    if len(header) > _MAX_HEADER_LENGTH or not header.isascii():
        raise _malformed()
    timestamp_text: Optional[str] = None
    signatures: list[bytes] = []
    for part in header.split(","):
        eq = part.find("=")
        if eq <= 0:
            raise _malformed()
        key, value = part[:eq], part[eq + 1 :]
        if key == "t":
            if timestamp_text is not None or _TIMESTAMP.fullmatch(value) is None:
                raise _malformed()
            timestamp_text = value
        elif key == "v1" and _V1_HEX.fullmatch(value) and len(signatures) < _MAX_V1_SIGNATURES:
            signatures.append(bytes.fromhex(value))
    if timestamp_text is None or not signatures:
        raise _malformed()
    return int(timestamp_text), timestamp_text, signatures


def _usable_secrets(secret: WebhookSecretsV2) -> list[str]:
    if isinstance(secret, str):
        items: Sequence[object] = [secret]
    elif isinstance(secret, Sequence):
        items = secret
    else:
        items = []
    return [s for s in items if isinstance(s, str) and len(s) > 0]


def _resolve_options(
    tolerance_seconds: float, now: Optional[Callable[[], float]]
) -> tuple[float, float]:
    if (
        isinstance(tolerance_seconds, bool)
        or not isinstance(tolerance_seconds, (int, float))
        or not math.isfinite(tolerance_seconds)
        or tolerance_seconds < 0
    ):
        raise ValueError("tolerance_seconds must be a finite number >= 0")
    now_sec = now() if now is not None else math.floor(time.time())
    if (
        isinstance(now_sec, bool)
        or not isinstance(now_sec, (int, float))
        or not math.isfinite(now_sec)
    ):
        raise ValueError("now() must return unix seconds")
    return tolerance_seconds, now_sec


def _to_bytes(raw_body: Union[bytes, bytearray, memoryview, str]) -> bytes:
    return raw_body.encode("utf-8") if isinstance(raw_body, str) else bytes(raw_body)


def verify_webhook_v2(
    raw_body: Union[bytes, bytearray, memoryview, str],
    header: Optional[str],
    secret: WebhookSecretsV2,
    *,
    tolerance_seconds: float = WEBHOOK_V2_DEFAULT_TOLERANCE_SECONDS,
    now: Optional[Callable[[], float]] = None,
) -> None:
    """Verifies the `Waysdrop-Signature` header of a v2 webhook against the RAW
    request body (the exact bytes received, never a re-serialised object).
    Raises `WebhookSignatureError` on any failure; returns normally only when a
    v1 signature matches one of your secrets and the timestamp is within
    tolerance. Pass every live secret during a rotation (current and previous).

    `now` returns unix SECONDS (not milliseconds), for tests. Bad options raise
    `ValueError`, never a pass.

    Every secret is compared with every v1 signature in constant time, with no
    early exit. O(S * V + S * body length) for S secrets and V <= 8 signatures."""
    if not isinstance(header, str) or len(header) == 0:
        raise WebhookSignatureError("MISSING_HEADER")
    secrets = _usable_secrets(secret)
    if not secrets:
        raise WebhookSignatureError("NO_SECRETS")
    timestamp, timestamp_text, signatures = _parse_signature_header(header)
    tolerance, now_sec = _resolve_options(tolerance_seconds, now)
    if abs(now_sec - timestamp) > tolerance:
        raise WebhookSignatureError("TIMESTAMP_OUT_OF_TOLERANCE")

    message = timestamp_text.encode("ascii") + b"." + _to_bytes(raw_body)
    matched = False
    for s in secrets:
        expected = hmac.new(s.encode("utf-8"), message, hashlib.sha256).digest()
        for sig in signatures:
            # Both are 32 bytes: the parser only keeps 64-hex values.
            matched = hmac.compare_digest(expected, sig) or matched
    if not matched:
        raise WebhookSignatureError("SIGNATURE_MISMATCH")


def _reject_constant(_name: str) -> None:
    # `NaN` and `Infinity` are accepted by Python's parser but are not JSON.
    raise ValueError("not JSON")


def construct_webhook_event_v2(
    raw_body: Union[bytes, bytearray, memoryview, str],
    header: Optional[str],
    secret: WebhookSecretsV2,
    *,
    tolerance_seconds: float = WEBHOOK_V2_DEFAULT_TOLERANCE_SECONDS,
    now: Optional[Callable[[], float]] = None,
) -> WebhookEventV2:
    """Verifies the signature (as `verify_webhook_v2`), then parses the body as a
    v2 event. A signed body that is not JSON raises `INVALID_JSON`. The shape is
    not checked further: the body is signed by Waysdrop, and every SDK follows
    the same six steps of `fixtures/webhooks/v2/signature.json`."""
    verify_webhook_v2(raw_body, header, secret, tolerance_seconds=tolerance_seconds, now=now)
    try:
        text = raw_body if isinstance(raw_body, str) else _to_bytes(raw_body).decode("utf-8")
        event: WebhookEventV2 = json.loads(text, parse_constant=_reject_constant)
    except ValueError:  # JSONDecodeError and UnicodeDecodeError are both ValueErrors
        raise WebhookSignatureError("INVALID_JSON") from None
    return event
