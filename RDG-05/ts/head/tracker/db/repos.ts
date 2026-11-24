// Repositories: the only code that writes SQL. Each returns plain objects with known fields.
import type { SQLInputValue } from "node:sqlite";
import type { Database, Row } from "./database.ts";

export interface User { id: number; login: string; name: string }
export interface Project { id: number; key: string; name: string; moderation: string | null }
export interface Issue {
  id: number;
  project_id: number;
  number: number;
  title: string;
  status: string;
  assignee_id: number | null;
  comment_count: number;
  updated_at: string;
}
export interface Comment { id: number; issue_id: number; author_id: number; body: string; state: string; created_at: string }
export interface OutboxEvent { id: number; topic: string; payload: string }

const toUser = (r: Row): User => ({ id: Number(r.id), login: String(r.login), name: String(r.name) });
const marks = (n: number) => Array.from({ length: n }, () => "?").join(", ");

export class UserRepo {
  private readonly db: Database;
  constructor(db: Database) { this.db = db; }

  byToken(token: string): User | null {
    const row = this.db.one("SELECT id, login, name FROM users WHERE token = ?", [token]);
    return row ? toUser(row) : null;
  }

  byId(userId: number): User | null {
    const row = this.db.one("SELECT id, login, name FROM users WHERE id = ?", [userId]);
    return row ? toUser(row) : null;
  }

  byIds(ids: number[]): User[] {
    if (ids.length === 0) return [];
    return this.db.all(`SELECT id, login, name FROM users WHERE id IN (${marks(ids.length)}) ORDER BY id`, ids).map(toUser);
  }

  byLogins(logins: string[]): User[] {
    if (logins.length === 0) return [];
    return this.db.all(`SELECT id, login, name FROM users WHERE login IN (${marks(logins.length)}) ORDER BY id`, logins).map(toUser);
  }
}

export class ProjectRepo {
  private readonly db: Database;
  constructor(db: Database) { this.db = db; }

  membership(key: string, userId: number): [Project, string] | null {
    const row = this.db.one(
      "SELECT p.id, p.key, p.name, p.moderation, m.role FROM projects p " +
        "JOIN memberships m ON m.project_id = p.id WHERE p.key = ? AND m.user_id = ?",
      [key, userId],
    );
    if (!row) return null;
    const project = { id: Number(row.id), key: String(row.key), name: String(row.name), moderation: row.moderation === null ? null : String(row.moderation) };
    return [project, String(row.role)];
  }
}

const ORDER: Record<string, "ASC" | "DESC"> = { asc: "ASC", desc: "DESC" };
const ISSUE_COLUMNS = "id, project_id, number, title, status, assignee_id, comment_count, updated_at";
const toIssue = (r: Row): Issue => ({
  id: Number(r.id),
  project_id: Number(r.project_id),
  number: Number(r.number),
  title: String(r.title),
  status: String(r.status),
  assignee_id: r.assignee_id === null ? null : Number(r.assignee_id),
  comment_count: Number(r.comment_count),
  updated_at: String(r.updated_at),
});

export class IssueRepo {
  private readonly db: Database;
  constructor(db: Database) { this.db = db; }

  getByNumber(projectId: number, number: number): Issue | null {
    const row = this.db.one(`SELECT ${ISSUE_COLUMNS} FROM issues WHERE project_id = ? AND number = ?`, [projectId, number]);
    return row ? toIssue(row) : null;
  }

  listPage(projectId: number, status: string, after: number | null, limit: number): Issue[] {
    return this.db
      .all(
        `SELECT ${ISSUE_COLUMNS} FROM issues WHERE project_id = ? AND status = ? AND number > ? ` + "ORDER BY number LIMIT ?",
        [projectId, status, after ?? 0, limit],
      )
      .map(toIssue);
  }

  bumpComments(issueId: number, now: string): void {
    this.db.execute("UPDATE issues SET comment_count = comment_count + 1, updated_at = ? WHERE id = ?", [now, issueId]);
  }

  setStatus(issueId: number, status: string, now: string): void {
    this.db.execute("UPDATE issues SET status = ?, updated_at = ? WHERE id = ?", [status, now, issueId]);
  }
}

