"""The courier client: key, address, errors, retries, lists and files."""

from __future__ import annotations

import asyncio
import io
import pickle
import random
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable, Optional
from uuid import UUID

import httpx
import pytest
from courier_stub import CORRELATION_ID, TEST_KEY, Reply, Stub, api_error, in_turn, ok

from waysdrop.courier import (
    AsyncCourierClient,
    CourierCallStopped,
    CourierClient,
    CourierError,
    is_courier_error,
)
from waysdrop.courier._transport import retry_wait

JOB = "0193b2f4-0000-7000-8000-00000000d001"
STOP = "0193b2f4-0000-7000-8000-00000000c001"
RIDER = "0193b2f4-0000-7000-8000-00000000a101"
NOW = {"Retry-After": "0"}
PAGE = "<html>SECRET PAGE</html>"


@pytest.fixture(autouse=True)
def no_jitter(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(random, "random", lambda: 0.0)


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    """The first wait is half a second: not for tests."""
    monkeypatch.setattr("waysdrop.courier._transport._FIRST_WAIT_SECONDS", 0.001)


def accept(client: CourierClient, **options: Any) -> Any:
    return client.accept_job(JOB, {"riderId": RIDER}, **options)


def failure(call: Callable[[], object]) -> Any:
    with pytest.raises(Exception) as caught:
        call()
    return caught.value


def everything_about(error: BaseException) -> str:
    """All a log or an error tracker could take from it."""
    text = "".join(traceback.format_exception(type(error), error, error.__traceback__))
    seen: Optional[BaseException] = error
    while seen is not None:
        text += repr(seen) + str(seen) + repr(vars(seen))
        seen = seen.__cause__ or seen.__context__
    return text


# ----------------------------------------------------------------- the client


def test_the_key_chooses_the_address_and_base_url_can_replace_it() -> None:
    hosts = []

    def handler(request: httpx.Request) -> httpx.Response:
        hosts.append(f"{request.url.scheme}://{request.url.host}")
        return httpx.Response(200, json={"success": True, "data": {}})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    for kind, base_url in (("test", None), ("live", None), ("staging", None), ("test", "https://other.example.com/")):
        CourierClient(f"wsc_{kind}_" + "0" * 64, base_url=base_url, client=http).get_courier_account()
    assert hosts == [
        "https://api.waysdrop.com",
        "https://api.waysdrop.com",
        "https://staging-api.waysdrop.com",
        "https://other.example.com",
    ]


def test_a_wrong_key_is_refused_at_once_and_never_repeated() -> None:
    wrong: list[tuple[Any, type[Exception], str]] = [
        (None, TypeError, "missing"),
        ("", ValueError, "missing"),
        (b"wsc_test_secretsecret", TypeError, "string"),
        ("wsp_live_secretsecret", ValueError, "merchant key"),
        ("wsc_test_secretsecret\n", ValueError, "not a courier key"),
        ("wsc_test_secret secret", ValueError, "not a courier key"),
        ("Bearer wsc_test_secretsecret", ValueError, "not a courier key"),
    ]
    for client in (CourierClient, AsyncCourierClient):
        for key, kind, words in wrong:
            error = failure(lambda: client(key))
            assert type(error) is kind and words in str(error), str(error)
            assert "secretsecret" not in str(error)


def test_the_key_is_only_sent_over_https_or_to_this_computer() -> None:
    for base_url in (
        "http://api.example.com",
        "ftp://x.example.com",
        "api.example.com",
        "https://a:b@x.example.com",
        "http://localhost@evil.example.com",
        "https://x.example.com/?a=1",
        "https://x.example.com/#a",
        "https://x.example.com\n",
    ):
        assert isinstance(failure(lambda: CourierClient(TEST_KEY, base_url=base_url)), ValueError), base_url
    for base_url in ("http://localhost:3000", "http://127.0.0.1:1", "http://[::1]:1"):
        CourierClient(TEST_KEY, base_url=base_url)


def test_wrong_settings_are_refused() -> None:
    bad: list[dict[str, Any]] = [
        {"timeout": 0},
        {"timeout": float("nan")},
        {"timeout": float("inf")},
        {"timeout": None},
        {"max_retries": -1},
        {"max_retries": 1.5},
        {"max_retries": 11},
    ]
    for settings in bad:
        assert isinstance(failure(lambda: CourierClient(TEST_KEY, **settings)), (TypeError, ValueError))


def test_the_key_is_not_in_the_client_or_in_any_error() -> None:
    def leaky(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"failed: {dict(request.headers)}", request=request)

    with Stub(lambda _r, _i: "drop") as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url, max_retries=0)
        lost = failure(client.get_courier_account)
    other = CourierClient(TEST_KEY, max_retries=0, client=httpx.Client(transport=httpx.MockTransport(leaky)))
    refused = failure(other.get_courier_account)
    for error in (lost, refused):
        assert error.code == "CONNECTION_FAILED"
        assert TEST_KEY not in everything_about(error)
    # What an error tracker sees of our own frames.
    frames = traceback.TracebackException.from_exception(refused, capture_locals=True)
    ours = [str(f.locals) for f in frames.stack if "waysdrop" in f.filename and "tests" not in f.filename]
    assert ours and TEST_KEY not in "".join(ours)
    for thing in (client, AsyncCourierClient(TEST_KEY)):
        assert TEST_KEY not in repr(thing) + str(vars(thing)) + str(vars(thing._settings))
        assert isinstance(failure(lambda: pickle.dumps(thing)), TypeError)
    assert repr(client).startswith("CourierClient(mode='test', base_url='http://127.0.0.1:")


