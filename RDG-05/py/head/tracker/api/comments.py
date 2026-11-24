"""Comment endpoints."""

from __future__ import annotations

from ..pagination import BadPageToken, decode_page_token
from ..web.http import HttpError, Response
from ..web.routing import route
from .decorators import idempotent, requires_role

DEFAULT_PAGE_SIZE = 50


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
    """One page of comments, oldest first by default.

    Query: limit (default 50), order (asc or desc), page_token (from the previous page's "next").
    """
    limit = int(req.query.get("limit", DEFAULT_PAGE_SIZE))
    try:
        after = decode_page_token(req.query["page_token"]) if "page_token" in req.query else None
    except BadPageToken:
        raise HttpError(400, "invalid page_token") from None
    comments, next_token = ctx.comments.list_page(
        req.project, req.params["number"], req.role, after=after, limit=limit, order=req.query.get("order", "asc")
    )
    authors = {u.id: u.login for u in ctx.users.by_ids(sorted({c.author_id for c in comments}))}
    return Response(200, {
        "items": [comment_json(c, req.project.key, req.params["number"], authors[c.author_id]) for c in comments],
        "next": next_token,
    })


def comment_json(comment, project_key: str, number: int, author_login: str) -> dict:
    return {
        "id": comment.id,
        "issue": f"{project_key}-{number}",
        "author": author_login,
        "body": comment.body,
        "state": comment.state,
        "created_at": comment.created_at,
    }
