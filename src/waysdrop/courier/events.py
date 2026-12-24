"""Webhooks to a courier company. Needs no client and no API key."""

from __future__ import annotations

from typing import Callable, Optional, Union, cast

from waysdrop.courier.contract import CourierEvent
from waysdrop.webhooks import WEBHOOK_V2_DEFAULT_TOLERANCE_SECONDS, WebhookSecretsV2, construct_webhook_event_v2


def construct_courier_event(
    raw_body: Union[bytes, bytearray, memoryview, str],
    signature_header: Optional[str],
    secret: WebhookSecretsV2,
    *,
    tolerance_seconds: float = WEBHOOK_V2_DEFAULT_TOLERANCE_SECONDS,
    now: Optional[Callable[[], float]] = None,
) -> CourierEvent:
    """Checks that a webhook came from Waysdrop, and gives you the event.

    Args:
        raw_body: The bytes exactly as they arrived, not the parsed JSON.
        signature_header: The `Waysdrop-Signature` header.
        secret: The secret of this webhook address (`whsec_...`). While you
            replace it, pass a list with the new one and the old one; unset ones
            are skipped.
        tolerance_seconds: How old or early the message may be.
        now: Gives the time in unix seconds, for your tests.

    `COURIER_EVENT_TYPES` has ten types, `ping` included: what the test button on
    the courier website sends. A `ping` is not about a job: do nothing with it and
    answer 2xx. Its `livemode` follows the address, so one sent to a live address
    says True. A type this version does not know still comes through.

    Raises:
        WebhookSignatureError: It did not come from Waysdrop, or is more than 5
            minutes old (`.reason` says which): answer with status 400 and do
            nothing with it.
        TypeError: `raw_body` is parsed JSON, not the bytes.
    """
    if not isinstance(raw_body, (bytes, bytearray, memoryview, str)):
        raise TypeError(
            "raw_body must be the raw bytes of the request, not parsed JSON. Use request.get_data() in "
            "Flask, request.body in Django, or await request.body() in FastAPI."
        )
    event = construct_webhook_event_v2(raw_body, signature_header, secret, tolerance_seconds=tolerance_seconds, now=now)
    return cast("CourierEvent", event)
