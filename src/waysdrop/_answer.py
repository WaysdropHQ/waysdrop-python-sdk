"""Reading what came back, for the Partner, Storefront and OAuth clients."""

from __future__ import annotations

import json
from typing import Optional, Tuple

import httpx


def read_answer(status_code: int, content: bytes) -> Tuple[Optional[str], object]:
    """`(None, the parsed JSON)`, or `(why there is none, None)`.

    A redirect, or text that is not JSON (a proxy's HTML page), is a fault. The
    fault never repeats the text or an address: we don't know who wrote them.
    An empty answer is `{}`."""
    if 300 <= status_code < 400:
        return (
            f"The answer is a redirect (status {status_code}). It is not followed, "
            "because your credentials would go along.",
            None,
        )
    fault = f"The answer (status {status_code}) is not from the Waysdrop API."
    failed = False
    data: object = {}
    try:
        if content:
            data = json.loads(content)
    except (ValueError, RecursionError):
        failed = True
    # An error is always an object; `null` or a plain text is somebody else's.
    if failed or (not 200 <= status_code < 300 and not isinstance(data, dict)):
        return fault, None
    return None, data


def time_limit(client: httpx.Client | httpx.AsyncClient, seconds: float) -> object:
    """The `timeout=` for one request: the HTTP client's own, or `seconds` when
    a client you passed in has no limit on some part (every call needs one)."""
    own = client.timeout
    if None in (own.connect, own.read, own.write, own.pool):
        return seconds
    return httpx.USE_CLIENT_DEFAULT
