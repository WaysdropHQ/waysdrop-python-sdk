"""Lists that come in pages."""

from __future__ import annotations

from typing import Any, AsyncIterator, Awaitable, Callable, Generic, Iterator, Optional, TypeVar, cast

PageT = TypeVar("PageT")
ItemT = TypeVar("ItemT")


def _parts(page: object) -> tuple[list[Any], Optional[str]]:
    body = cast("dict[str, Any]", page)
    return body["items"], body["page"]["nextCursor"]


class CourierList(Generic[PageT, ItemT]):
    """What a list method returns. Use it in one of two ways:

        for job in courier.list_jobs():          # every item, page after page
            ...
        page = courier.list_jobs().page()        # one page: page["items"], page["page"]

    Nothing is sent until you do one of them, and each use asks again."""

    def __init__(self, load: Callable[[Optional[str]], object]) -> None:
        self._load = load

    def page(self) -> PageT:
        """One page: the first, or the one your `cursor` names."""
        return cast("PageT", self._load(None))

    def __iter__(self) -> Iterator[ItemT]:
        cursor: Optional[str] = None
        while True:
            items, cursor = _parts(self._load(cursor))
            yield from items
            if not cursor:
                return


class AsyncCourierList(Generic[PageT, ItemT]):
    """What a list method of `AsyncCourierClient` returns. Use it in one of two ways:

        async for job in courier.list_jobs():       # every item, page after page
            ...
        page = await courier.list_jobs().page()     # one page: page["items"], page["page"]

    Nothing is sent until you do one of them, and each use asks again."""

    def __init__(self, load: Callable[[Optional[str]], Awaitable[object]]) -> None:
        self._load = load

    async def page(self) -> PageT:
        """One page: the first, or the one your `cursor` names."""
        return cast("PageT", await self._load(None))

    async def __aiter__(self) -> AsyncIterator[ItemT]:
        cursor: Optional[str] = None
        while True:
            items, cursor = _parts(await self._load(cursor))
            for item in items:
                yield item
            if not cursor:
                return
