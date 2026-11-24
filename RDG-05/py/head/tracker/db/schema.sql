-- tracker schema. Times are ISO-8601 UTC strings.

CREATE TABLE IF NOT EXISTS users (
  id     INTEGER PRIMARY KEY,
  login  TEXT NOT NULL UNIQUE,
  name   TEXT NOT NULL,
  token  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS projects (
  id          INTEGER PRIMARY KEY,
  key         TEXT NOT NULL UNIQUE,
  name        TEXT NOT NULL,
  moderation  TEXT              -- NULL: use the TRACKER_MODERATION setting
);

CREATE TABLE IF NOT EXISTS memberships (
  project_id  INTEGER NOT NULL REFERENCES projects(id),
  user_id     INTEGER NOT NULL REFERENCES users(id),
  role        TEXT NOT NULL CHECK (role IN ('viewer', 'member', 'maintainer')),
  PRIMARY KEY (project_id, user_id)
);

CREATE TABLE IF NOT EXISTS issues (
  id             INTEGER PRIMARY KEY,
  project_id     INTEGER NOT NULL REFERENCES projects(id),
  number         INTEGER NOT NULL,
  title          TEXT NOT NULL,
  status         TEXT NOT NULL DEFAULT 'open',
  author_id      INTEGER NOT NULL REFERENCES users(id),
  assignee_id    INTEGER REFERENCES users(id),
  comment_count  INTEGER NOT NULL DEFAULT 0,
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL,
  UNIQUE (project_id, number)
);

CREATE TABLE IF NOT EXISTS issue_labels (
  issue_id  INTEGER NOT NULL REFERENCES issues(id),
  label     TEXT NOT NULL,
  PRIMARY KEY (issue_id, label)
);

CREATE TABLE IF NOT EXISTS watchers (
  issue_id  INTEGER NOT NULL REFERENCES issues(id),
  user_id   INTEGER NOT NULL REFERENCES users(id),
  PRIMARY KEY (issue_id, user_id)
);

CREATE TABLE IF NOT EXISTS comments (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  issue_id    INTEGER NOT NULL REFERENCES issues(id),
  author_id   INTEGER NOT NULL REFERENCES users(id),
  body        TEXT NOT NULL,
  state       TEXT NOT NULL CHECK (state IN ('visible', 'held')),
  created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS outbox (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  topic         TEXT NOT NULL,
  payload       TEXT NOT NULL,
  created_at    TEXT NOT NULL,
  processed_at  TEXT
);

CREATE TABLE IF NOT EXISTS notifications (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  kind        TEXT NOT NULL,
  issue_id    INTEGER NOT NULL REFERENCES issues(id),
  text        TEXT NOT NULL,
  created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS idempotency_keys (
  user_id     INTEGER NOT NULL,
  key         TEXT NOT NULL,
  status      INTEGER NOT NULL,
  body        TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  PRIMARY KEY (user_id, key)
);
