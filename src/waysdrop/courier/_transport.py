"""Everything a courier call needs that does not depend on sync or async: the
settings, the request as it is sent, the answer, and when to send it again."""

from __future__ import annotations

import json
import math
import re
import uuid
from dataclasses import dataclass, field, replace
from threading import Event
from typing import Generator, Mapping, Optional, Union, cast
from urllib.parse import urlencode

import httpx

from waysdrop._answer import read_answer
from waysdrop._secret import Secret
from waysdrop.client import _check_idempotency_key
from waysdrop.courier.errors import CourierError, CourierErrorDetails
from waysdrop.courier.files import upload_form
from waysdrop.errors import retry_after_header

DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_RETRIES = 2

_BASE_URL = "https://api.waysdrop.com"
_STAGING_BASE_URL = "https://staging-api.waysdrop.com"
_THIS_COMPUTER = ("localhost", "127.0.0.1", "::1")

# fullmatch each: `$` also matches before a last line break.
_KEY = re.compile(r"wsc_[A-Za-z0-9_]+")
_ID = re.compile(r"[A-Za-z0-9_-]+")
_PRINTABLE = re.compile(r"[\x21-\x7e]+")

# ------------------------------------------------------------------ settings


def check_key(key: object) -> str:
    """The key, or an error that says what is wrong without repeating it."""
    if key is None or key == "":
        missing = (
            "api_key is missing. Make a test key on the courier website, under API, and pass it in: "
            'CourierClient(os.environ.get("WAYSDROP_COURIER_KEY"))'
        )
        raise TypeError(missing) if key is None else ValueError(missing)
    if not isinstance(key, str):
        raise TypeError("api_key must be a string")
    if key.startswith("wsp_"):
        raise ValueError(
            "This is a merchant key (wsp_). The courier API needs a courier key, which starts with wsc_. "
            "Make one on the courier website, under API."
        )
    # Only its shape: Waysdrop says exactly what is wrong with the rest.
    if not _KEY.fullmatch(key):
        raise ValueError(
            "This is not a courier key. It starts with wsc_test_ or wsc_live_ and has no spaces or "
            "line breaks. Copy it again."
        )
    return key


def check_base_url(text: str) -> str:
    """The key goes to this address, so it must be encrypted on the way."""
    wrong = "base_url must be a full address, such as https://api.example.com"
    if not isinstance(text, str) or not _PRINTABLE.fullmatch(text):
        raise ValueError(wrong)
    try:
        # The parser that sends the call also checks it, so they can't disagree.
        url = httpx.URL(text)
    except httpx.InvalidURL:
        raise ValueError(wrong) from None
    if not url.host:
        raise ValueError(wrong)
    if not (url.scheme == "https" or (url.scheme == "http" and url.host in _THIS_COMPUTER)):
        raise ValueError("base_url must start with https://")
    if url.userinfo or "?" in text or "#" in text:
        raise ValueError("base_url must be only an address: no password, ? or #")
    return str(url).rstrip("/")


def _check_timeout(seconds: object) -> float:
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        raise TypeError("timeout must be a number of seconds")
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("timeout must be a number of seconds above 0")
    return float(seconds)


def _check_retries(count: object) -> int:
    if isinstance(count, bool) or not isinstance(count, int):
        raise TypeError("max_retries must be a whole number")
    if not 0 <= count <= 10:
        raise ValueError("max_retries must be a whole number from 0 to 10")
    return count


class KeyAuth(httpx.Auth):
    """Adds the key as the request leaves, so no frame or repr of ours holds it."""

    def __init__(self, key: Secret) -> None:
        self._key = key

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        request.headers["api-key"] = self._key.reveal()
        yield request


# ------------------------------------------------------------------ one call


def route(template: str, *ids: str) -> str:
    """A path with ids in it. An empty id would reach another route (`/jobs/` is
    the list), and `..` would climb out of this one, so both are refused here."""
    for value in ids:
        if not isinstance(value, str) or not _ID.fullmatch(value):
            problem = (
                "The id is missing or is not an id from the courier API. Is it a rider who has not "
                'accepted the invitation yet? Then `rider["id"]` is None.'
            )
            raise TypeError(problem) if not isinstance(value, str) else ValueError(problem)
    return template.format(*ids)


