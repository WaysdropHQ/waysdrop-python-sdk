"""Reading images from the caller, for every call that uploads one, and the photo upload's form."""

from __future__ import annotations

import os
from typing import IO, Callable, Literal, Protocol, Sequence, Tuple, Union

import httpx


class SupportsRead(Protocol):
    """A binary file, or anything with its `read`."""

    def read(self, size: int, /) -> bytes: ...


ImageFile = Union[bytes, bytearray, memoryview, "os.PathLike[str]", IO[bytes], SupportsRead]
"""An image to upload: its bytes, a binary file (opened with "rb"), or a
`pathlib.Path` to a file on this computer."""

_MAX_BYTES = 9 * 1024 * 1024
_CHUNK = 64 * 1024
_NOT_A_FILE = 'file must be bytes, a binary file or a pathlib.Path, such as Path("photo.jpg")'

_MAX_IMAGES = 7
# The server reads no further than this for the file's own type.
_HEADER_BYTES = 4096
_AVIF = (b"avif", b"avis")
_HEIC = (b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1")


def _read_all(source: object, too_large: Callable[[], Exception]) -> bytes:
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
            raise too_large()
        parts.append(bytes(part))


def read_file(file: object, too_large: Callable[[], Exception]) -> bytes:
    """The whole file in memory, so that a retry can send it again."""
    if isinstance(file, (bytes, bytearray, memoryview)):
        if memoryview(file).nbytes > _MAX_BYTES:
            raise too_large()
        return bytes(file)
    # Only a Path is a path: a plain text could come from someone else and name
    # any file on this server.
    if isinstance(file, os.PathLike):
        with open(file, "rb") as opened:
            return _read_all(opened, too_large)
    return _read_all(file, too_large)


def _kind_of(header: bytes) -> Literal["accepted", "heic", "other"]:
    """What the first bytes say the file is, by the server's own rules; its name and stated
    type are never looked at. O(1): `header` is at most 4 KiB."""
    if header.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF87a", b"GIF89a")):  # JPG, PNG, GIF
        return "accepted"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "accepted"
    if len(header) < 16 or header[4:8] != b"ftyp":
        return "other"

    # AVIF and HEIC share one container. It names its brand at 8, and the ones it is
    # compatible with from 16 to the end of the first box.
    brand = header[8:12]
    if brand in _AVIF:
        return "accepted"
    if brand not in _HEIC:
        return "other"
    if brand in (b"mif1", b"msf1"):
        end = min(len(header), max(int.from_bytes(header[:4], "big"), 16))
        if any(header[at : at + 4] in _AVIF for at in range(16, end - 3, 4)):
            return "accepted"
    return "heic"


def _refused(number: int, why: str) -> ValueError:
    return ValueError(f"Image {number} {why} Nothing was sent.")


def images_form(files: Sequence[ImageFile]) -> Tuple[bytes, str]:
    """`(body, Content-Type)` of a photo upload, checked against what the API takes. A
    `ValueError` or `TypeError` means nothing was sent. The files go without their names,
    which can say something about a person. O(bytes)."""
    if not isinstance(files, (list, tuple)) or not 1 <= len(files) <= _MAX_IMAGES:
        raise ValueError(f"files must be a list of 1 to {_MAX_IMAGES} images. Nothing was sent.")
    parts: list[Tuple[str, Tuple[str, bytes, str]]] = []
    for number, file in enumerate(files, start=1):
        content = read_file(file, lambda: _refused(number, "is over 9 MB. Make it smaller."))
        kind = _kind_of(content[:_HEADER_BYTES])
        if kind == "heic":
            raise _refused(number, "is a HEIC photo (the iPhone format). Turn it into a JPG or PNG.")
        if kind == "other":
            raise _refused(number, "is not a JPG, PNG, WebP, GIF or AVIF image.")
        parts.append(("files", ("image", content, "application/octet-stream")))
    form = httpx.Request("POST", "http://localhost", files=parts)
    return form.read(), form.headers["Content-Type"]
