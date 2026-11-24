"""Comment endpoints."""

from __future__ import annotations

from ..web.http import Response
from ..web.routing import route
from .decorators import idempotent, requires_role


@route("POST", "/projects/{key}/issues/{number:int}/comments")
@requires_role("member")
@idempotent
def create_comment(req, ctx):
    comment = ctx.comments.add(req.project, req.params["number"], req.user, req.role, (req.json or {}).get("body"))
    # 202: stored, but held for a maintainer to approve.
    status = 201 if comment.state == "visible" else 202
    return Response(status, comment_json(comment, req.project.key, req.params["number"], req.user.login))


@route("GET", "/projects/{key}/issues/{number:int}/comments")
@requires_role("viewer")
def list_comments(req, ctx):
    comments = ctx.comments.list_for_issue(req.project, req.params["number"], req.role)
    authors = {u.id: u.login for u in ctx.users.by_ids(sorted({c.author_id for c in comments}))}
    return Response(200, {"items": [comment_json(c, req.project.key, req.params["number"], authors[c.author_id]) for c in comments]})


def comment_json(comment, project_key: str, number: int, author_login: str) -> dict:
    return {
        "id": comment.id,
        "issue": f"{project_key}-{number}",
        "author": author_login,
        "body": comment.body,
        "state": comment.state,
        "created_at": comment.created_at,
    }
