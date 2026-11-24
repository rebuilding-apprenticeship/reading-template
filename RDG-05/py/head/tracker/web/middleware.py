"""Middleware. Each factory takes the next handler and returns a handler; app.py chains them in the
order given by settings.middleware, the first name being the outermost."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from typing import Any

from ..services.errors import ServiceError
from .http import HttpError, Request, Response

Handler = Callable[[Request], Response]

# token -> user. Tokens are long-lived, so one database lookup per token per process is plenty.
_TOKEN_CACHE: dict[str, Any] = {}


def request_id(next_: Handler, ctx: Any) -> Handler:
    def handle(req: Request) -> Response:
        req.id = req.header("x-request-id") or uuid.uuid4().hex[:12]
        ctx.log.trace("middleware", f"request_id {req.id}")
        resp = next_(req)
        resp.headers["X-Request-Id"] = req.id
        return resp

    return handle


def errors(next_: Handler, ctx: Any) -> Handler:
    def handle(req: Request) -> Response:
        ctx.log.trace("middleware", "errors")
        try:
            return next_(req)
        except HttpError as exc:
            return Response(exc.status, {"error": exc.message})
        except ServiceError as exc:
            return Response(exc.status, {"error": str(exc)})
        except Exception:
            ctx.log.exception("request failed", req=req.id, method=req.method, path=req.path)
            return Response(500, {"error": "internal error"})

    return handle


def auth(next_: Handler, ctx: Any) -> Handler:
    def handle(req: Request) -> Response:
        scheme, _, token = (req.header("authorization") or "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise HttpError(401, "missing bearer token")
        user = _TOKEN_CACHE.get(token)
        if user is None:
            user = ctx.users.by_token(token)
            if user is None:
                raise HttpError(401, "invalid token")
            _TOKEN_CACHE[token] = user
        req.user = user
        ctx.log.trace("middleware", f"auth user={user.login}")
        return next_(req)

    return handle


def json_body(next_: Handler, ctx: Any) -> Handler:
    def handle(req: Request) -> Response:
        if req.method in ("POST", "PUT", "PATCH"):
            ctype = (req.header("content-type") or "").split(";")[0].strip().lower()
            if ctype == "application/json":
                try:
                    req.json = json.loads(req.body or b"{}")
                except ValueError:
                    raise HttpError(400, "body is not valid JSON") from None
                if not isinstance(req.json, dict):
                    raise HttpError(400, "body must be a JSON object")
            else:
                req.json = {}
            ctx.log.trace("middleware", f"json_body keys={sorted(req.json)}")
        return next_(req)

    return handle


REGISTRY: dict[str, Callable[[Handler, Any], Handler]] = {
    "request_id": request_id,
    "errors": errors,
    "auth": auth,
    "json_body": json_body,
}


def chain(names: tuple[str, ...], endpoint: Handler, ctx: Any) -> Handler:
    """Wrap endpoint in the named middleware. The first name ends up outermost."""
    handler = endpoint
    for name in reversed(names):
        try:
            factory = REGISTRY[name]
        except KeyError:
            raise ValueError(f"unknown middleware {name!r} in TRACKER_MIDDLEWARE") from None
        handler = factory(handler, ctx)
    return handler
