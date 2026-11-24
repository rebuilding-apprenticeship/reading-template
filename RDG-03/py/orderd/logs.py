"""logfmt logging: one line per event, tracebacks on the lines after."""

from __future__ import annotations

import datetime
import traceback
from typing import Callable

from .clock import Clock

LEVELS = {"debug": 10, "info": 20, "warn": 30, "error": 40}


def _fmt(value: object) -> str:
    text = str(value)
    if text == "" or any(c in text for c in ' ="'):
        return '"' + text.replace('"', '\\"') + '"'
    return text


class Logger:
    def __init__(self, host: str, comp: str, clock: Clock, sink: Callable[[str], None], level: str = "info") -> None:
        self.host = host
        self.comp = comp
        self._clock = clock
        self._sink = sink
        self._min = LEVELS[level]

    def child(self, comp: str) -> "Logger":
        out = Logger(self.host, comp, self._clock, self._sink)
        out._min = self._min
        return out

    def _emit(self, level: str, msg: str, fields: dict, exc: BaseException | None = None) -> None:
        if LEVELS[level] < self._min:
            return
        ts = datetime.datetime.fromtimestamp(self._clock.now(), datetime.timezone.utc)
        stamp = ts.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ts.microsecond // 1000:03d}Z"
        parts = [stamp, f"level={level}", f"host={self.host}", f"comp={self.comp}", f"msg={_fmt(msg)}"]
        parts += [f"{k}={_fmt(v)}" for k, v in fields.items()]
        line = " ".join(parts)
        if exc is not None:
            line += "\n" + "".join(traceback.format_exception(exc)).rstrip("\n")
        self._sink(line)

    def debug(self, msg: str, **fields) -> None:
        self._emit("debug", msg, fields)

    def info(self, msg: str, **fields) -> None:
        self._emit("info", msg, fields)

    def warn(self, msg: str, **fields) -> None:
        self._emit("warn", msg, fields)

    def error(self, msg: str, **fields) -> None:
        self._emit("error", msg, fields)

    def exception(self, msg: str, exc: BaseException, **fields) -> None:
        self._emit("error", msg, fields, exc)
