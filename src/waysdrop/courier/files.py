"""Images to upload, and the form they go in."""

from __future__ import annotations

import os
from typing import IO, Mapping, Protocol, Tuple, Union

import httpx

from waysdrop.courier.errors import CourierError


class SupportsRead(Protocol):
    """A binary file, or anything with its `read`."""

    def read(self, size: int, /) -> bytes: ...


CourierFile = Union[bytes, bytearray, memoryview, "os.PathLike[str]", IO[bytes], SupportsRead]
"""An image to upload: its bytes, a binary file (opened with "rb"), or a
`pathlib.Path` to a file on this computer. JPG, PNG, WebP or AVIF, up to 9 MB."""

_MAX_BYTES = 9 * 1024 * 1024
_CHUNK = 64 * 1024
_NOT_A_FILE = 'file must be bytes, a binary file or a pathlib.Path, such as Path("photo.jpg")'


def _too_large(operation: str) -> CourierError:
    return CourierError(
        "The file is over 9 MB. It was not sent.",
        operation=operation,
        code="UPLOAD_TOO_LARGE",
        next_step="Make it smaller and send it again.",
    )


def _read_all(source: object, operation: str) -> bytes:
    """Reads a binary file to its end, but stops past 9 MB: an endless one
    can't fill the memory. O(bytes)."""
    read = getattr(source, "read", None)
    if not callable(read):
        raise TypeError(_NOT_A_FILE)
    parts: list[bytes] = []
    size = 0
    while True:
        part = read(_CHUNK)
        if not isinstance(part, (bytes, bytearray)):
            raise TypeError('the file must give bytes: open it with "rb"')
        if not part:
            return b"".join(parts)
        size += len(part)
        if size > _MAX_BYTES:
            raise _too_large(operation)
        parts.append(bytes(part))


def read_file(file: object, operation: str) -> bytes:
    """The whole file in memory, so that a retry can send it again."""
    if isinstance(file, (bytes, bytearray, memoryview)):
        if memoryview(file).nbytes > _MAX_BYTES:
            raise _too_large(operation)
        return bytes(file)
    # Only a Path is a path: a plain text could come from someone else and name
    # any file on this server.
    if isinstance(file, os.PathLike):
        with open(file, "rb") as opened:
            return _read_all(opened, operation)
    return _read_all(file, operation)


def upload_form(body: Mapping[str, object], operation: str) -> Tuple[bytes, str]:
    """`(body, Content-Type)` of an upload, made once so every try sends the same
    bytes. The file goes last and without its name, which can say something
    about a person."""
    if "file" not in body:
        raise TypeError('the body needs "file"')
    content = read_file(body["file"], operation)
    fields = {name: str(value) for name, value in body.items() if name != "file" and value is not None}
    form = httpx.Request(
        "POST",
        "http://localhost",
        data=fields,
        files={"file": ("image", content, "application/octet-stream")},
    )
    return form.read(), form.headers["Content-Type"]
