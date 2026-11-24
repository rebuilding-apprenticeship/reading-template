"""Comments on issues."""

from __future__ import annotations

import re
from collections.abc import Callable

from ..config import Settings
from ..db.repos import Comment, CommentRepo, IssueRepo, Project, User
from ..pagination import encode_page_token
from .errors import Invalid, NotFound
from .events import EventBus
from .tx import transactional

MENTION = re.compile(r"(?<![\w@])@([a-z][a-z0-9-]{1,30})", re.I)
LINK = re.compile(r"\bhttps?://", re.I)
ORDERS = ("asc", "desc")


class CommentService:
    def __init__(self, db, issues: IssueRepo, comments: CommentRepo, events: EventBus,
                 settings: Settings, clock: Callable[[], str], log) -> None:
        self._db = db
        self._issues = issues
        self._comments = comments
        self._events = events
        self._settings = settings
        self._clock = clock
        self._log = log

    @transactional
    def add(self, project: Project, number: int, author: User, role: str, body: object) -> Comment:
        text = body.strip() if isinstance(body, str) else ""
        if not text:
            raise Invalid("body is required")
        if len(text) > self._settings.max_comment_length:
            raise Invalid(f"body is longer than {self._settings.max_comment_length} characters")
        issue = self._issues.get_by_number(project.id, number)
        if issue is None:
            raise NotFound(f"no issue {project.key}-{number}")

        state = self._moderation_state(project, role, text)
        now = self._clock()
        comment = self._comments.insert(issue.id, author.id, text, state, now)
        self._log.trace("service", f"comment {comment.id} on {project.key}-{number} state={state}")
        if state == "visible":
            self._issues.bump_comments(issue.id, now)
            self._events.emit("comment.created", {
                "comment_id": comment.id,
                "issue_id": issue.id,
                "issue": f"{project.key}-{issue.number}",
                "author_id": author.id,
                "mentions": sorted({m.lower() for m in MENTION.findall(text)}),
            })
        return comment

    def list_page(self, project: Project, number: int, role: str, after: int | None, limit: int,
                  order: str = "asc") -> tuple[list[Comment], str | None]:
        """One page of comments, and the token for the next page (None on the last page)."""
        if order not in ORDERS:
            raise Invalid(f"order must be one of {', '.join(ORDERS)}")
        issue = self._issues.get_by_number(project.id, number)
        if issue is None:
            raise NotFound(f"no issue {project.key}-{number}")
        # Fetch one extra row: if it's there, there is another page.
        rows = self._comments.list_page(issue.id, include_held=role == "maintainer", after_id=after,
                                        limit=limit + 1, order=order)
        has_more = len(rows) > limit
        next_token = encode_page_token(rows[-1].id) if has_more else None
        return rows[:limit], next_token

    def _moderation_state(self, project: Project, role: str, text: str) -> str:
        mode = project.moderation or self._settings.moderation
        if mode == "links" and role != "maintainer" and LINK.search(text):
            return "held"
        return "visible"
