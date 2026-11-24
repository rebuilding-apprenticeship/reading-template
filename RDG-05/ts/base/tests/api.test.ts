// End-to-end tests: real HTTP against a real (temporary) SQLite database.
import assert from "node:assert/strict";
import { afterEach, beforeEach, it } from "node:test";
import { type Client, makeClient, sleep, stopAll } from "./helpers.ts";

let client: Client;
beforeEach(async () => {
  client = await makeClient();
});
afterEach(stopAll);

it("comment is created, and watchers and mentions are notified", async () => {
  const { status, body } = await client.request("POST", "/projects/WEB/issues/3/comments", "tok-bob", { body: "Looks fine to me, @dana?" });
  assert.equal(status, 201);
  assert.equal(body.author, "bob");
  assert.equal(body.state, "visible");
  assert.equal(body.issue, "WEB-3");
  await client.drain();
  const notified = client.rows("SELECT u.login FROM notifications n JOIN users u ON u.id = n.user_id ORDER BY u.login");
  assert.deepEqual(notified, [["alice"], ["carol"], ["dana"]]);
  assert.ok(client.rows("SELECT u.login FROM watchers w JOIN users u ON u.id = w.user_id WHERE w.issue_id = 3").some((r) => r[0] === "bob"));
  assert.deepEqual(client.rows("SELECT comment_count FROM issues WHERE id = 3"), [[3]]);
});

it("empty comment is rejected", async () => {
  const { status, body } = await client.request("POST", "/projects/WEB/issues/3/comments", "tok-bob", { body: "   " });
  assert.equal(status, 422);
  assert.deepEqual(body, { error: "body is required" });
});

it("viewer cannot comment", async () => {
  assert.equal((await client.request("POST", "/projects/WEB/issues/3/comments", "tok-carol", { body: "hi" })).status, 403);
});

it("non-member gets 404, not 403", async () => {
  const { status, body } = await client.request("POST", "/projects/WEB/issues/3/comments", "tok-erin", { body: "hi" });
  assert.equal(status, 404);
  assert.deepEqual(body, { error: "no such project" });
});

it("missing or bad token is 401", async () => {
  assert.equal((await client.request("GET", "/projects/WEB/issues", null)).status, 401);
  assert.equal((await client.request("GET", "/projects/WEB/issues", "tok-nobody")).status, 401);
});

it("comment with a link is held in a moderated project", async () => {
  const { status, body } = await client.request("POST", "/projects/OPS/issues/1/comments", "tok-erin", { body: "Runbook: https://wiki.example.com/tls" });
  assert.equal(status, 202);
  assert.equal(body.state, "held");
  await sleep(300);
  assert.deepEqual(client.rows("SELECT COUNT(*) FROM outbox"), [[0]]);
});

it("global moderation setting applies to projects without their own", async () => {
  const c = await makeClient({ moderation: "links" });
  const { status, body } = await c.request("POST", "/projects/WEB/issues/3/comments", "tok-bob", { body: "see http://example.com" });
  assert.equal(status, 202);
  assert.equal(body.state, "held");
});

it("repeated idempotency key replays the first response", async () => {
  const first = await client.request("POST", "/projects/WEB/issues/3/comments", "tok-bob", { body: "once" }, { "Idempotency-Key": "k1" });
  await sleep(100);
  const second = await client.request("POST", "/projects/WEB/issues/3/comments", "tok-bob", { body: "once" }, { "Idempotency-Key": "k1" });
  assert.equal(first.status, 201);
  assert.equal(second.status, 201);
  assert.deepEqual(second.body, first.body);
  assert.equal(second.headers.get("Idempotent-Replay"), "true");
  assert.deepEqual(client.rows("SELECT COUNT(*) FROM comments WHERE body = 'once'"), [[1]]);
});

it("closing an issue notifies watchers and assignee", async () => {
  const { status, body } = await client.request("PATCH", "/projects/WEB/issues/2", "tok-alice", { status: "closed" });
  assert.equal(status, 200);
  assert.equal(body.status, "closed");
  await client.drain();
  assert.deepEqual(client.rows("SELECT u.login, n.text FROM notifications n JOIN users u ON u.id = n.user_id ORDER BY u.login"), [
    ["carol", "alice closed WEB-2"],
    ["dana", "alice closed WEB-2"],
  ]);
});

it("closing a closed issue changes nothing", async () => {
  const { status, body } = await client.request("PATCH", "/projects/WEB/issues/4", "tok-bob", { status: "closed" });
  assert.equal(status, 200);
  assert.equal(body.status, "closed");
  assert.deepEqual(client.rows("SELECT COUNT(*) FROM outbox"), [[0]]);
});

it("list issues pages by number", async () => {
  const page1 = await client.request("GET", "/projects/WEB/issues?limit=2", "tok-carol");
  assert.equal(page1.status, 200);
  assert.deepEqual(page1.body.items.map((i: { key: string }) => i.key), ["WEB-1", "WEB-2"]);
  assert.equal(page1.body.next_cursor, 2);
  const page2 = await client.request("GET", "/projects/WEB/issues?limit=2&cursor=2", "tok-carol");
  assert.deepEqual(page2.body.items.map((i: { key: string }) => i.key), ["WEB-3", "WEB-5"]);
  assert.equal(page2.body.next_cursor, null);
  assert.deepEqual(page1.body.items[0].labels, ["auth", "bug"]);
  assert.equal(page1.body.items[0].assignee, "bob");
});

it("list comments shows held comments only to maintainers", async () => {
  await client.request("POST", "/projects/OPS/issues/1/comments", "tok-erin", { body: "see https://example.com" });
  await client.request("POST", "/projects/OPS/issues/1/comments", "tok-erin", { body: "plain text" });
  const asMember = await client.request("GET", "/projects/OPS/issues/1/comments", "tok-erin");
  const asMaintainer = await client.request("GET", "/projects/OPS/issues/1/comments", "tok-alice");
  assert.deepEqual(asMember.body.items.map((c: { body: string }) => c.body), ["plain text"]);
  assert.equal(asMaintainer.body.items.length, 2);
});

it("unknown route and wrong method", async () => {
  assert.equal((await client.request("GET", "/nope", "tok-bob")).status, 404);
  assert.equal((await client.request("GET", "/projects/WEB/issues/2", "tok-bob")).status, 405);
});
