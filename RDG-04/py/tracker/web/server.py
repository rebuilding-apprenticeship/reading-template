"""The HTTP adapter: turns the standard library's requests into Request objects, and Responses back."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from .http import Request


class _Handler(BaseHTTPRequestHandler):
    server_version = "tracker/1.4"
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        self._handle()

    def do_POST(self) -> None:
        self._handle()

    def do_PATCH(self) -> None:
        self._handle()

    def _handle(self) -> None:
        threading.current_thread().name = "request"
        app = self.server.app  # type: ignore[attr-defined]
        url = urlsplit(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        req = Request(
            method=self.command,
            path=url.path,
            query=dict(parse_qsl(url.query)),
            headers={k.lower(): v for k, v in self.headers.items()},
            body=self.rfile.read(length) if length else b"",
        )
        resp = app.handle(req)
        payload = resp.encode()
        self.send_response(resp.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        for name, value in resp.headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        # The client has its response now. Anything registered with req.after_response runs here,
        # on this request's thread.
        for fn in req._after:
            try:
                fn()
            except Exception:
                app.log.exception("after-response hook failed", req=req.id)

    def log_message(self, format: str, *args: Any) -> None:
        self.server.app.log.trace("http", format % args)  # type: ignore[attr-defined]


def serve(app: Any, host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((host, port), _Handler)
    httpd.daemon_threads = True
    httpd.app = app  # type: ignore[attr-defined]
    return httpd
