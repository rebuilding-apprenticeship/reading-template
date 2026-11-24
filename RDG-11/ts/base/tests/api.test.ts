// The API: status codes, validation, idempotency headers.
import assert from "node:assert/strict";
import { it } from "node:test";
import type { Api } from "../ledgerlite/api.ts";
import { makeApi } from "./helpers.ts";

function accounts(api: Api): [number, number] {
  const alice = api.handle("POST", "/accounts", { name: "alice" }).body.id;
  const bob = api.handle("POST", "/accounts", { name: "bob" }).body.id;
  api.handle("POST", `/accounts/${alice}/deposits`, { amount: "100.00" });
  return [alice, bob];
}

it("open and read account", () => {
  const api = makeApi();
  const created = api.handle("POST", "/accounts", { name: "alice" });
  assert.equal(created.status, 201);
  const got = api.handle("GET", `/accounts/${created.body.id}`);
  assert.equal(got.status, 200);
  assert.equal(got.body.balance, "0.00");
});

it("transfer then statement", () => {
  const api = makeApi();
  const [alice, bob] = accounts(api);
  const r = api.handle("POST", "/transfers", { from: alice, to: bob, amount: "12.50", memo: "lunch" });
  assert.equal(r.status, 201);
  assert.equal(r.body.amount, "12.50");
  const entries = api.handle("GET", `/accounts/${bob}/statement`).body.entries;
  assert.equal(entries[0].amount, "12.50");
  assert.equal(entries[0].counterparty, alice);
});

it("retry returns 200 and the same transfer", () => {
  const api = makeApi();
  const [alice, bob] = accounts(api);
  const body = { from: alice, to: bob, amount: "5.00" };
  const first = api.handle("POST", "/transfers", body, { "Idempotency-Key": "abc" });
  const again = api.handle("POST", "/transfers", body, { "idempotency-key": "abc" });
  assert.deepEqual([first.status, again.status], [201, 200]);
  assert.deepEqual(again.body, first.body);
});

it("reused key with another amount is 409", () => {
  const api = makeApi();
  const [alice, bob] = accounts(api);
  api.handle("POST", "/transfers", { from: alice, to: bob, amount: "5.00" }, { "Idempotency-Key": "abc" });
  const r = api.handle("POST", "/transfers", { from: alice, to: bob, amount: "6.00" }, { "Idempotency-Key": "abc" });
  assert.equal(r.status, 409);
});

it("amount must be a string", () => {
  const api = makeApi();
  const [alice, bob] = accounts(api);
  const r = api.handle("POST", "/transfers", { from: alice, to: bob, amount: 5.0 });
  assert.equal(r.status, 400);
  assert.match(r.body.error, /string/);
});

it("insufficient funds is 422", () => {
  const api = makeApi();
  const [alice, bob] = accounts(api);
  assert.equal(api.handle("POST", "/transfers", { from: bob, to: alice, amount: "0.01" }).status, 422);
});

it("unknown route and account", () => {
  const api = makeApi();
  assert.equal(api.handle("GET", "/nope").status, 404);
  assert.equal(api.handle("GET", "/accounts/42").status, 404);
});
