"""A real HTTP server for the courier tests, and the answers it can give."""

from __future__ import annotations

import json
import socket
import socketserver
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Optional, Union
from urllib.parse import parse_qsl, urlsplit

TEST_KEY = "wsc_test_" + "ab12" * 16
CORRELATION_ID = "0f9a6c1e-7b8d-4c2a-9e51-3d2f1a7b6c90"


@dataclass
class Reply:
    status: int = 200
    body: Any = None
    """A `str` is sent as it is, anything else as JSON."""
    headers: dict[str, str] = field(default_factory=dict)


@dataclass
class Request:
    method: str
    path: str
    query: list[tuple[str, str]]
    headers: dict[str, str]
    """By lower-case name."""
    raw: bytes

    @property
    def json(self) -> Any:
        return json.loads(self.raw)

    def form(self) -> list[tuple[str, Optional[str], bytes]]:
        """`(name, filename, content)` of each part of a multipart body, in order."""
        boundary = self.headers["content-type"].split("boundary=")[1].encode()
        parts = []
        for part in self.raw.split(b"--" + boundary)[1:-1]:
            head, _, content = part[2:-2].partition(b"\r\n\r\n")
            disposition = next(h for h in head.decode().split("\r\n") if h.lower().startswith("content-disposition"))
            values = dict(item.split("=", 1) for item in disposition.split("; ")[1:])
            filename = values.get("filename")
            parts.append((values["name"].strip('"'), filename.strip('"') if filename else None, content))
        return parts


Answer = Union[Reply, str]
"""A `Reply`, or `"drop"` to cut the connection, or `"hang"` to say nothing."""


def ok(data: Any, status: int = 200) -> Reply:
    return Reply(status, {"success": True, "message": "OK", "data": data})


def api_error(status: int, code: str, details: Optional[dict] = None, headers: Optional[dict] = None) -> Reply:
    """An error body of the Courier API."""
    body = {
        "statusCode": status,
        "correlationId": CORRELATION_ID,
        "method": "POST",
        "timestamp": "2026-12-24T10:20:00.000Z",
        "path": "/api/courier/x",
        "message": f"Words about {code}.",
        "details": {"code": code, "nextStep": f"What to do about {code}.", **(details or {})},
    }
    return Reply(status, body, headers or {})


def in_turn(*answers: Answer) -> Callable[[Request, int], Answer]:
    return lambda _request, index: answers[index]


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self) -> None:
        # HTTPServer also looks up this computer's name here, which can take half a minute on macOS.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = str(self.server_address[0]), self.server_address[1]


class Stub:
    """Answers with `answer(request, index)` and keeps every request. Use it in a `with`."""

    def __init__(self, answer: Callable[[Request, int], Answer]) -> None:
        self.requests: list[Request] = []
        self._released = threading.Event()
        stub = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _serve(self) -> None:
                url = urlsplit(self.path)
                raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                headers = {name.lower(): value for name, value in self.headers.items()}
                request = Request(self.command, url.path, parse_qsl(url.query), headers, raw)
                stub.requests.append(request)
                reply = answer(request, len(stub.requests) - 1)
                if reply == "hang":
                    stub._released.wait(10)
                if isinstance(reply, str):
                    self.close_connection = True
                    self.connection.shutdown(socket.SHUT_RDWR)
                    return
                body = reply.body if isinstance(reply.body, str) else json.dumps(reply.body)
                content = body.encode()
                self.send_response(reply.status)
                for name, value in {"Content-Type": "application/json", **reply.headers}.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

            do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

            def log_message(self, *args: object) -> None:
                pass

        self._server = _Server(("127.0.0.1", 0), Handler)
        self.base_url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def __enter__(self) -> Stub:
        threading.Thread(target=self._server.serve_forever, args=(0.02,), daemon=True).start()
        return self

    def __exit__(self, *args: object) -> None:
        self._released.set()
        self._server.shutdown()
        self._server.server_close()
