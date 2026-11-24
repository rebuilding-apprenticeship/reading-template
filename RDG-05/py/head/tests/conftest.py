"""Fixtures: a fresh tracker with the demo data, served on a free port, and a small client for it."""

from __future__ import annotations

import http.client
import json
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tracker.app import App  # noqa: E402
from tracker.config import Settings  # noqa: E402
from tracker.db.seed import seed  # noqa: E402
from tracker.web.server import serve  # noqa: E402


class Client:
    def __init__(self, app: App, port: int) -> None:
        self.app = app
        self.port = port

    def request(self, method: str, path: str, token: str | None = "tok-bob", body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        all_headers = dict(headers or {})
        if token:
            all_headers["Authorization"] = f"Bearer {token}"
        payload = None
        if body is not None:
            payload = json.dumps(body).encode()
            all_headers.setdefault("Content-Type", "application/json")
        conn.request(method, path, body=payload, headers=all_headers)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, (json.loads(data) if data else None), dict(resp.getheaders())

    def drain(self) -> None:
        """Wait until the notifier has processed every outbox event."""
        for _ in range(200):
            if self.app.db.one("SELECT COUNT(*) FROM outbox WHERE processed_at IS NULL")[0] == 0:
                return
            time.sleep(0.02)
        raise AssertionError("the notifier didn't drain the outbox within 4 s")

    def rows(self, sql: str, params: tuple = ()) -> list[tuple]:
        return [tuple(r) for r in self.app.db.all(sql, params)]


def make_app(tmp_path: Path, **settings) -> App:
    app = App(Settings(db_path=str(tmp_path / "tracker.db"), poll_seconds=0.1, **settings),
              clock=lambda: "2026-11-16T09:30:00Z")
    app.migrate()
    seed(app.db)
    return app


@pytest.fixture
def make_client(tmp_path):
    started = []

    def make(**settings) -> Client:
        home = tmp_path / f"app{len(started)}"
        home.mkdir()
        app = make_app(home, **settings)
        app.start()
        httpd = serve(app)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        started.append((app, httpd))
        return Client(app, httpd.server_address[1])

    yield make
    for app, httpd in started:
        httpd.shutdown()
        app.stop()


@pytest.fixture
def client(make_client) -> Client:
    return make_client()