def test_an_id_that_would_reach_another_address_is_refused_before_anything_is_sent() -> None:
    with Stub(lambda _r, _i: ok({})) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        for bad in ("", "..", "a/b", "a?b", f"{JOB}\n", None, 1):
            error = failure(lambda: client.get_job(bad))  # type: ignore[arg-type]
            assert isinstance(error, (TypeError, ValueError)), bad
        assert stub.requests == []


def test_a_redirect_is_not_followed_it_would_carry_the_key_along() -> None:
    with Stub(lambda _r, _i: ok({})) as other:
        moved = Reply(307, "", {"Location": f"{other.base_url}/api/courier/me?token=PRIVATE"})
        with Stub(lambda _r, _i: moved) as stub:
            # Even with an HTTP client that follows redirects.
            following = httpx.Client(follow_redirects=True)
            client = CourierClient(TEST_KEY, base_url=stub.base_url, client=following)
            error = failure(client.get_courier_account)
        assert (error.code, error.status_code) == ("UNEXPECTED_RESPONSE", 307)
        assert "PRIVATE" not in everything_about(error)
        assert other.requests == []


# --------------------------------------------------------------------- errors


def test_an_error_of_the_api_has_all_its_parts() -> None:
    with Stub(lambda _r, _i: api_error(422, "CODE_INVALID", {"attemptsLeft": 3})) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        error = failure(
            lambda: client.complete_stop(
                STOP, {"riderId": RIDER, "location": {"lat": 1, "lon": 2}, "code": "0000"}, idempotency_key="k-1"
            )
        )
        assert len(stub.requests) == 1
    assert isinstance(error, CourierError)
    assert error.operation == "completeStop"
    assert error.code == "CODE_INVALID"
    assert error.status_code == 422
    assert error.message == "Words about CODE_INVALID."
    assert str(error) == "Words about CODE_INVALID. (CODE_INVALID)"
    assert error.next_step == "What to do about CODE_INVALID."
    assert error.details["attemptsLeft"] == 3
    assert error.correlation_id == CORRELATION_ID
    assert error.retry_after_seconds is None
    assert error.idempotency_key == "k-1"
    assert is_courier_error(error) and is_courier_error(error, "CODE_INVALID")
    assert not is_courier_error(error, "CODE_LOCKED") and not is_courier_error(ValueError("x"))
    copy = pickle.loads(pickle.dumps(error))
    assert vars(copy) == vars(error) and str(copy) == str(error)


