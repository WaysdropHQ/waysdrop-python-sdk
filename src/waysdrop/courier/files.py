"""Images to upload, and the form they go in."""

from __future__ import annotations

from typing import Mapping, Tuple

import httpx

from waysdrop._images import ImageFile, read_file
from waysdrop.courier.errors import CourierError


CourierFile = ImageFile
"""An image to upload: its bytes, a binary file (opened with "rb"), or a
`pathlib.Path` to a file on this computer. JPG, PNG, WebP or AVIF, up to 9 MB."""


def _too_large(operation: str) -> CourierError:
    return CourierError(
        "The file is over 9 MB. It was not sent.",
        operation=operation,
        code="UPLOAD_TOO_LARGE",
        next_step="Make it smaller and send it again.",
    )


def upload_form(body: Mapping[str, object], operation: str) -> Tuple[bytes, str]:
    """`(body, Content-Type)` of an upload, made once so every try sends the same
    bytes. The file goes last and without its name, which can say something
    about a person."""
    if "file" not in body:
        raise TypeError('the body needs "file"')
    content = read_file(body["file"], lambda: _too_large(operation))
    fields = {name: str(value) for name, value in body.items() if name != "file" and value is not None}
    form = httpx.Request(
        "POST",
        "http://localhost",
        data=fields,
        files={"file": ("image", content, "application/octet-stream")},
    )
    return form.read(), form.headers["Content-Type"]
