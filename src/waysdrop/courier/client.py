"""`CourierClient` and `AsyncCourierClient`."""

from __future__ import annotations

import asyncio
import random
import threading
import time
from typing import Any, Callable, Optional

import httpx

from waysdrop.courier._methods import AsyncCourierMethods, SyncCourierMethods
from waysdrop.courier._transport import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT_SECONDS,
    NO_BODY,
    Call,
    KeyAuth,
    Options,
    Prepared,
    Settings,
    open_answer,
    own_error,
    retry_wait,
    with_cursor,
)
from waysdrop.courier.errors import CourierCallStopped, CourierError
from waysdrop.courier.pages import AsyncCourierList, CourierList

# How often a running call looks at its `stop` event.
_STOP_CHECK_SECONDS = 0.02


def _timed_out(prepared: Prepared) -> CourierError:
    return own_error("REQUEST_TIMED_OUT", f"No answer within {prepared.timeout:g} seconds.", prepared)


def _unreachable(prepared: Prepared, error: httpx.RequestError) -> CourierError:
    # Only the kind of the failure: its own text can hold parts of the request.
    return own_error("CONNECTION_FAILED", f"Could not reach Waysdrop ({type(error).__name__}).", prepared)


def _until_stopped(work: Callable[[], object], stop: threading.Event, prepared: Prepared) -> object:
    """Runs `work` on another thread, and gives up on it when `stop` is set. The
    request itself can't be taken back: it ends on its own, at the latest at its
    time limit, and its answer is dropped."""
    done = threading.Event()
    answers: list[object] = []
    failures: list[BaseException] = []

    def run() -> None:
        try:
            answers.append(work())
        except BaseException as error:  # handed to the caller's thread
            failures.append(error)
        finally:
            done.set()

    if stop.is_set():
        raise CourierCallStopped(prepared.operation, prepared.idempotency_key)
    threading.Thread(target=run, name="waysdrop-courier-call", daemon=True).start()
    while not done.wait(_STOP_CHECK_SECONDS):
        if stop.is_set():
            raise CourierCallStopped(prepared.operation, prepared.idempotency_key)
    if failures:
        raise failures[0]
    return answers[0]


class CourierClient(SyncCourierMethods):
    """Runs your courier company's Waysdrop jobs from your own server.

        courier = CourierClient(os.environ.get("WAYSDROP_COURIER_KEY"))
        account = courier.get_courier_account()

    Every method has the name of the API's operation, and takes, in this order:
    the ids in the path, the body, then keywords: the filters of a list and the
    options. It gives you the answer's `data`, or raises a `CourierError`.

    Options of every call: `timeout` (seconds for one try), `stop` (a
    `threading.Event` that ends the call, the waits between tries included) and
    `correlation_id`. Writes also take `idempotency_key`: for 24 hours the same
    key never acts twice. The client makes one for each call and uses it again
    on its own retries.

    Args:
        api_key: The key from the courier website, under API. It decides
            everything: `wsc_test_...` works with practice jobs, `wsc_live_...`
            with real ones. Keep it on your server, in an environment variable
            or a secret store.
        base_url: Another address for the API, for example a test server of your
            own. Must be `https`, or this computer.
        timeout: How long one try may take, in seconds.
        max_retries: How often a call is sent again when that is safe; 0 turns
            it off.
        client: Your own `httpx.Client`, for example one with a proxy. You close
            it yourself.
    """

    def __init__(
        self,
        api_key: Optional[str],
        *,
        base_url: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        client: Optional[httpx.Client] = None,
    ) -> None:
        self._settings = Settings(api_key, base_url, timeout, max_retries)
        self._auth = KeyAuth(self._settings.key)
        self._owns_client = client is None
        self._client = httpx.Client() if client is None else client

    def __repr__(self) -> str:
        return f"CourierClient(mode={self._settings.mode!r}, base_url={self._settings.base_url!r})"

    def close(self) -> None:
        """Closes the connections. A `client` you passed in stays open."""
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> CourierClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _list(self, call: Call, options: Options) -> CourierList[Any, Any]:
        return CourierList(lambda cursor: self._call(with_cursor(call, cursor), options))

    def _call(self, call: Call, options: Options) -> object:
        prepared = self._settings.prepare(call, options)
        stop = options.stop
        retries = 0
        while True:
            try:
                if stop is None:
                    return self._try(prepared)
                return _until_stopped(lambda: self._try(prepared), stop, prepared)
            except CourierError as error:
                wait = retry_wait(error, retries, random.random()) if retries < self._settings.max_retries else None
                if wait is None:
                    raise
            if stop is None:
                time.sleep(wait)
            elif stop.wait(wait):
                raise CourierCallStopped(prepared.operation, prepared.idempotency_key)
            retries += 1

    def _try(self, prepared: Prepared) -> object:
        deadline = time.monotonic() + prepared.timeout
        content = bytearray()
        try:
            with self._client.stream(
                prepared.method,
                prepared.url,
                headers=dict(prepared.headers),
                content=prepared.content,
                timeout=prepared.timeout,
                auth=self._auth,
                # Followed, a redirect would carry the key to another address.
                follow_redirects=False,
            ) as response:
                for chunk in response.iter_bytes():
                    content += chunk
                    # httpx limits each read, not the whole answer.
                    if time.monotonic() > deadline:
                        raise httpx.ReadTimeout("the answer took too long")
        except httpx.TimeoutException:
            failure = _timed_out(prepared)
        except httpx.RequestError as error:
            failure = _unreachable(prepared, error)
        else:
            return open_answer(response.status_code, response.headers, bytes(content), prepared)
        # Raised outside `except`, so the traceback holds nothing of the request.
        raise failure