def test_a_newer_code_is_passed_on_and_the_wait_can_come_from_the_details() -> None:
    answers = in_turn(api_error(418, "SOMETHING_NEW"), api_error(423, "CODE_LOCKED", {"retryAfterSeconds": 600}))
    with Stub(answers) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        first = failure(client.get_courier_account)
        assert (first.code, first.status_code, first.idempotency_key) == ("SOMETHING_NEW", 418, None)
        assert failure(client.get_courier_account).retry_after_seconds == 600


def test_an_answer_that_is_not_from_the_api_is_one_clear_error_without_its_text() -> None:
    replies = [
        Reply(502, PAGE, {"X-Correlation-Id": "abc-12345"}),
        Reply(200, PAGE),
        Reply(200, "null"),
        Reply(200, ""),
        Reply(404, {"message": "SECRET PAGE"}),
        Reply(502, "[" * 100_000),
    ]
    with Stub(in_turn(*replies)) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url, max_retries=0)
        for index, reply in enumerate(replies):
            error = failure(client.get_courier_account)
            assert (error.code, error.status_code) == ("UNEXPECTED_RESPONSE", reply.status)
            assert "SECRET PAGE" not in everything_about(error)
            if index == 0:
                assert error.correlation_id == "abc-12345"


def test_values_a_newer_api_sends_are_given_as_they_are() -> None:
    job = {"object": "job", "id": JOB, "status": "TELEPORTED", "actions": ["BEAM_UP"], "extra": {"new": True}}
    with Stub(lambda _r, _i: ok(job)) as stub:
        assert CourierClient(TEST_KEY, base_url=stub.base_url).get_job(JOB) == job


# ----------------------------------------------------- retries, idempotency


def test_a_write_is_sent_again_with_the_same_key_and_body() -> None:
    again = [
        "drop",
        api_error(429, "RATE_LIMITED", headers=NOW),
        api_error(503, "SERVICE_BUSY", headers=NOW),
        api_error(500, "INTERNAL_ERROR", headers=NOW),
        api_error(409, "IDEMPOTENCY_REQUEST_IN_PROGRESS", headers=NOW),
        *(Reply(status, PAGE, NOW) for status in (500, 502, 503, 504)),
    ]
    replies = [reply for first in again for reply in (first, ok({"status": "ASSIGNED"}))]
    with Stub(in_turn(*replies)) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        for index in range(len(again)):
            assert accept(client) == {"status": "ASSIGNED"}
            first, second = stub.requests[index * 2 : index * 2 + 2]
            UUID(first.headers["idempotency-key"])
            assert second.headers["idempotency-key"] == first.headers["idempotency-key"]
            assert second.raw == first.raw
        assert len(stub.requests) == len(replies)


def test_each_action_gets_its_own_key_and_the_given_key_is_used() -> None:
    with Stub(lambda _r, _i: ok({})) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        accept(client)
        accept(client)
        accept(client, idempotency_key="accept:42")
        first, second, third = (r.headers["idempotency-key"] for r in stub.requests)
        assert first != second and third == "accept:42"
        for bad in ("", "has space", "x" * 256, "line\n", 5):
            assert isinstance(failure(lambda: accept(client, idempotency_key=bad)), (TypeError, ValueError))
        for body in (None, [], {"riderId": float("nan")}):
            assert isinstance(failure(lambda: client.accept_job(JOB, body)), (TypeError, ValueError))  # type: ignore[arg-type]
        assert len(stub.requests) == 3


