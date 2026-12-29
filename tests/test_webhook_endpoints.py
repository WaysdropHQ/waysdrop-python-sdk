"""`client.webhooks`: what each call sends, and what an error says."""

import asyncio
import pickle
from datetime import datetime, timezone
from typing import Any, Callable

import pytest

from courier_stub import Reply, Request, Stub, ok
from waysdrop import (
    WEBHOOK_ERROR_STATUS,
    AsyncWaysdropClient,
    WaysdropClient,
    WaysdropError,
    is_waysdrop_error,
)

KEY = "wsp_staging_" + "a" * 64
ID = "0193b2f4-0000-7000-8000-00000000a001"
E = "/v2/webhooks/endpoints"
D = "/v2/webhooks/deliveries"
BODY = {"url": "https://shop.example/hook", "enabledEvents": ["*"]}
NONE = object()  # the request has no body

# (name, args, kwargs, method, path, body)
CALLS: list[tuple[str, tuple, dict, str, str, Any]] = [
    ("list_event_types", (), {}, "GET", "/v2/webhooks/event-types", NONE),
    ("create_endpoint", (BODY,), {}, "POST", E, BODY),
    ("list_endpoints", (), {}, "GET", E, NONE),
    ("get_endpoint", (ID,), {}, "GET", f"{E}/{ID}", NONE),
    ("update_endpoint", (ID, {"status": "disabled"}), {}, "PATCH", f"{E}/{ID}", {"status": "disabled"}),
    ("delete_endpoint", (ID,), {}, "DELETE", f"{E}/{ID}", NONE),
    ("rotate_secret", (ID,), {}, "POST", f"{E}/{ID}/secret/rotate", {}),
    ("rotate_secret", (ID,), {"expires_in_seconds": 0}, "POST", f"{E}/{ID}/secret/rotate", {"expiresInSeconds": 0}),
    ("ping", (ID,), {}, "POST", f"{E}/{ID}/ping", NONE),
    ("list_deliveries", (ID,), {}, "GET", f"{E}/{ID}/deliveries", NONE),
    ("replay", (ID, {"from": "a", "to": "b"}), {}, "POST", f"{E}/{ID}/replay", {"from": "a", "to": "b"}),
    ("get_delivery", (ID,), {}, "GET", f"{D}/{ID}", NONE),
    ("resend_delivery", (ID,), {}, "POST", f"{D}/{ID}/resend", NONE),
]


def run(answer: Callable[[Request, int], Any], use: Callable[[Any], Any], asynchronous: bool) -> list[Request]:
    """Calls `use(client.webhooks)` against a stub server; `use` returns a coroutine when async."""
    with Stub(answer) as stub:
        # The display currency belongs to other calls: it must not show up here.
        options: dict[str, Any] = {"base_url": stub.base_url, "display_currency": "NGN"}
        if asynchronous:

            async def main() -> None:
                async with AsyncWaysdropClient(KEY, **options) as client:
                    await use(client.webhooks)

            asyncio.run(main())
        else:
            with WaysdropClient(KEY, **options) as client:
                use(client.webhooks)
        return stub.requests


both = pytest.mark.parametrize("asynchronous", [False, True], ids=["sync", "async"])


def drive(
    answer: Callable[[Request, int], Any], steps: list[tuple], asynchronous: bool
) -> tuple[list[Any], list[Request]]:
    """Makes each `(name, args, kwargs)` call in turn. Gives the answers (or the errors) and the requests."""
    results: list[Any] = []

    def sync(webhooks: Any) -> None:
        for name, args, kwargs in steps:
            try:
                results.append(getattr(webhooks, name)(*args, **kwargs))
            except (WaysdropError, ValueError) as err:
                results.append(err)

    async def awaited(webhooks: Any) -> None:
        for name, args, kwargs in steps:
            try:
                results.append(await getattr(webhooks, name)(*args, **kwargs))
            except (WaysdropError, ValueError) as err:
                results.append(err)

    requests = run(answer, awaited if asynchronous else sync, asynchronous)
    return results, requests