# A call without a body. Not None: a caller who passes None as the body gets an error.
NO_BODY = object()


@dataclass(frozen=True)
class Call:
    """What a method asks for."""

    operation: str
    method: str
    path: str
    query: Optional[Mapping[str, object]] = None
    json: object = NO_BODY
    upload: object = NO_BODY
    keyed: bool = False


@dataclass(frozen=True)
class Options:
    """What the caller chose for one call."""

    timeout: Optional[float] = None
    stop: Optional[Event] = None
    correlation_id: Optional[str] = None
    idempotency_key: Optional[str] = None


@dataclass(frozen=True)
class Prepared:
    """A call as every try sends it. The key is added by `KeyAuth`."""

    operation: str
    method: str
    url: str
    headers: Mapping[str, str]
    content: Optional[bytes] = field(repr=False)
    idempotency_key: Optional[str]
    timeout: float


def with_cursor(call: Call, cursor: Optional[str]) -> Call:
    if cursor is None:
        return call
    return replace(call, query={**(call.query or {}), "cursor": cursor})


class Settings:
    def __init__(self, api_key: object, base_url: Optional[str], timeout: float, max_retries: int) -> None:
        key = check_key(api_key)
        self.key = Secret(key)
        self.mode = "live" if key.startswith("wsc_live_") else "test"
        # Keys of our staging system start with wsc_staging_ and work only there.
        home = _STAGING_BASE_URL if key.startswith("wsc_staging_") else _BASE_URL
        self.base_url = check_base_url(home if base_url is None else base_url)
        self.timeout = _check_timeout(timeout)
        self.max_retries = _check_retries(max_retries)

    def prepare(self, call: Call, options: Options) -> Prepared:
        """Checks the arguments and makes the body, once for all tries."""
        headers = {"Accept": "application/json"}
        if options.correlation_id is not None:
            if not isinstance(options.correlation_id, str) or not _PRINTABLE.fullmatch(options.correlation_id):
                raise ValueError("correlation_id must be plain text without spaces. A UUID is best.")
            headers["X-Correlation-Id"] = options.correlation_id
        key: Optional[str] = None
        if call.keyed:
            given = options.idempotency_key
            key = _check_idempotency_key(str(uuid.uuid4()) if given is None else given)
            headers["Idempotency-Key"] = key
        timeout = self.timeout if options.timeout is None else _check_timeout(options.timeout)

        content: Optional[bytes] = None
        if call.upload is not NO_BODY:
            content, headers["Content-Type"] = upload_form(_check_body(call.upload), call.operation)
        elif call.json is not NO_BODY:
            text = json.dumps(_check_body(call.json), allow_nan=False, separators=(",", ":"), ensure_ascii=False)
            content = text.encode("utf-8")
            headers["Content-Type"] = "application/json"

        query = {name: str(value) for name, value in (call.query or {}).items() if value is not None}
        url = f"{self.base_url}/api/courier{call.path}"
        if query:
            url += "?" + urlencode(query)
        return Prepared(call.operation, call.method, url, headers, content, key, timeout)


def _check_body(body: object) -> Mapping[str, object]:
    if not isinstance(body, Mapping):
        raise TypeError("the body must be a dict")
    return cast("Mapping[str, object]", body)


# --------------------------------------------------------------- the answer

# Codes of the SDK itself: there is no answer of the API to take them from.
_OWN_NEXT_STEPS = {
    "CONNECTION_FAILED": "Check your network, then make the call again.",
    "REQUEST_TIMED_OUT": "Make the call again, or give it a longer `timeout`.",
    "UNEXPECTED_RESPONSE": "Check `base_url` and any proxy in between. If they are right, try again later.",
}