def test_no_other_error_is_sent_again() -> None:
    never = [
        (400, "VALIDATION_FAILED"),
        (401, "API_KEY_INVALID"),
        (403, "API_KEY_SCOPE_REQUIRED"),
        (404, "OFFER_NOT_FOUND"),
        (409, "ALREADY_ASSIGNED"),
        (409, "CODE_UNAVAILABLE"),
        (422, "TOO_FAR_FROM_STOP"),
        (423, "CODE_LOCKED"),
        (500, "SOMETHING_NEW"),
        (503, "CODE_UNAVAILABLE"),
    ]
    with Stub(lambda _r, i: api_error(*never[i], headers=NOW)) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        for _, code in never:
            assert failure(lambda: accept(client)).code == code
        assert len(stub.requests) == len(never)


def test_it_stops_after_max_retries_and_the_error_has_the_key() -> None:
    with Stub(lambda _r, _i: api_error(429, "RATE_LIMITED", {"limit": "calls"}, NOW)) as stub:
        error = failure(lambda: accept(CourierClient(TEST_KEY, base_url=stub.base_url)))
        assert (error.code, error.details["limit"], len(stub.requests)) == ("RATE_LIMITED", "calls", 3)
        assert error.idempotency_key == stub.requests[0].headers["idempotency-key"]
        failure(lambda: accept(CourierClient(TEST_KEY, base_url=stub.base_url, max_retries=0)))
        assert len(stub.requests) == 4


def test_the_wait_is_retry_after_doubled_plus_jitter_at_most_a_minute(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("waysdrop.courier._transport._FIRST_WAIT_SECONDS", 0.5)

    def wait(
        code: str = "RATE_LIMITED",
        status: Optional[int] = 429,
        after: Optional[int] = None,
        done: int = 0,
        jitter: float = 0.0,
    ) -> Optional[float]:
        error = CourierError(
            "x", operation="o", code=code, next_step="n", status_code=status, retry_after_seconds=after
        )
        return retry_wait(error, done, jitter)

    assert wait() == 0.5
    assert wait(done=1) == 1
    assert wait(after=10, jitter=0.25) == 10.25
    assert wait(after=10, done=1) == 20
    assert wait(after=40, done=1) == 60
    assert wait(after=60) == 60
    assert wait(after=61) is None
    assert wait(after=0) == 0
    for status in (500, 502, 503, 504):
        assert wait("UNEXPECTED_RESPONSE", status) == 0.5
    for status in (200, 307, 404):
        assert wait("UNEXPECTED_RESPONSE", status) is None
    assert wait("INTERNAL_ERROR", 500, done=1) == 1
    assert wait("IDEMPOTENCY_REQUEST_IN_PROGRESS", 409, after=2) == 2
    assert wait("CONNECTION_FAILED", None) == 0.5
    assert wait("REQUEST_TIMED_OUT", None) == 0.5
    assert wait("CODE_UNAVAILABLE", 503) is None


def test_retry_after_is_waited_out() -> None:
    with Stub(in_turn(api_error(429, "RATE_LIMITED", headers={"Retry-After": "1"}), ok({}))) as stub:
        start = time.monotonic()
        CourierClient(TEST_KEY, base_url=stub.base_url).get_courier_account()
        assert time.monotonic() - start >= 0.99


def test_no_answer_in_time_and_no_connection_have_a_next_step() -> None:
    with Stub(in_turn("hang", "drop")) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url, max_retries=0)
        late = failure(lambda: accept(client, timeout=0.1))
        assert (late.code, late.status_code) == ("REQUEST_TIMED_OUT", None)
        assert "same `idempotency_key`" in late.next_step
        assert late.idempotency_key == stub.requests[0].headers["idempotency-key"]
        lost = failure(client.get_courier_account)
        assert lost.code == "CONNECTION_FAILED" and "idempotency_key" not in lost.next_step