class AsyncCourierClient(AsyncCourierMethods):
    """`CourierClient` for asyncio: the same methods, awaited.

        async with AsyncCourierClient(os.environ.get("WAYSDROP_COURIER_KEY")) as courier:
            account = await courier.get_courier_account()
            async for job in courier.list_jobs():
                ...

    To stop a call, cancel its task, as with any coroutine: that also ends the
    wait between tries. A write you may cancel needs your own `idempotency_key`,
    so that you can repeat it safely.

    The arguments are those of `CourierClient`; `client` is an `httpx.AsyncClient`.
    """

    def __init__(
        self,
        api_key: Optional[str],
        *,
        base_url: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self._settings = Settings(api_key, base_url, timeout, max_retries)
        self._auth = KeyAuth(self._settings.key)
        self._owns_client = client is None
        self._client = httpx.AsyncClient() if client is None else client

    def __repr__(self) -> str:
        return f"AsyncCourierClient(mode={self._settings.mode!r}, base_url={self._settings.base_url!r})"

    async def aclose(self) -> None:
        """Closes the connections. A `client` you passed in stays open."""
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> AsyncCourierClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    def _list(self, call: Call, options: Options) -> AsyncCourierList[Any, Any]:
        return AsyncCourierList(lambda cursor: self._call(with_cursor(call, cursor), options))

    async def _call(self, call: Call, options: Options) -> object:
        if call.upload is NO_BODY:
            prepared = self._settings.prepare(call, options)
        else:
            # Reading a file blocks, so not on the event loop.
            prepared = await asyncio.to_thread(self._settings.prepare, call, options)
        retries = 0
        while True:
            try:
                return await self._try(prepared)
            except CourierError as error:
                wait = retry_wait(error, retries, random.random()) if retries < self._settings.max_retries else None
                if wait is None:
                    raise
            await asyncio.sleep(wait)
            retries += 1

    async def _try(self, prepared: Prepared) -> object:
        request = self._client.request(
            prepared.method,
            prepared.url,
            headers=dict(prepared.headers),
            content=prepared.content,
            timeout=prepared.timeout,
            auth=self._auth,
            follow_redirects=False,
        )
        try:
            response = await asyncio.wait_for(request, prepared.timeout)
        except (asyncio.TimeoutError, httpx.TimeoutException):
            failure = _timed_out(prepared)
        except httpx.RequestError as error:
            failure = _unreachable(prepared, error)
        else:
            return open_answer(response.status_code, response.headers, response.content, prepared)
        raise failure
