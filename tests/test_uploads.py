"""`client.upload_images`: what is sent, and what is refused before sending."""

import asyncio
import io
from pathlib import Path
from typing import Any, Callable, Optional

import pytest

from courier_stub import Reply, Request, Stub, ok
from waysdrop import AsyncWaysdropClient, WaysdropClient, WaysdropError, is_waysdrop_error

KEY = "wsp_staging_" + "a" * 64
MB = 1024 * 1024
JPG = b"\xff\xd8\xff\xe0 a photo"
TOO_LARGE = "Image 2 is over 9 MB. Make it smaller. Nothing was sent."


def ftyp(brand: str, *compatible: str) -> bytes:
    """An `ftyp` box: size, `ftyp`, brand, version, then the compatible brands."""
    size = (16 + 4 * len(compatible)).to_bytes(4, "big")
    return size + f"ftyp{brand}\0\0\0\0{''.join(compatible)}".encode() + b"rest of the file"


class Sent:
    def __init__(self) -> None:
        self.requests: list[Request] = []
        self.result: Any = None


def upload(
    files: Any, asynchronous: bool, replies: Optional[Callable[[Request, int], Reply]] = None
) -> Sent:
    """One call against a stub server. `result` is the answer, or what was raised."""
    sent = Sent()
    with Stub(replies or (lambda _r, _i: ok({"urls": ["https://shop.example/1"]}))) as stub:
        options: dict[str, Any] = {"base_url": stub.base_url, "display_currency": "NGN"}
        try:
            if asynchronous:

                async def main() -> Any:
                    async with AsyncWaysdropClient(KEY, **options) as client:
                        return await client.upload_images(files)

                sent.result = asyncio.run(main())
            else:
                with WaysdropClient(KEY, **options) as client:
                    sent.result = client.upload_images(files)
        except (WaysdropError, ValueError, TypeError, OSError) as err:
            sent.result = err
        sent.requests = stub.requests
    return sent


def refused(sent: Sent, kind: type, message: str) -> None:
    assert type(sent.result) is kind, sent.result
    assert str(sent.result) == message
    assert sent.requests == []


both = pytest.mark.parametrize("asynchronous", [False, True], ids=["sync", "async"])


class Reader:
    """Something with only a `read`, giving two bytes at a time."""

    def __init__(self, data: bytes) -> None:
        self._data = io.BytesIO(data)

    def read(self, size: int, /) -> bytes:
        return self._data.read(2)


@both
def test_takes_every_kind_of_input_in_order_and_without_names(asynchronous: bool, tmp_path: Path) -> None:
    path = tmp_path / "ada-obi-passport.jpg"
    path.write_bytes(JPG + b"4")
    opened_path = tmp_path / "tunde-bello.jpg"
    opened_path.write_bytes(JPG + b"5")
    urls = ["https://shop.example/1", {"error": "UPLOAD_FAILED"}, "https://shop.example/3"]
    urls += ["https://shop.example/4", "https://shop.example/5", "https://shop.example/6"]

    with opened_path.open("rb") as opened:
        files = [JPG + b"1", bytearray(JPG + b"2"), Reader(JPG + b"3"), path, opened, memoryview(JPG + b"6")]
        sent = upload(files, asynchronous, lambda _r, _i: ok({"urls": urls}))

    assert sent.result == {"urls": urls}  # a failed one stays between two addresses
    [request] = sent.requests
    assert (request.method, request.path, request.query) == ("POST", "/file/bulk-upload", [("use", "delivery")])
    assert request.headers["api-key"] == KEY
    assert "idempotency-key" not in request.headers
    assert request.headers["content-type"].startswith("multipart/form-data; boundary=")
    assert request.form() == [("files", "image", JPG + str(n).encode()) for n in range(1, 7)]
    assert request.raw.count(b"Content-Type: application/octet-stream") == 6
    for name in (b"ada-obi", b"tunde-bello"):
        assert name not in request.raw