export class LabelRepo {
  private readonly db: Database;
  constructor(db: Database) { this.db = db; }

  forIssue(issueId: number): string[] {
    return this.db.all("SELECT label FROM issue_labels WHERE issue_id = ? ORDER BY label", [issueId]).map((r) => String(r.label));
  }
}

const toComment = (r: Row): Comment => ({
  id: Number(r.id),
  issue_id: Number(r.issue_id),
  author_id: Number(r.author_id),
  body: String(r.body),
  state: String(r.state),
  created_at: String(r.created_at),
});

export class CommentRepo {
  private readonly db: Database;
  constructor(db: Database) { this.db = db; }

  insert(issueId: number, authorId: number, body: string, state: string, now: string): Comment {
    const id = this.db.insert(
      "INSERT INTO comments (issue_id, author_id, body, state, created_at) VALUES (?, ?, ?, ?, ?)",
      [issueId, authorId, body, state, now],
    );
    return { id, issue_id: issueId, author_id: authorId, body, state, created_at: now };
  }

  /** Comments by id (ids only grow, so this is creation order, without created_at ties). */
  listPage(issueId: number, includeHeld: boolean, afterId: number | null, limit: number, order = "asc"): Comment[] {
    const direction = ORDER[order]; // only ever "ASC" or "DESC"
    let where = "issue_id = ? AND (state = 'visible' OR ?)";
    const params: SQLInputValue[] = [issueId, includeHeld ? 1 : 0];
    if (afterId !== null) {
      where += direction === "ASC" ? " AND id > ?" : " AND id < ?";
      params.push(afterId);
    }
    return this.db
      .all(`SELECT id, issue_id, author_id, body, state, created_at FROM comments WHERE ${where} ` + `ORDER BY id ${direction} LIMIT ?`, [
        ...params,
        limit,
      ])
      .map(toComment);
  }
}

export class WatcherRepo {
  private readonly db: Database;
  constructor(db: Database) { this.db = db; }

  forIssue(issueId: number): number[] {
    return this.db.all("SELECT user_id FROM watchers WHERE issue_id = ? ORDER BY user_id", [issueId]).map((r) => Number(r.user_id));
  }

  add(issueId: number, userId: number): void {
    this.db.execute("INSERT OR IGNORE INTO watchers (issue_id, user_id) VALUES (?, ?)", [issueId, userId]);
  }
}

export class OutboxRepo {
  private readonly db: Database;
  constructor(db: Database) { this.db = db; }

  insert(topic: string, payload: string, now: string): number {
    return this.db.insert("INSERT INTO outbox (topic, payload, created_at) VALUES (?, ?, ?)", [topic, payload, now]);
  }

  pending(limit: number): OutboxEvent[] {
    return this.db
      .all("SELECT id, topic, payload FROM outbox WHERE processed_at IS NULL ORDER BY id LIMIT ?", [limit])
      .map((r) => ({ id: Number(r.id), topic: String(r.topic), payload: String(r.payload) }));
  }

  markProcessed(eventId: number, now: string): void {
    this.db.execute("UPDATE outbox SET processed_at = ? WHERE id = ?", [now, eventId]);
  }
}

export class NotificationRepo {
  private readonly db: Database;
  constructor(db: Database) { this.db = db; }

  insert(userId: number, kind: string, issueId: number, text: string, now: string): void {
    this.db.execute(
      "INSERT INTO notifications (user_id, kind, issue_id, text, created_at) VALUES (?, ?, ?, ?, ?)",
      [userId, kind, issueId, text, now],
    );
  }
}

export class IdempotencyRepo {
  private readonly db: Database;
  constructor(db: Database) { this.db = db; }

  get(userId: number, key: string): [number, unknown] | null {
    const row = this.db.one("SELECT status, body FROM idempotency_keys WHERE user_id = ? AND key = ?", [userId, key]);
    return row ? [Number(row.status), JSON.parse(String(row.body))] : null;
  }

  save(userId: number, key: string, status: number, body: unknown, now: string): void {
    this.db.execute(
      "INSERT OR REPLACE INTO idempotency_keys (user_id, key, status, body, created_at) VALUES (?, ?, ?, ?, ?)",
      [userId, key, status, JSON.stringify(body), now],
    );
  }
}
