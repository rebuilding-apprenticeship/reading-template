"""Demo data: two projects, five people, a handful of issues. Used by tests and by `serve --seed`."""

from __future__ import annotations

USERS = [  # id, login, name, token
    (1, "alice", "Alice Moreau", "tok-alice"),
    (2, "bob", "Bob Okafor", "tok-bob"),
    (3, "carol", "Carol Lindqvist", "tok-carol"),
    (4, "dana", "Dana Whitfield", "tok-dana"),
    (5, "erin", "Erin Castillo", "tok-erin"),
]
PROJECTS = [(1, "WEB", "Website", None), (2, "OPS", "Operations", "links")]
MEMBERSHIPS = [(1, 1, "maintainer"), (1, 2, "member"), (1, 3, "viewer"), (1, 4, "member"),
               (2, 1, "maintainer"), (2, 5, "member")]
ISSUES = [  # id, project, number, title, status, author, assignee, comments
    (1, 1, 1, "Login page times out on slow networks", "open", 1, 2, 0),
    (2, 1, 2, "CSV export drops the last row", "open", 3, 4, 0),
    (3, 1, 3, "Dark mode for the settings page", "open", 3, None, 2),
    (4, 1, 4, "Typos on the pricing page", "closed", 2, 2, 0),
    (5, 1, 5, "Search ignores accented characters", "open", 4, None, 0),
    (6, 2, 1, "Rotate the TLS certificates before March", "open", 1, 5, 0),
]
LABELS = [(1, "auth"), (1, "bug"), (2, "bug"), (2, "export"), (3, "feature"), (3, "ui"), (5, "bug"), (5, "search"), (6, "ops")]
WATCHERS = [(1, 1), (1, 2), (2, 1), (2, 3), (2, 4), (3, 1), (3, 3), (6, 1)]
COMMENTS = [  # issue, author, body, created
    (3, 3, "The toggle could live next to the language picker.", "2026-11-10T14:02:11Z"),
    (3, 1, "Agreed. Let's do it after the settings redesign lands.", "2026-11-11T09:40:57Z"),
]
CREATED = "2026-11-02T10:00:00Z"


def seed(db) -> None:
    with db.transaction():
        for row in USERS:
            db.execute("INSERT INTO users (id, login, name, token) VALUES (?, ?, ?, ?)", row)
        for row in PROJECTS:
            db.execute("INSERT INTO projects (id, key, name, moderation) VALUES (?, ?, ?, ?)", row)
        for row in MEMBERSHIPS:
            db.execute("INSERT INTO memberships (project_id, user_id, role) VALUES (?, ?, ?)", row)
        for row in ISSUES:
            db.execute(
                "INSERT INTO issues (id, project_id, number, title, status, author_id, assignee_id, comment_count, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (*row, CREATED, CREATED),
            )
        for row in LABELS:
            db.execute("INSERT INTO issue_labels (issue_id, label) VALUES (?, ?)", row)
        for row in WATCHERS:
            db.execute("INSERT INTO watchers (issue_id, user_id) VALUES (?, ?)", row)
        for issue_id, author, body, created in COMMENTS:
            db.execute(
                "INSERT INTO comments (issue_id, author_id, body, state, created_at) VALUES (?, ?, ?, 'visible', ?)",
                (issue_id, author, body, created),
            )