def answers(data: Any = None) -> Callable[[Request, int], Reply]:
    return lambda _request, _index: ok({"any": "answer"} if data is None else data)


def problem(status: int, code: str, details: Any = None, **extra: Any) -> Reply:
    """An error body as `/v2/*` sends it: the wrong fields are beside `details`."""
    return Reply(
        status,
        {
            "type": "about:blank",
            "title": "Title",
            "status": status,
            "detail": f"Words about {code}.",
            "code": code,
            "statusCode": status,
            "message": f"Words about {code}.",
            "correlationId": "call-1",
            "details": {"code": code, **(details or {})},
            **extra,
        },
    )


@both
def test_each_call_sends_its_method_path_and_body_and_gives_back_data(asynchronous: bool) -> None:
    results, requests = drive(answers(), [(c[0], c[1], c[2]) for c in CALLS], asynchronous)
    assert len(requests) == len(CALLS)
    for (name, _, _, method, path, body), result, sent in zip(CALLS, results, requests):
        assert result == {"any": "answer"}, name
        assert (sent.method, sent.path, sent.query) == (method, path, []), name
        if body is NONE:
            assert sent.raw == b"", name
        else:
            assert sent.json == body, name
        assert sent.headers["api-key"] == KEY, name
        assert "idempotency-key" not in sent.headers, name


@both
def test_a_removed_description_is_sent_as_null_and_a_left_out_one_is_not(asynchronous: bool) -> None:
    steps = [("update_endpoint", (ID, {"description": None}), {}), ("update_endpoint", (ID, {}), {})]
    _, requests = drive(answers(), steps, asynchronous)
    assert [r.json for r in requests] == [{"description": None}, {}]


@both
def test_list_deliveries_sends_only_the_filters_it_was_given(asynchronous: bool) -> None:
    every = {"limit": 50, "cursor": "a+/=", "status": "failed", "event_type": "delivery.collected"}
    steps = [("list_deliveries", (ID,), every), ("list_deliveries", (ID,), {"status": "failed"})]
    _, requests = drive(answers(), steps, asynchronous)
    assert [r.query for r in requests] == [
        [("limit", "50"), ("cursor", "a+/="), ("status", "failed"), ("eventType", "delivery.collected")],
        [("status", "failed")],
    ]


@both
def test_replay_takes_dates_and_texts_and_next_from_goes_back_as_it_came(asynchronous: bool) -> None:
    next_from = "2026-12-20T10:00:00.123Z"
    since = datetime(2026, 12, 20, tzinfo=timezone.utc)
    body = {"from": since, "to": datetime(2026, 12, 21), "types": ["order.created"], "scope": "undelivered"}
    original = dict(body)
    steps = [("replay", (ID, body), {}), ("replay", (ID, {**body, "from": next_from}), {})]
    _, requests = drive(answers({"queued": 500, "nextFrom": next_from}), steps, asynchronous)
    rest = {"to": "2026-12-21T00:00:00.000Z", "types": ["order.created"], "scope": "undelivered"}
    assert [(r.path, r.json) for r in requests] == [
        (f"{E}/{ID}/replay", {"from": "2026-12-20T00:00:00.000Z", **rest}),
        (f"{E}/{ID}/replay", {"from": next_from, **rest}),
    ]
    assert body == original  # the caller's dict keeps its datetimes


