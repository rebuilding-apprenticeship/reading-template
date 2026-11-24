"""Repositories: the only code that writes SQL. Each returns plain dataclasses, never rows."""

from __future__ import annotations

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    id: int
    login: str
    name: str


@dataclass(frozen=True)
class Project:
    id: int
    key: str
    name: str
    moderation: str | None


@dataclass(frozen=True)
class Issue:
    id: int
    project_id: int
    number: int
    title: str
    status: str
    assignee_id: int | None
    comment_count: int
    updated_at: str


@dataclass(frozen=True)
class Comment:
    id: int
    issue_id: int
    author_id: int
    body: str
    state: str
    created_at: str


@dataclass(frozen=True)
class OutboxEvent:
    id: int
    topic: str
    payload: str


class UserRepo:
    def __init__(self, db) -> None:
        self._db = db

    def by_token(self, token: str) -> User | None:
        row = self._db.one("SELECT id, login, name FROM users WHERE token = ?", (token,))
        return User(*row) if row else None

    def by_id(self, user_id: int) -> User | None:
        row = self._db.one("SELECT id, login, name FROM users WHERE id = ?", (user_id,))
        return User(*row) if row else None

    def by_ids(self, ids: list[int]) -> list[User]:
        if not ids:
            return []
        marks = ", ".join("?" for _ in ids)
        rows = self._db.all(f"SELECT id, login, name FROM users WHERE id IN ({marks}) ORDER BY id", tuple(ids))
        return [User(*r) for r in rows]

    def by_logins(self, logins: list[str]) -> list[User]:
        if not logins:
            return []
        marks = ", ".join("?" for _ in logins)
        rows = self._db.all(f"SELECT id, login, name FROM users WHERE login IN ({marks}) ORDER BY id", tuple(logins))
        return [User(*r) for r in rows]


class ProjectRepo:
    def __init__(self, db) -> None:
        self._db = db

    def membership(self, key: str, user_id: int) -> tuple[Project, str] | None:
        row = self._db.one(
            "SELECT p.id, p.key, p.name, p.moderation, m.role FROM projects p "
            "JOIN memberships m ON m.project_id = p.id WHERE p.key = ? AND m.user_id = ?",
            (key, user_id),
        )
        return (Project(*row[:4]), row[4]) if row else None


_ORDER = {"asc": "ASC", "desc": "DESC"}
_ISSUE_COLUMNS = "id, project_id, number, title, status, assignee_id, comment_count, updated_at"


class IssueRepo:
    def __init__(self, db) -> None:
        self._db = db

    def get_by_number(self, project_id: int, number: int) -> Issue | None:
        row = self._db.one(f"SELECT {_ISSUE_COLUMNS} FROM issues WHERE project_id = ? AND number = ?", (project_id, number))
        return Issue(*row) if row else None

    def list_page(self, project_id: int, status: str, after: int | None, limit: int) -> list[Issue]:
        rows = self._db.all(
            f"SELECT {_ISSUE_COLUMNS} FROM issues WHERE project_id = ? AND status = ? AND number > ? "
            "ORDER BY number LIMIT ?",
            (project_id, status, after or 0, limit),
        )
        return [Issue(*r) for r in rows]

    def bump_comments(self, issue_id: int, now: str) -> None:
        self._db.execute("UPDATE issues SET comment_count = comment_count + 1, updated_at = ? WHERE id = ?", (now, issue_id))

    def set_status(self, issue_id: int, status: str, now: str) -> None:
        self._db.execute("UPDATE issues SET status = ?, updated_at = ? WHERE id = ?", (status, now, issue_id))


class LabelRepo:
    def __init__(self, db) -> None:
        self._db = db

    def for_issue(self, issue_id: int) -> list[str]:
        return [r[0] for r in self._db.all("SELECT label FROM issue_labels WHERE issue_id = ? ORDER BY label", (issue_id,))]


class CommentRepo:
    def __init__(self, db) -> None:
        self._db = db

    def insert(self, issue_id: int, author_id: int, body: str, state: str, now: str) -> Comment:
        comment_id = self._db.insert(
            "INSERT INTO comments (issue_id, author_id, body, state, created_at) VALUES (?, ?, ?, ?, ?)",
            (issue_id, author_id, body, state, now),
        )
        return Comment(comment_id, issue_id, author_id, body, state, now)

    def list_page(self, issue_id: int, include_held: bool, after_id: int | None, limit: int,
                  order: str = "asc") -> list[Comment]:
        """Comments by id (ids only grow, so this is creation order, without created_at ties)."""
        direction = _ORDER[order]  # only ever "ASC" or "DESC"
        where = "issue_id = ? AND (state = 'visible' OR ?)"
        params: list[object] = [issue_id, 1 if include_held else 0]
        if after_id is not None:
            where += " AND id > ?" if direction == "ASC" else " AND id < ?"
            params.append(after_id)
        rows = self._db.all(
            f"SELECT id, issue_id, author_id, body, state, created_at FROM comments WHERE {where} "
            f"ORDER BY id {direction} LIMIT ?",
            (*params, limit),
        )
        return [Comment(*r) for r in rows]


class WatcherRepo:
    def __init__(self, db) -> None:
        self._db = db

    def for_issue(self, issue_id: int) -> list[int]:
        return [r[0] for r in self._db.all("SELECT user_id FROM watchers WHERE issue_id = ? ORDER BY user_id", (issue_id,))]

    def add(self, issue_id: int, user_id: int) -> None:
        self._db.execute("INSERT OR IGNORE INTO watchers (issue_id, user_id) VALUES (?, ?)", (issue_id, user_id))


class OutboxRepo:
    def __init__(self, db) -> None:
        self._db = db

    def insert(self, topic: str, payload: str, now: str) -> int:
        return self._db.insert("INSERT INTO outbox (topic, payload, created_at) VALUES (?, ?, ?)", (topic, payload, now))

    def pending(self, limit: int) -> list[OutboxEvent]:
        rows = self._db.all("SELECT id, topic, payload FROM outbox WHERE processed_at IS NULL ORDER BY id LIMIT ?", (limit,))
        return [OutboxEvent(*r) for r in rows]

    def mark_processed(self, event_id: int, now: str) -> None:
        self._db.execute("UPDATE outbox SET processed_at = ? WHERE id = ?", (now, event_id))


class NotificationRepo:
    def __init__(self, db) -> None:
        self._db = db

    def insert(self, user_id: int, kind: str, issue_id: int, text: str, now: str) -> None:
        self._db.execute(
            "INSERT INTO notifications (user_id, kind, issue_id, text, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, kind, issue_id, text, now),
        )


class IdempotencyRepo:
    def __init__(self, db) -> None:
        self._db = db

    def get(self, user_id: int, key: str) -> tuple[int, object] | None:
        row = self._db.one("SELECT status, body FROM idempotency_keys WHERE user_id = ? AND key = ?", (user_id, key))
        return (row[0], json.loads(row[1])) if row else None

    def save(self, user_id: int, key: str, status: int, body: object, now: str) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO idempotency_keys (user_id, key, status, body, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, key, status, json.dumps(body), now),
        )
