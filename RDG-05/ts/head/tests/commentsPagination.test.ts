// Pagination of GET /projects/{key}/issues/{number}/comments.
import assert from "node:assert/strict";
import { afterEach, beforeEach, it } from "node:test";
import { type Client, makeClient, stopAll } from "./helpers.ts";

let client: Client;
beforeEach(async () => {
  client = await makeClient();
});
afterEach(stopAll);

async function post(n: number) {
  for (let i = 0; i < n; i++) {
    const { status } = await client.request("POST", "/projects/WEB/issues/1/comments", "tok-bob", { body: `comment ${i}` });
    assert.equal(status, 201);
  }
}

it("first page has limit items and a next token", async () => {
  await post(5);
  const { status, body } = await client.request("GET", "/projects/WEB/issues/1/comments?limit=2", "tok-carol");
  assert.equal(status, 200);
  assert.deepEqual(body.items.map((c: { body: string }) => c.body), ["comment 0", "comment 1"]);
  assert.ok(body.next);
});

it("no next token when everything fits", async () => {
  await post(3);
  const { body } = await client.request("GET", "/projects/WEB/issues/1/comments?limit=10", "tok-carol");
  assert.equal(body.items.length, 3);
  assert.equal(body.next, null);
});

it("default page size", async () => {
  await post(3);
  const { body } = await client.request("GET", "/projects/WEB/issues/1/comments", "tok-carol");
  assert.equal(body.items.length, 3);
  assert.equal(body.next, null);
});

it("desc order returns newest first", async () => {
  await post(3);
  const { body } = await client.request("GET", "/projects/WEB/issues/1/comments?order=desc&limit=2", "tok-carol");
  assert.deepEqual(body.items.map((c: { body: string }) => c.body), ["comment 2", "comment 1"]);
});

it("unknown order is rejected", async () => {
  const { status } = await client.request("GET", "/projects/WEB/issues/1/comments?order=sideways", "tok-carol");
  assert.equal(status, 422);
});

it("garbage page token is a 400", async () => {
  const { status, body } = await client.request("GET", "/projects/WEB/issues/1/comments?page_token=%25%25%25", "tok-carol");
  assert.equal(status, 400);
  assert.deepEqual(body, { error: "invalid page_token" });
});
