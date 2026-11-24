// Demo data: two projects, five people, a handful of issues. Used by tests and by `serve --seed`.
import type { Database } from "./database.ts";

const USERS: [number, string, string, string][] = [
  [1, "alice", "Alice Moreau", "tok-alice"],
  [2, "bob", "Bob Okafor", "tok-bob"],
  [3, "carol", "Carol Lindqvist", "tok-carol"],
  [4, "dana", "Dana Whitfield", "tok-dana"],
  [5, "erin", "Erin Castillo", "tok-erin"],
];
const PROJECTS: [number, string, string, string | null][] = [[1, "WEB", "Website", null], [2, "OPS", "Operations", "links"]];
const MEMBERSHIPS: [number, number, string][] = [[1, 1, "maintainer"], [1, 2, "member"], [1, 3, "viewer"], [1, 4, "member"],
  [2, 1, "maintainer"], [2, 5, "member"]];
const ISSUES: [number, number, number, string, string, number, number | null, number][] = [
  [1, 1, 1, "Login page times out on slow networks", "open", 1, 2, 0],
  [2, 1, 2, "CSV export drops the last row", "open", 3, 4, 0],
  [3, 1, 3, "Dark mode for the settings page", "open", 3, null, 2],
  [4, 1, 4, "Typos on the pricing page", "closed", 2, 2, 0],
  [5, 1, 5, "Search ignores accented characters", "open", 4, null, 0],
  [6, 2, 1, "Rotate the TLS certificates before March", "open", 1, 5, 0],
];
const LABELS: [number, string][] = [[1, "auth"], [1, "bug"], [2, "bug"], [2, "export"], [3, "feature"], [3, "ui"], [5, "bug"], [5, "search"], [6, "ops"]];
const WATCHERS: [number, number][] = [[1, 1], [1, 2], [2, 1], [2, 3], [2, 4], [3, 1], [3, 3], [6, 1]];
const COMMENTS: [number, number, string, string][] = [
  [3, 3, "The toggle could live next to the language picker.", "2026-11-10T14:02:11Z"],
  [3, 1, "Agreed. Let's do it after the settings redesign lands.", "2026-11-11T09:40:57Z"],
];
const CREATED = "2026-11-02T10:00:00Z";

export function seed(db: Database): void {
  db.transaction(() => {
    for (const row of USERS) db.execute("INSERT INTO users (id, login, name, token) VALUES (?, ?, ?, ?)", row);
    for (const row of PROJECTS) db.execute("INSERT INTO projects (id, key, name, moderation) VALUES (?, ?, ?, ?)", row);
    for (const row of MEMBERSHIPS) db.execute("INSERT INTO memberships (project_id, user_id, role) VALUES (?, ?, ?)", row);
    for (const row of ISSUES) {
      db.execute(
        "INSERT INTO issues (id, project_id, number, title, status, author_id, assignee_id, comment_count, " +
          "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [...row, CREATED, CREATED],
      );
    }
    for (const row of LABELS) db.execute("INSERT INTO issue_labels (issue_id, label) VALUES (?, ?)", row);
    for (const row of WATCHERS) db.execute("INSERT INTO watchers (issue_id, user_id) VALUES (?, ?)", row);
    for (const [issueId, author, body, created] of COMMENTS) {
      db.execute("INSERT INTO comments (issue_id, author_id, body, state, created_at) VALUES (?, ?, ?, 'visible', ?)", [issueId, author, body, created]);
    }
  });
}