def test_every_documented_code_is_listed_with_its_status() -> None:
    assert WEBHOOK_ERROR_STATUS == {
        "BAD_REQUEST": 400,
        "INVALID_CURSOR": 400,
        "VALIDATION_FAILED": 400,
        "UNAUTHENTICATED": 401,
        "HTTP_402": 402,
        "FORBIDDEN": 403,
        "RATE_LIMITED": 429,
        "INTERNAL_ERROR": 500,
        "SERVICE_UNAVAILABLE": 503,
        "WEBHOOK_DELIVERY_NOT_FOUND": 404,
        "WEBHOOK_ENDPOINT_NOT_FOUND": 404,
        "WEBHOOK_DELIVERY_IN_FLIGHT": 409,
        "WEBHOOK_ENDPOINT_DISABLED": 409,
        "WEBHOOK_ENDPOINT_LIMIT": 409,
        "WEBHOOK_FORMAT_LEGACY_ONLY": 409,
        "WEBHOOK_LEGACY_EVENTS_FIXED": 409,
        "WEBHOOK_EVENT_TYPE_UNKNOWN": 422,
        "WEBHOOK_REPLAY_RANGE_INVALID": 422,
        "WEBHOOK_URL_INVALID": 422,
        "WEBHOOK_PING_RATE_LIMITED": 429,
    }


@both
def test_every_documented_code_comes_through_with_its_status(asynchronous: bool) -> None:
    entries = list(WEBHOOK_ERROR_STATUS.items())
    results, _ = drive(
        lambda _r, i: problem(entries[i][1], entries[i][0]),
        [("get_endpoint", (ID,), {})] * len(entries),
        asynchronous,
    )
    for (code, status), err in zip(entries, results):
        assert is_waysdrop_error(err, code), code
        assert (err.status_code, str(err), err.correlation_id) == (status, f"Words about {code}.", "call-1")


@both
def test_a_wrong_field_a_refused_key_and_a_used_up_quota_are_all_readable(asynchronous: bool) -> None:
    errors = [{"field": "url", "message": "url should not be empty"}]
    quota = {"limit": 100, "remaining": 0, "resetAt": "2026-12-30T00:00:00.000Z", "resetIn": 60}
    replies = [
        problem(400, "VALIDATION_FAILED", errors=errors),
        problem(403, "FORBIDDEN", {"reason": "API_KEY_STORE_SUSPENDED", "nextStep": "Contact support."}),
        problem(429, "RATE_LIMITED", {"reason": "QUOTA_EXCEEDED", "quota": quota}),
    ]
    results, _ = drive(lambda _r, i: replies[i], [("create_endpoint", (BODY,), {})] * 3, asynchronous)
    invalid, refused, limited = results

    assert invalid.errors == errors
    assert invalid.details == {"code": "VALIDATION_FAILED", "errors": errors}
    assert (refused.reason, refused.next_step, refused.errors) == ("API_KEY_STORE_SUSPENDED", "Contact support.", [])
    assert limited.quota == quota
    # It survives a queue or another process.
    revived = pickle.loads(pickle.dumps(invalid))
    assert (revived.errors, revived.details, revived.status_code) == (errors, invalid.details, 400)


@both
def test_unknown_values_in_an_answer_do_not_fail(asynchronous: bool) -> None:
    delivery = {"status": "teleported", "errorCode": "SOMETHING_NEW"}
    for name, data in (("get_endpoint", {"format": "v9", "status": "paused"}), ("get_delivery", delivery)):
        results, _ = drive(answers(data), [(name, (ID,), {})], asynchronous)
        assert results == [data]


ID_CALLS = [
    ("get_endpoint", ()),
    ("update_endpoint", ({},)),
    ("delete_endpoint", ()),
    ("rotate_secret", ()),
    ("ping", ()),
    ("list_deliveries", ()),
    ("replay", ({"from": "a", "to": "b"},)),
    ("get_delivery", ()),
    ("resend_delivery", ()),
]


@both
def test_an_empty_or_climbing_id_sends_nothing(asynchronous: bool) -> None:
    steps = [(name, (bad, *rest), {}) for name, rest in ID_CALLS for bad in ("", ".", "..")]
    results, requests = drive(answers(), steps, asynchronous)
    assert all(isinstance(err, ValueError) for err in results) and len(results) == len(steps)
    assert requests == []
