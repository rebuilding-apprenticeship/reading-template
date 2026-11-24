"""The route table. Handlers register themselves with @route when their module is imported
(app.py imports tracker.api, which imports every handler module)."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .http import HttpError, Request, Response

_PARAM = re.compile(r"\{(\w+)(?::(int))?\}")


@dataclass(frozen=True)
class Route:
    method: str
    pattern: str
    regex: re.Pattern[str]
    ints: frozenset[str]
    handler: Callable[[Request, Any], Response]

    def match(self, path: str) -> dict[str, Any] | None:
        m = self.regex.fullmatch(path)
        if m is None:
            return None
        return {k: int(v) if k in self.ints else v for k, v in m.groupdict().items()}


ROUTES: list[Route] = []


def route(method: str, pattern: str):
    """Register the decorated handler for METHOD and a path pattern like /projects/{key}/issues/{number:int}."""

    def register(handler: Callable[[Request, Any], Response]):
        ROUTES.append(_compile(method, pattern, handler))
        return handler

    return register


def _compile(method: str, pattern: str, handler) -> Route:
    ints, parts, pos = set(), [], 0
    for m in _PARAM.finditer(pattern):
        parts.append(re.escape(pattern[pos : m.start()]))
        name, kind = m.group(1), m.group(2)
        if kind == "int":
            ints.add(name)
            parts.append(rf"(?P<{name}>\d+)")
        else:
            parts.append(rf"(?P<{name}>[^/]+)")
        pos = m.end()
    parts.append(re.escape(pattern[pos:]))
    return Route(method, pattern, re.compile("".join(parts)), frozenset(ints), handler)


class Router:
    def __init__(self, routes: list[Route]) -> None:
        self._routes = list(routes)

    def dispatch(self, req: Request, ctx: Any) -> Response:
        allowed = []
        for r in self._routes:
            params = r.match(req.path)
            if params is None:
                continue
            if r.method != req.method:
                allowed.append(r.method)
                continue
            req.params = params
            ctx.log.trace("router", f"{r.method} {r.pattern} -> {r.handler.__module__}.{r.handler.__name__}")
            return r.handler(req, ctx)
        if allowed:
            raise HttpError(405, f"method not allowed (try {', '.join(sorted(allowed))})")
        raise HttpError(404, "no such route")