@both
def test_takes_every_type_the_api_takes(asynchronous: bool) -> None:
    files = [
        JPG,
        b"\x89PNG\r\n\x1a\n rest",
        b"GIF87a rest",
        b"GIF89a rest",
        b"RIFF\0\0\0\0WEBPVP8 ",
        ftyp("avif"),
        ftyp("mif1", "miaf", "avif"),
    ]
    sent = upload(files, asynchronous)
    assert [content for _, _, content in sent.requests[0].form()] == files


@both
def test_nine_mb_is_taken_and_one_byte_more_is_refused(asynchronous: bool, tmp_path: Path) -> None:
    big = JPG + bytes(9 * MB + 1 - len(JPG))
    assert len(upload([big[: 9 * MB]], asynchronous).requests) == 1
    path = tmp_path / "big.jpg"
    path.write_bytes(big)
    for second in (big, path, io.BytesIO(big)):
        refused(upload([JPG, second], asynchronous), ValueError, TOO_LARGE)


class Endless:
    def __init__(self) -> None:
        self.given = 0

    def read(self, size: int, /) -> bytes:
        self.given += size
        return bytes(size)


@both
def test_an_endless_stream_is_not_read_to_the_end(asynchronous: bool) -> None:
    endless = Endless()
    refused(upload([endless], asynchronous), ValueError, "Image 1 is over 9 MB. Make it smaller. Nothing was sent.")
    assert endless.given == 9 * MB + 64 * 1024  # one piece past the limit


HEIC = "Image 1 is a HEIC photo (the iPhone format). Turn it into a JPG or PNG. Nothing was sent."
NOT_IMAGE = "Image 1 is not a JPG, PNG, WebP, GIF or AVIF image. Nothing was sent."
COUNT = "files must be a list of 1 to 7 images. Nothing was sent."


@pytest.mark.parametrize(
    "files,message",
    [
        ([ftyp("heic")], HEIC),
        ([ftyp("mif1", "heic")], HEIC),
        ([ftyp("mif1")], HEIC),
        ([ftyp("isom")], NOT_IMAGE),
        ([b"%PDF-1.7 a paper"], NOT_IMAGE),
        ([b"<svg></svg>"], NOT_IMAGE),
        ([b"RIFF\0\0\0\0WAVE"], NOT_IMAGE),
        ([b""], NOT_IMAGE),
        ([], COUNT),
        ([JPG] * 8, COUNT),
        (JPG, COUNT),
        (None, COUNT),
    ],
)
def test_what_the_api_refuses_is_refused_before_sending(files: Any, message: str) -> None:
    refused(upload(files, False), ValueError, message)


@pytest.mark.parametrize("file", ["photo.jpg", None, {}])
def test_something_that_is_no_file_is_a_type_error(file: Any) -> None:
    refused(
        upload([file], False),
        TypeError,
        'file must be bytes, a binary file or a pathlib.Path, such as Path("photo.jpg")',
    )


@both
def test_a_path_that_does_not_exist_sends_nothing(asynchronous: bool, tmp_path: Path) -> None:
    sent = upload([JPG, tmp_path / "no-such.jpg"], asynchronous)
    assert isinstance(sent.result, FileNotFoundError)
    assert sent.requests == []


@both
def test_the_apis_own_refusals_are_a_waysdrop_error_with_or_without_a_code(asynchronous: bool) -> None:
    replies = [
        Reply(413, {"statusCode": 413, "message": "File too large"}),
        Reply(415, {"statusCode": 415, "message": "HEIC", "details": {"code": "UPLOAD_HEIC_UNSUPPORTED"}}),
    ]
    too_large, heic = (upload([JPG], asynchronous, lambda _r, _i, reply=reply: reply).result for reply in replies)
    assert isinstance(too_large, WaysdropError)
    assert (too_large.status_code, too_large.code) == (413, None)
    assert is_waysdrop_error(heic, "UPLOAD_HEIC_UNSUPPORTED")
