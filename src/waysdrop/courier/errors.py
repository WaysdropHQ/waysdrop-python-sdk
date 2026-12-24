"""What goes wrong in a courier call."""

from __future__ import annotations

import sys
from functools import partial
from typing import Any, Dict, List, Optional, Union

if sys.version_info >= (3, 11):
    from typing import TypedDict
else:
    from typing_extensions import TypedDict

if sys.version_info >= (3, 10):
    from typing import TypeGuard
else:
    from typing_extensions import TypeGuard


class CourierErrorDetails(TypedDict, total=False):
    """`CourierError.details`. Which keys are there depends on `code`; a newer
    API can add more."""

    errors: List[Dict[str, str]]
    """`VALIDATION_FAILED`: one `{"field", "message"}` for each bad field."""
    field: str
    """`STOPS_INVALID_INPUT`: the bad field."""
    reason: Optional[str]
    """A finer reason, for example a `RiderIneligibleReason` with `RIDER_NOT_ELIGIBLE`."""
    refusal: str
    """`STOP_TRANSITION_CONFLICT`: why a drop-off can't be failed yet."""
    canFailAt: Optional[str]
    """`STOP_TRANSITION_CONFLICT`: when the stop can be failed."""
    graceEndsAt: Optional[str]
    """`STOP_TRANSITION_CONFLICT`: when the last wait ends."""
    attemptsLeft: Optional[int]
    """`CODE_INVALID`: tries left. None when no code was sent."""
    retryAfterSeconds: int
    """`CODE_LOCKED`, `RATE_LIMITED` and `SERVICE_BUSY`: how long to wait."""
    distanceM: Optional[float]
    """`TOO_FAR_FROM_STOP`: how far the rider is, in metres."""
    riderId: Optional[str]
    """`JOB_RIDER_CHANGED`: who has the job now. It can be missing: read the job."""
    scope: str
    """`API_KEY_SCOPE_REQUIRED`: the permission the key lacks."""
    keyScopes: List[str]
    """`API_KEY_SCOPE_REQUIRED`: the permissions the key has."""
    limit: str
    """`RATE_LIMITED`: which limit."""
    max: int
    """`RATE_LIMITED`: the most it allows."""


class CourierError(Exception):
    """A call that did not work. Branch on `code`, never on `message`; for a code
    you don't know, go by `status_code`.

    It never contains your API key. A mistake in the call itself, such as an
    empty id, is a `ValueError` or `TypeError` instead, before anything is sent.
    """

    def __init__(
        self,
        message: str,
        *,
        operation: str,
        code: str,
        next_step: str,
        status_code: Optional[int] = None,
        details: Optional[CourierErrorDetails] = None,
        correlation_id: Optional[str] = None,
        retry_after_seconds: Optional[Union[int, float]] = None,
        idempotency_key: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        """What went wrong, for people."""
        self.operation = operation
        """The method you called, by the API's name for it, such as `acceptJob`."""
        self.code = code
        """The stable name of the problem (`COURIER_ERRORS` lists them). New ones can appear."""
        self.next_step = next_step
        """What to do now, in a sentence for you and your team."""
        self.status_code = status_code
        """The HTTP status. None when there was no answer."""
        self.details: CourierErrorDetails = details if details is not None else {}
        """More about it, for your code."""
        self.correlation_id = correlation_id
        """The id of this call. Log it, and send it to Waysdrop support. None when there was no answer."""
        self.retry_after_seconds = retry_after_seconds
        """Wait this long before you try again. None when Waysdrop didn't say."""
        self.idempotency_key = idempotency_key
        """The key this write was sent with, also when the client made it. Send it
        again to repeat the same action safely. None for a call that has none."""

    def __str__(self) -> str:
        return f"{self.message} ({self.code})"

    def __reduce__(self) -> Any:
        # So it survives a queue or another process, as Celery and multiprocessing need.
        fields = {name: value for name, value in vars(self).items() if name != "message"}
        return partial(type(self), **fields), (self.message,)


class CourierCallStopped(Exception):
    """You set the `stop` event of a call. If it was already on its way, it may
    still have happened: repeat it with `idempotency_key` to be sure."""

    def __init__(self, operation: str, idempotency_key: Optional[str]) -> None:
        super().__init__(f"{operation} was stopped")
        self.operation = operation
        self.idempotency_key = idempotency_key

    def __reduce__(self) -> Any:
        return type(self), (self.operation, self.idempotency_key)


def is_courier_error(err: object, code: Optional[str] = None) -> TypeGuard[CourierError]:
    """True when `err` is a `CourierError`, and with `code` only for that one."""
    return isinstance(err, CourierError) and (code is None or err.code == code)
