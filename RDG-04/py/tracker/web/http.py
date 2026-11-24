"""Request and response objects, and the error type handlers raise to send an error response."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Request:
    method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]  # names lower-cased
    body: bytes = b""
    id: str = ""
    params: dict[str, Any] = field(default_factory=dict)  # from the route pattern
    json: dict[str, Any] | None = None  # set by the json_body middleware
    user: Any = None  # set by the auth middleware
    project: Any = None  # set by @requires_role
    role: str | None = None  # set by @requires_role
    _after: list[Callable[[], None]] = field(default_factory=list)

    def header(self, name: str, default: str | None = None) -> str | None:
        return self.headers.get(name.lower(), default)

    def after_response(self, fn: Callable[[], None]) -> None:
        """Run fn once the response has been written to the client (see server.py)."""
        self._after.append(fn)


@dataclass
class Response:
    status: int
    body: Any = None
    headers: dict[str, str] = field(default_factory=dict)

    def encode(self) -> bytes:
        return b"" if self.body is None else json.dumps(self.body).encode()


class HttpError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
