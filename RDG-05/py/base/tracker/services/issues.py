"""Issues: listing and status changes."""

from __future__ import annotations

from collections.abc import Callable

from ..db.repos import Issue, IssueRepo, LabelRepo, Project, User, UserRepo
from .errors import Invalid, NotFound
from .events import EventBus
from .tx import transactional

STATUSES = ("open", "closed")


class IssueService:
    def __init__(self, db, issues: IssueRepo, labels: LabelRepo, users: UserRepo, events: EventBus,
                 clock: Callable[[], str], log) -> None:
        self._db = db
        self._issues = issues
        self._labels = labels
        self._users = users
        self._events = events
        self._clock = clock
        self._log = log

    def list(self, project: Project, status: str, after: int | None, limit: int) -> tuple[list[dict], int | None]:
        """One page of issues by number, and the cursor for the next page (None on the last page)."""
        if status not in STATUSES:
            raise Invalid(f"status must be one of {', '.join(STATUSES)}")
        rows = self._issues.list_page(project.id, status, after, limit + 1)
        has_more = len(rows) > limit
        rows = rows[:limit]
        items = []
        for issue in rows:
            assignee = self._users.by_id(issue.assignee_id) if issue.assignee_id else None
            items.append(issue_json(project, issue, self._labels.for_issue(issue.id), assignee))
        next_cursor = rows[-1].number if has_more else None
        self._log.trace("service", f"list {project.key} status={status} -> {len(items)} issues, next={next_cursor}")
        return items, next_cursor

    @transactional
    def set_status(self, project: Project, number: int, actor: User, status: object) -> dict:
        if status not in STATUSES:
            raise Invalid(f"status must be one of {', '.join(STATUSES)}")
        issue = self._issues.get_by_number(project.id, number)
        if issue is None:
            raise NotFound(f"no issue {project.key}-{number}")
        if issue.status != status:
            now = self._clock()
            self._issues.set_status(issue.id, status, now)
            issue = self._issues.get_by_number(project.id, number)
            self._log.trace("service", f"{project.key}-{number} -> {status}")
            self._events.emit(f"issue.{'closed' if status == 'closed' else 'reopened'}", {
                "issue_id": issue.id,
                "issue": f"{project.key}-{issue.number}",
                "actor_id": actor.id,
                "actor": actor.login,
                "assignee_id": issue.assignee_id,
                "status": status,
            })
        assignee = self._users.by_id(issue.assignee_id) if issue.assignee_id else None
        return issue_json(project, issue, self._labels.for_issue(issue.id), assignee)


def issue_json(project: Project, issue: Issue, labels: list[str], assignee: User | None) -> dict:
    return {
        "key": f"{project.key}-{issue.number}",
        "number": issue.number,
        "title": issue.title,
        "status": issue.status,
        "labels": labels,
        "assignee": assignee.login if assignee else None,
        "comments": issue.comment_count,
        "updated_at": issue.updated_at,
    }
