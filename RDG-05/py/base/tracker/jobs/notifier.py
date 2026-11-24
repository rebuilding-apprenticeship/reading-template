"""The notifier: a background thread that turns outbox events into notifications for people.

It wakes when kicked (the event bus kicks it after a transaction that emitted events commits) or
every poll_seconds, whichever comes first, and works through the outbox oldest first.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable

from ..db.repos import NotificationRepo, OutboxRepo, UserRepo, WatcherRepo


class Notifier:
    BATCH = 20

    def __init__(self, db, outbox: OutboxRepo, notifications: NotificationRepo, watchers: WatcherRepo,
                 users: UserRepo, clock: Callable[[], str], log, poll_seconds: float) -> None:
        self._db = db
        self._outbox = outbox
        self._notifications = notifications
        self._watchers = watchers
        self._users = users
        self._clock = clock
        self._log = log
        self._poll = poll_seconds
        self._wake = threading.Event()
        self._stopping = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="notifier", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=5)

    def kick(self) -> None:
        self._log.trace("notifier", "kicked")
        self._wake.set()

    def _run(self) -> None:
        while not self._stopping.is_set():
            self._wake.wait(self._poll)
            self._wake.clear()
            try:
                self.process_pending()
            except Exception:
                self._log.exception("notifier batch failed")

    def process_pending(self) -> int:
        """Handle up to BATCH pending events, each in its own transaction. Returns how many."""
        done = 0
        for event in self._outbox.pending(self.BATCH):
            with self._db.transaction():
                handler = self._HANDLERS.get(event.topic)
                if handler is not None:
                    handler(self, json.loads(event.payload))
                self._outbox.mark_processed(event.id, self._clock())
            self._log.trace("notifier", f"processed outbox_id={event.id} {event.topic}")
            done += 1
        return done

    def _on_comment_created(self, event: dict) -> None:
        recipients = set(self._watchers.for_issue(event["issue_id"]))
        recipients |= {u.id for u in self._users.by_logins(event["mentions"])}
        recipients.discard(event["author_id"])
        author = self._users.by_id(event["author_id"])
        for user_id in sorted(recipients):
            self._notifications.insert(user_id, "comment", event["issue_id"],
                                       f"{author.login} commented on {event['issue']}", self._clock())
        # Commenting on an issue subscribes you to it.
        self._watchers.add(event["issue_id"], event["author_id"])

    def _on_status_changed(self, event: dict) -> None:
        recipients = set(self._watchers.for_issue(event["issue_id"]))
        if event["assignee_id"]:
            recipients.add(event["assignee_id"])
        recipients.discard(event["actor_id"])
        verb = "closed" if event["status"] == "closed" else "reopened"
        for user_id in sorted(recipients):
            self._notifications.insert(user_id, "status", event["issue_id"],
                                       f"{event['actor']} {verb} {event['issue']}", self._clock())

    _HANDLERS = {
        "comment.created": _on_comment_created,
        "issue.closed": _on_status_changed,
        "issue.reopened": _on_status_changed,
    }
