"""Decorators handlers stack under @route."""

from __future__ import annotations

import functools

from ..web.http import HttpError, Response

ROLE_RANK = {"viewer": 1, "member": 2, "maintainer": 3}


def requires_role(minimum: str):
    """Load the project named by the {key} path parameter and the caller's role in it.

    Someone who isn't a member gets 404, not 403, so private project keys don't leak.
    Sets req.project and req.role for the handler.
    """

    def decorate(handler):
        @functools.wraps(handler)
        def wrapper(req, ctx):
            found = ctx.projects.membership(req.params["key"], req.user.id)
            if found is None:
                raise HttpError(404, "no such project")
            project, role = found
            if ROLE_RANK[role] < ROLE_RANK[minimum]:
                raise HttpError(403, f"this needs the {minimum} role; you are a {role}")
            req.project, req.role = project, role
            ctx.log.trace("decorator", f"requires_role({minimum}) ok: {req.user.login} is {role} in {project.key}")
            return handler(req, ctx)

        return wrapper

    return decorate


def idempotent(handler):
    """Make a POST safe to retry: a repeated Idempotency-Key (per user) gets the first response again.

    Without the header the handler just runs. Only responses below 500 are remembered.
    """

    @functools.wraps(handler)
    def wrapper(req, ctx):
        key = req.header("idempotency-key")
        if not key:
            return handler(req, ctx)
        stored = ctx.idempotency.get(req.user.id, key)
        if stored is not None:
            status, body = stored
            ctx.log.trace("decorator", f"idempotent: replaying key={key}")
            return Response(status, body, {"Idempotent-Replay": "true"})
        resp = handler(req, ctx)
        if resp.status < 500:
            # Saved once the response has gone out, so this write never delays the client.
            req.after_response(lambda: ctx.idempotency.save(req.user.id, key, resp.status, resp.body, ctx.now()))
        return resp

    return wrapper
