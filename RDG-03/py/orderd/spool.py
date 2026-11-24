"""A durable, local job queue.

Every change is appended to <data_dir>/spool.jsonl as one JSON record per line,
and restore() replays the file at startup, so queued jobs survive a restart.

A received job is hidden from other receivers for ``visibility_timeout`` seconds.
If it isn't acked by then, it is handed out again: delivery is at-least-once.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from .clock import Clock
from .logs import Logger

POLL_S = 0.25


@dataclass
class Job:
    id: str
    order_id: str
    visible_at: float = 0.0
    receives: int = 0


class Spool:
    def __init__(self, path: Path, clock: Clock, log: Logger, *, visibility_timeout: float, block_bytes: int, flush_s: float) -> None:
        self._path = path
        self._clock = clock
        self._log = log
        self._visibility = visibility_timeout
        self._block = block_bytes
        self._flush_s = flush_s
        self._jobs: dict[str, Job] = {}
        self._seq = 0
        self._buf = bytearray()
        self._fd: int | None = None
        self.closed = False

    def __len__(self) -> int:
        return len(self._jobs)

    def restore(self) -> int:
        """Rebuild the queue from the spool file. Returns the number of pending jobs."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if self._path.exists():
            with self._path.open("rb") as fh:
                for raw in fh:
                    rec = json.loads(raw)
                    if rec["op"] == "put":
                        self._jobs[rec["id"]] = Job(rec["id"], rec["order"])
                        self._seq = max(self._seq, int(rec["id"].split("-")[1]))
                    elif rec["op"] == "ack":
                        self._jobs.pop(rec["id"], None)
        self._fd = os.open(self._path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        self._log.info("spool restored", jobs=len(self._jobs), bytes=self._path.stat().st_size)
        return len(self._jobs)

    def put(self, order_id: str) -> Job:
        self._seq += 1
        job = Job(f"j-{self._seq}", order_id)
        self._jobs[job.id] = job
        self._append({"op": "put", "id": job.id, "order": order_id, "at": round(self._clock.now(), 3)})
        return job

    async def receive(self) -> Job | None:
        """Wait for a visible job and lease it. Returns None once the spool is closed."""
        while not self.closed:
            now = self._clock.monotonic()
            for job in self._jobs.values():
                if job.visible_at <= now:
                    job.visible_at = now + self._visibility
                    job.receives += 1
                    return job
            await self._clock.sleep(POLL_S)
        return None

    def ack(self, job: Job) -> bool:
        """Remove a finished job. False if it was already gone."""
        if self._jobs.pop(job.id, None) is None:
            return False
        self._append({"op": "ack", "id": job.id})
        return True

    def _append(self, record: dict) -> None:
        self._buf += (json.dumps(record, separators=(",", ":")) + "\n").encode()
        # Write whole blocks only: one write per block keeps the disk happy under load.
        while len(self._buf) >= self._block:
            os.write(self._fd, self._buf[: self._block])
            del self._buf[: self._block]

    def flush(self) -> None:
        if self._buf and self._fd is not None:
            os.write(self._fd, self._buf)
            self._buf.clear()

    async def flush_loop(self) -> None:
        while True:
            await self._clock.sleep(self._flush_s)
            self.flush()

    def close(self) -> None:
        self.closed = True
        self.flush()
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