def own_error(
    code: str,
    message: str,
    prepared: Prepared,
    *,
    status_code: Optional[int] = None,
    correlation_id: Optional[str] = None,
    retry_after_seconds: Optional[int] = None,
) -> CourierError:
    next_step = _OWN_NEXT_STEPS[code]
    if prepared.idempotency_key:
        next_step += (
            " The action may have happened: use the same `idempotency_key` (it is on this error) "
            "and nothing happens twice."
        )
    return CourierError(
        message,
        operation=prepared.operation,
        code=code,
        next_step=next_step,
        status_code=status_code,
        correlation_id=correlation_id,
        retry_after_seconds=retry_after_seconds,
        idempotency_key=prepared.idempotency_key,
    )


def _text_or(value: object, other: str) -> str:
    return value if isinstance(value, str) else other


def _seconds(value: object) -> Optional[Union[int, float]]:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value < math.inf:
        return None
    return value


def open_answer(status_code: int, headers: Mapping[str, str], content: bytes, prepared: Prepared) -> object:
    """Gives `data`, or raises the error the answer stands for. Headers are read
    without care for letter case (`httpx.Headers`)."""
    fault, body = read_answer(status_code, content)
    success = 200 <= status_code < 300
    if fault is None and success and isinstance(body, dict) and "data" in body:
        return body["data"]

    header_id = headers.get("X-Correlation-Id")
    wait = retry_after_header(headers.get("Retry-After"))
    error = body if isinstance(body, dict) and not success else {}
    details = error.get("details")
    if not isinstance(details, dict) or not isinstance(details.get("code"), str):
        # Its text is not repeated: we don't know who wrote it.
        message = (
            fault
            if fault and 300 <= status_code < 400
            else (f"The answer (status {status_code}) is not from the courier API.")
        )
        raise own_error(
            "UNEXPECTED_RESPONSE",
            message,
            prepared,
            status_code=status_code,
            correlation_id=header_id,
            retry_after_seconds=wait,
        )
    raise CourierError(
        _text_or(error.get("message"), "This did not work."),
        operation=prepared.operation,
        code=details["code"],
        next_step=_text_or(details.get("nextStep"), "See the error's code in the documentation."),
        status_code=status_code,
        details=cast(CourierErrorDetails, details),
        correlation_id=_text_or(error.get("correlationId"), header_id or "") or None,
        retry_after_seconds=wait if wait is not None else _seconds(details.get("retryAfterSeconds")),
        idempotency_key=prepared.idempotency_key,
    )


# ------------------------------------------------------------------ retries

# The longest we wait between two tries. A longer `Retry-After` is yours to plan.
_MAX_WAIT_SECONDS = 60.0
# The first wait when Waysdrop named none.
_FIRST_WAIT_SECONDS = 0.5

_SENT_AGAIN = frozenset(
    ("CONNECTION_FAILED", "REQUEST_TIMED_OUT", "SERVICE_BUSY", "INTERNAL_ERROR", "IDEMPOTENCY_REQUEST_IN_PROGRESS")
)
# With these and no code of ours, something in front of the API answered.
_GATEWAY_FAILED = (500, 502, 503, 504)


def retry_wait(error: CourierError, retries_done: int, jitter: float) -> Optional[float]:
    """Seconds to wait before the same call is sent again, or None when it must
    not be. Sent again: no answer, no answer in time, 429, a server that failed
    or was busy, and our own first try that is still being handled. The key
    makes that safe. Never by status alone: `CODE_UNAVAILABLE` needs a new code
    from the receiver, and the old one would count as a wrong guess.

    The wait is `Retry-After` (or half a second), doubled for each retry before
    this one, at most 60 s, plus `jitter` (0 to 1 s) so that servers don't come
    back together."""
    again = (
        error.code in _SENT_AGAIN
        or error.status_code == 429
        or (error.code == "UNEXPECTED_RESPONSE" and error.status_code in _GATEWAY_FAILED)
    )
    if not again:
        return None
    first = _FIRST_WAIT_SECONDS if error.retry_after_seconds is None else float(error.retry_after_seconds)
    if first > _MAX_WAIT_SECONDS:
        return None
    return min(first * float(2**retries_done), _MAX_WAIT_SECONDS) + jitter