def test_stop_ends_a_call_and_the_wait_between_tries() -> None:
    with Stub(in_turn("hang", api_error(429, "RATE_LIMITED", headers={"Retry-After": "30"}))) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        for tries in (1, 2):
            stop = threading.Event()
            threading.Timer(0.15, stop.set).start()
            start = time.monotonic()
            error = failure(lambda: accept(client, stop=stop))
            assert isinstance(error, CourierCallStopped) and time.monotonic() - start < 5
            assert error.idempotency_key == stub.requests[-1].headers["idempotency-key"]
            assert len(stub.requests) == tries
        set_already = threading.Event()
        set_already.set()
        assert isinstance(failure(lambda: client.get_job(JOB, stop=set_already)), CourierCallStopped)
        assert len(stub.requests) == 2
    # A call that is not stopped answers, and fails, as it does without `stop`.
    with Stub(in_turn(ok({"id": JOB}), api_error(404, "JOB_NOT_FOUND"))) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        assert client.get_job(JOB, stop=threading.Event()) == {"id": JOB}
        assert failure(lambda: client.get_job(JOB, stop=threading.Event())).code == "JOB_NOT_FOUND"


def test_the_async_client_retries_times_out_and_can_be_cancelled() -> None:
    answers = in_turn(
        api_error(503, "SERVICE_BUSY", headers=NOW),
        ok({"status": "ASSIGNED"}),
        "hang",
        api_error(429, "RATE_LIMITED", headers={"Retry-After": "30"}),
        "drop",
    )

    async def run(base_url: str) -> None:
        async with AsyncCourierClient(TEST_KEY, base_url=base_url) as client:
            assert await client.accept_job(JOB, {"riderId": RIDER}) == {"status": "ASSIGNED"}
            for tries in (3, 4):  # during a call, then during a wait
                task = asyncio.ensure_future(client.get_job(JOB))
                await asyncio.sleep(0.15)
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
                assert len(stub.requests) == tries
        async with AsyncCourierClient(TEST_KEY, base_url=base_url, max_retries=0) as client:
            with pytest.raises(CourierError) as lost:
                await client.get_job(JOB)
            assert lost.value.code == "CONNECTION_FAILED"
            assert TEST_KEY not in everything_about(lost.value)

    with Stub(answers) as stub:
        asyncio.run(run(stub.base_url))
        first, second = stub.requests[:2]
        assert first.headers["idempotency-key"] == second.headers["idempotency-key"] and first.raw == second.raw

    async def hang(base_url: str) -> str:
        async with AsyncCourierClient(TEST_KEY, base_url=base_url, max_retries=0) as client:
            with pytest.raises(CourierError) as late:
                await client.get_job(JOB, timeout=0.1)
            return late.value.code

    with Stub(lambda _r, _i: "hang") as stub:
        assert asyncio.run(hang(stub.base_url)) == "REQUEST_TIMED_OUT"


def test_correlation_id_goes_along() -> None:
    with Stub(lambda _r, _i: ok({})) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        client.get_courier_account(correlation_id="my-call-0001")
        assert stub.requests[0].headers["x-correlation-id"] == "my-call-0001"
        assert isinstance(failure(lambda: client.get_courier_account(correlation_id="a\n")), ValueError)


# ---------------------------------------------------------------------- lists

PAGES = {
    "": {"items": [1, 2], "page": {"limit": 2, "nextCursor": "c2"}},
    "c2": {"items": [], "page": {"limit": 2, "nextCursor": "c3"}},
    "c3": {"items": [3], "page": {"limit": 2, "nextCursor": None}},
}


def by_cursor(request: Any, _index: int = 0) -> Reply:
    return ok(PAGES[dict(request.query).get("cursor", "")])


def test_a_list_gives_every_item_page_after_page_with_the_same_filters() -> None:
    wanted = [
        [("state", "PAST"), ("limit", "2")],
        [("state", "PAST"), ("limit", "2"), ("cursor", "c2")],
        [("state", "PAST"), ("limit", "2"), ("cursor", "c3")],
    ]
    with Stub(by_cursor) as stub:
        assert list(CourierClient(TEST_KEY, base_url=stub.base_url).list_jobs(state="PAST", limit=2)) == [1, 2, 3]
        assert [r.query for r in stub.requests] == wanted

    async def run(base_url: str) -> list[Any]:
        async with AsyncCourierClient(TEST_KEY, base_url=base_url) as client:
            return [job async for job in client.list_jobs(state="PAST", limit=2)]

    with Stub(by_cursor) as stub:
        assert asyncio.run(run(stub.base_url)) == [1, 2, 3]
        assert [r.query for r in stub.requests] == wanted


