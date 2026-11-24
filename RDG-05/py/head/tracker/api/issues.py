"""Issue endpoints."""

from __future__ import annotations

from ..web.http import HttpError, Response
from ..web.routing import route
from .decorators import requires_role

DEFAULT_PAGE = 25
MAX_PAGE = 100


@route("GET", "/projects/{key}/issues")
@requires_role("viewer")
def list_issues(req, ctx):
    try:
        limit = min(max(int(req.query.get("limit", DEFAULT_PAGE)), 1), MAX_PAGE)
        after = int(req.query["cursor"]) if "cursor" in req.query else None
    except ValueError:
        raise HttpError(400, "limit and cursor must be integers") from None
    items, next_cursor = ctx.issues.list(req.project, req.query.get("status", "open"), after, limit)
    return Response(200, {"items": items, "next_cursor": next_cursor})


@route("PATCH", "/projects/{key}/issues/{number:int}")
@requires_role("member")
def update_issue(req, ctx):
    body = req.json or {}
    if set(body) - {"status"}:
        raise HttpError(422, "only status can be changed here")
    return Response(200, ctx.issues.set_status(req.project, req.params["number"], req.user, body.get("status")))
