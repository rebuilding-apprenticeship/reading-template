// The ledger's rules: balances, transfers, overdrafts, idempotency, closing.
import assert from "node:assert/strict";
import { it } from "node:test";
import { Conflict, InsufficientFunds, NotFound, ValidationError } from "../ledgerlite/errors.ts";
import { formatCents, parseAmount } from "../ledgerlite/money.ts";
import { funded, makeApi } from "./helpers.ts";

const fresh = () => makeApi().ledger;

it("new account has zero balance", () => {
  const account = fresh().openAccount("alice");
  assert.equal(account.balance_minor, 0);
  assert.equal(account.balance, "0.00");
});

it("names are unique", () => {
  const ledger = fresh();
  ledger.openAccount("alice");
  assert.throws(() => ledger.openAccount("alice"), Conflict);
});

it("transfer moves money", () => {
  const ledger = fresh();
  const [alice, bob] = funded(ledger);
  const [transfer, created] = ledger.transfer(alice, bob, 2_550);
  assert.ok(created);
  assert.equal(transfer.amount, "25.50");
  assert.equal(ledger.balance(alice), 7_450);
  assert.equal(ledger.balance(bob), 2_550);
});

it("entries sum to zero", () => {
  const ledger = fresh();
  const [alice, bob] = funded(ledger);
  ledger.transfer(alice, bob, 1_234);
  ledger.transfer(bob, alice, 34);
  assert.equal(ledger.db.one("SELECT SUM(amount_minor) AS s FROM entries")!.s, 0);
});

it("no overdraft", () => {
  const ledger = fresh();
  const [alice, bob] = funded(ledger);
  assert.throws(() => ledger.transfer(alice, bob, 10_001), InsufficientFunds);
  assert.equal(ledger.balance(alice), 10_000);
});

it("overdraft when allowed", () => {
  const ledger = fresh();
  const [alice] = funded(ledger);
  const ops = ledger.openAccount("ops", true).id;
  ledger.transfer(ops, alice, 500);
  assert.equal(ledger.balance(ops), -500);
});

it("retry with same key moves money once", () => {
  const ledger = fresh();
  const [alice, bob] = funded(ledger);
  const [first, created] = ledger.transfer(alice, bob, 1_000, null, "k1");
  const [again, createdAgain] = ledger.transfer(alice, bob, 1_000, null, "k1");
  assert.ok(created && !createdAgain);
  assert.deepEqual(again, first);
  assert.equal(ledger.balance(bob), 1_000);
});

it("same key, different request is a conflict", () => {
  const ledger = fresh();
  const [alice, bob] = funded(ledger);
  ledger.transfer(alice, bob, 1_000, null, "k1");
  assert.throws(() => ledger.transfer(alice, bob, 2_000, null, "k1"), Conflict);
});

it("cannot transfer to self", () => {
  const ledger = fresh();
  const [alice] = funded(ledger);
  assert.throws(() => ledger.transfer(alice, alice, 100), ValidationError);
});

it("close needs zero balance", () => {
  const ledger = fresh();
  const [alice, bob] = funded(ledger);
  assert.throws(() => ledger.closeAccount(alice), Conflict);
  assert.ok(ledger.closeAccount(bob).closed);
  assert.throws(() => ledger.transfer(alice, bob, 100), Conflict);
});

it("unknown account", () => {
  assert.throws(() => fresh().getAccount(999), NotFound);
});

it("parseAmount", () => {
  for (const [text, cents] of [["12.34", 1234], ["0.01", 1], ["7", 700], [" 3.5 ", 350]] as const) {
    assert.equal(parseAmount(text), cents, text);
  }
});

it("parseAmount rejects", () => {
  for (const text of ["0", "-1.00", "1.001", "abc", "NaN", 12.5]) {
    assert.throws(() => parseAmount(text), ValidationError, String(text));
  }
});

it("formatCents", () => {
  assert.deepEqual([0, 5, 1234, -5].map(formatCents), ["0.00", "0.05", "12.34", "-0.05"]);
});
