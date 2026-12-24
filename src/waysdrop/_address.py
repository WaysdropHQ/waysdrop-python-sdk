"""What goes into an address, checked before anything is sent: a client's base address, and ids."""

from __future__ import annotations

import re
from typing import Optional
from urllib.parse import quote, urlsplit

import httpx

_NO_BLANKS = re.compile(r"[^\s\x00-\x1f\x7f]+")


def parse_address(value: object) -> Optional[httpx.URL]:
    """`value` as an http or https address with a host, or None."""
    if not isinstance(value, str) or not _NO_BLANKS.fullmatch(value):
        return None
    try:
        urlsplit(value).port  # raises on a port out of range, and on a lone [ or ]
        url = httpx.URL(value)  # the parser that sends the calls
    except (ValueError, httpx.InvalidURL):
        return None
    return url if url.scheme in ("http", "https") and url.host else None


def check_address(value: str, name: str) -> str:
    """A client's base address without its last `/`. A bad one fails here, not on the first call."""
    # A `?` or `#` would swallow the path added after it. The message does not repeat the value.
    if parse_address(value) is None or "?" in value or "#" in value:
        raise ValueError(f"{name} must be a full address with no ? or #, such as https://api.waysdrop.com")
    return value.rstrip("/")


def path_id(value: object, name: str) -> str:
    """`value` as one segment of a path, so that it can't reach another route with the key."""
    text = "" if value is None else str(value)
    # Encoding takes care of `/`, but leaves these: an empty one is the list, `..` climbs out.
    if text in ("", ".", ".."):
        raise ValueError(f"{name} can't be empty, '.' or '..': pass the value itself")
    return quote(text, safe="")
