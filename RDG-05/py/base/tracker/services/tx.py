"""@transactional: run a service method inside one database transaction."""

from __future__ import annotations

import functools


def transactional(method):
    """Everything the method does through the repositories commits together, or not at all.

    The service must have a `_db`. Calls nest: an inner @transactional method joins the outer
    transaction. Callbacks registered with db.after_commit run once the outermost one commits.
    """

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._db.transaction():
            return method(self, *args, **kwargs)

    return wrapper
