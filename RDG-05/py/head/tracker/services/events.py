"""Domain events, through a transactional outbox.

emit() writes the event to the outbox table in the caller's transaction, so an event exists if and
only if the change that caused it committed. Listeners hear that there is something new once the
transaction commits; they read the outbox themselves. Today the only listener is the notifier.
"""

from __future__ import annotations

import json
from collections.abc import Callable


class EventBus:
    def __init__(self, db, outbox, clock: Callable[[], str], log) -> None:
        self._db = db
        self._outbox = outbox
        self._clock = clock
        self._log = log
        self._listeners: list[Callable[[], None]] = []

    def subscribe(self, listener: Callable[[], None]) -> None:
        self._listeners.append(listener)

    def emit(self, topic: str, payload: dict) -> int:
        event_id = self._outbox.insert(topic, json.dumps(payload, sort_keys=True), self._clock())
        self._log.trace("events", f"emit {topic} outbox_id={event_id}")
        self._db.after_commit(self._notify)
        return event_id

    def _notify(self) -> None:
        for listener in self._listeners:
            listener()
