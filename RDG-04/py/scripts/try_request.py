"""Send one request to a fresh tracker and show everything that ran: middleware, handler, SQL, the
background job, and what changed in the database afterwards.

    python run.py run RDG-04 comment     POST a comment on WEB-3 that mentions @dana
    python run.py run RDG-04 close       PATCH WEB-2 to closed
    python run.py run RDG-04 list        GET the open issues of WEB, two per page

Run it after you've written your trace, to check it. --json prints only a summary (verify uses it).
"""

from __future__ import annotations

import http.client
import json
import sqlite3
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tracker.app import App  # noqa: E402
from tracker.config import Settings  # noqa: E402
from tracker.db.seed import seed  # noqa: E402
from tracker.logs import Log  # noqa: E402
from tracker.web.server import serve  # noqa: E402

NOW = "2026-11-16T09:30:00Z"
REQUESTS = {
    "comment": [
        ("POST", "/projects/WEB/issues/3/comments", "tok-bob",
         {"body": "Reproduced on staging with the new theme. @dana can you take a look?"}, {"Idempotency-Key": "c-7f3a"}),
        ("POST", "/projects/WEB/issues/3/comments", "tok-bob",
         {"body": "Reproduced on staging with the new theme. @dana can you take a look?"}, {"Idempotency-Key": "c-7f3a"}),
    ],
    "close": [("PATCH", "/projects/WEB/issues/2", "tok-alice", {"status": "closed"}, {})],
    "list": [
        ("GET", "/projects/WEB/issues?status=open&limit=2", "tok-carol", None, {}),
        ("GET", "/projects/WEB/issues?status=open&limit=2&cursor=2", "tok-carol", None, {}),
    ],
}


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    quiet = "--json" in sys.argv
    if len(args) != 1 or args[0] not in REQUESTS:
        print("usage: try_request.py comment|close|list [--json]")
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        log = Log(out=sys.stdout)
        app = App(Settings(db_path=str(Path(tmp) / "tracker.db"), poll_seconds=0.2), clock=lambda: NOW, log=log)
        app.migrate()
        seed(app.db)
        app.start()
        httpd = serve(app)
        threading.Thread(target=httpd.serve_forever, name="http", daemon=True).start()
        log.tracing = log.sql_enabled = not quiet
        results = []
        try:
            for n, (method, path, token, body, headers) in enumerate(REQUESTS[args[0]], 1):
                if not quiet:
                    print(f"\n=== request {n}: {method} {path} as {token.removeprefix('tok-')}")
                results.append(send(httpd.server_address[1], method, path, token, body, headers))
                if not quiet:
                    r = results[-1]
                    print(f"=== response {n}: {r['status']}" + (" (Idempotent-Replay)" if r["replay"] else ""))
                    print(json.dumps(r["body"], indent=2))
                wait_for_outbox(app)
        finally:
            log.tracing = log.sql_enabled = False
            httpd.shutdown()
            app.stop()
        summary = {"responses": results, **database_state(app)}
        if quiet:
            print(json.dumps(summary, sort_keys=True))
        else:
            print("\n=== afterwards, in the database")
            for name in ("notifications", "watchers", "outbox"):
                print(f"{name}:")
                for row in summary[name]:
                    print(f"  {row}")
    return 0


def send(port: int, method: str, path: str, token: str, body, headers: dict) -> dict:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    payload = json.dumps(body).encode() if body is not None else None
    all_headers = {"Authorization": f"Bearer {token}", **headers}
    if payload is not None:
        all_headers["Content-Type"] = "application/json"
    conn.request(method, path, body=payload, headers=all_headers)
    resp = conn.getresponse()
    data = resp.read()
    conn.close()
    time.sleep(0.05)  # let after-response hooks finish before the next request
    return {"status": resp.status, "body": json.loads(data) if data else None,
            "replay": resp.getheader("Idempotent-Replay") == "true"}


def wait_for_outbox(app: App, timeout: float = 5.0) -> None:
    """Wait until the notifier has handled every event (on our own connection, so it isn't traced)."""
    conn = sqlite3.connect(app.settings.db_path)
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            if conn.execute("SELECT COUNT(*) FROM outbox WHERE processed_at IS NULL").fetchone()[0] == 0:
                return
            time.sleep(0.05)
    finally:
        conn.close()


def database_state(app: App) -> dict:
    conn = sqlite3.connect(app.settings.db_path)
    try:
        return _state(lambda sql: conn.execute(sql).fetchall())
    finally:
        conn.close()


def _state(q) -> dict:
    return {
        "notifications": [list(r) for r in q(
            "SELECT u.login, n.kind, n.text FROM notifications n JOIN users u ON u.id = n.user_id ORDER BY n.id")],
        "watchers": [list(r) for r in q(
            "SELECT i.number, u.login FROM watchers w JOIN issues i ON i.id = w.issue_id JOIN users u ON u.id = w.user_id "
            "WHERE i.project_id = 1 ORDER BY i.number, u.id")],
        "outbox": [list(r) for r in q("SELECT id, topic, processed_at IS NOT NULL FROM outbox ORDER BY id")],
        "comments": [list(r) for r in q("SELECT id, issue_id, author_id, state FROM comments ORDER BY id")],
        "idempotency_keys": [list(r) for r in q("SELECT user_id, key, status FROM idempotency_keys ORDER BY key")],
    }


if __name__ == "__main__":
    sys.exit(main())