def test_a_list_gives_one_page_asks_only_when_used_and_stops_early() -> None:
    with Stub(by_cursor) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        riders = client.list_riders()
        assert stub.requests == []
        assert riders.page() == PAGES[""]
        assert client.list_vehicles(cursor="c3").page() == PAGES["c3"]
        for _ in client.list_job_requests():
            break
        assert len(stub.requests) == 3
        assert stub.requests[0].query == []


def test_a_list_that_fails_raises_on_any_page() -> None:
    def answer(request: Any, index: int) -> Reply:
        return api_error(400, "INVALID_CURSOR") if index == 1 else by_cursor(request)

    seen: list[Any] = []
    with Stub(answer) as stub:
        jobs = CourierClient(TEST_KEY, base_url=stub.base_url).list_jobs()
        error = failure(lambda: seen.extend(jobs))
    assert is_courier_error(error, "INVALID_CURSOR")
    assert seen == [1, 2]


# ---------------------------------------------------------------------- files

PHOTO = b"\xff\xd8\xff\x00\x01\x02"


def test_a_file_can_be_bytes_a_binary_file_or_a_path_and_is_sent_again_whole(tmp_path: Path) -> None:
    path = tmp_path / "private-name.jpg"
    path.write_bytes(PHOTO)

    def answer(_request: Any, index: int) -> Reply:
        return ok({"imageUrl": "https://x"}, 201) if index % 2 else api_error(503, "SERVICE_BUSY", headers=NOW)

    with path.open("rb") as opened, Stub(answer) as stub:
        files = [PHOTO, bytearray(PHOTO), memoryview(PHOTO), io.BytesIO(PHOTO), opened, path]
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        for file in files:
            client.upload_vehicle_photo({"file": file})
        assert len(stub.requests) == len(files) * 2
        for index, request in enumerate(stub.requests):
            assert request.form() == [("file", "image", PHOTO)]
            assert b"private-name" not in request.raw
            assert request.raw == stub.requests[index - index % 2].raw

    async def run(base_url: str) -> None:
        async with AsyncCourierClient(TEST_KEY, base_url=base_url) as client:
            await client.upload_vehicle_photo({"file": path})

    with Stub(lambda _r, _i: ok({}, 201)) as stub:
        asyncio.run(run(stub.base_url))
        assert stub.requests[0].form() == [("file", "image", PHOTO)]


def test_a_big_missing_or_wrong_file_is_refused_before_sending() -> None:
    class Endless:
        given = 0

        def read(self, size: int) -> bytes:
            self.given += size
            return b"x" * size

    endless = Endless()
    with Stub(lambda _r, _i: ok({})) as stub:
        client = CourierClient(TEST_KEY, base_url=stub.base_url)
        for file in (endless, bytes(9 * 1024 * 1024 + 1)):
            big = failure(lambda: client.upload_vehicle_photo({"file": file}))
            assert is_courier_error(big, "UPLOAD_TOO_LARGE") and big.status_code is None
        assert endless.given <= 9 * 1024 * 1024 + 64 * 1024
        assert isinstance(failure(lambda: client.upload_vehicle_photo({"file": Path("/no/such/file.jpg")})), OSError)
        # A bare string is refused: it could be a path that came from a user.
        wrong: list[Any] = ["photo.jpg", None, {}, 42, io.StringIO("text")]
        for file in wrong:
            assert isinstance(failure(lambda: client.upload_vehicle_photo({"file": file})), TypeError), file
        assert isinstance(failure(lambda: client.upload_vehicle_photo({})), TypeError)  # type: ignore[typeddict-item]
        assert stub.requests == []
        # Just 9 MB is fine.
        client.upload_vehicle_photo({"file": bytes(9 * 1024 * 1024)})
        assert len(stub.requests) == 1
