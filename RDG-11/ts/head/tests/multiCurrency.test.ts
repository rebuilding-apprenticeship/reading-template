// Accounts in different currencies, and transfers between them.
import assert from "node:assert/strict";
import { it } from "node:test";
import { Conflict, UnsupportedCurrency, ValidationError } from "../ledgerlite/errors.ts";
import { funded, makeApi, withRates } from "./helpers.ts";

const fresh = () => withRates(makeApi()).ledger;

it("accounts default to USD", () => {
  assert.equal(makeApi().ledger.openAccount("alice").currency, "USD");
});

it("open account in euros", () => {
  const account = makeApi().ledger.openAccount("berta", false, "EUR");
  assert.equal(account.currency, "EUR");
  assert.equal(account.balance, "0.00");
});

it("open account in unknown currency", () => {
  assert.throws(() => makeApi().ledger.openAccount("x", false, "XXX"), UnsupportedCurrency);
});

it("deposit in account currency", () => {
  const ledger = makeApi().ledger;
  const yen = ledger.openAccount("kenji", false, "JPY").id;
  ledger.deposit(yen, 5_000);
  assert.equal(ledger.getAccount(yen).balance, "5000");
});

it("USD to EUR transfer", () => {
  const ledger = fresh();
  const [alice] = funded(ledger);
  const berta = ledger.openAccount("berta", false, "EUR").id;
  const [transfer, created] = ledger.transfer(alice, berta, 5_000);
  assert.ok(created);
  assert.equal(transfer.currency, "USD");
  assert.equal(transfer.amount, "50.00");
  assert.equal(ledger.balance(alice), 5_000);
  assert.equal(ledger.balance(berta), 4_600);
});

it("amount in destination currency", () => {
  const ledger = fresh();
  const [alice] = funded(ledger);
  const berta = ledger.openAccount("berta", false, "EUR").id;
  ledger.transfer(alice, berta, 1_000, "EUR");
  assert.equal(ledger.balance(berta), 1_000);
  assert.equal(ledger.balance(alice), 10_000 - 1_500);
});

it("amount in a third currency is rejected", () => {
  const ledger = fresh();
  const [alice] = funded(ledger);
  const berta = ledger.openAccount("berta", false, "EUR").id;
  assert.throws(() => ledger.transfer(alice, berta, 1_000, "GBP"), ValidationError);
});

it("retry of a cross-currency transfer", () => {
  const ledger = fresh();
  const [alice] = funded(ledger);
  const berta = ledger.openAccount("berta", false, "EUR").id;
  const [first] = ledger.transfer(alice, berta, 2_000, null, "fx-1");
  const [again, created] = ledger.transfer(alice, berta, 2_000, null, "fx-1");
  assert.ok(!created);
  assert.deepEqual(again, first);
  assert.equal(ledger.balance(berta), 1_840);
});

it("reused key with another amount still conflicts", () => {
  const ledger = fresh();
  const [alice] = funded(ledger);
  const berta = ledger.openAccount("berta", false, "EUR").id;
  ledger.transfer(alice, berta, 2_000, null, "fx-1");
  assert.throws(() => ledger.transfer(alice, berta, 2_500, null, "fx-1"), Conflict);
});

it("statement shows currency", () => {
  const ledger = fresh();
  const [alice] = funded(ledger);
  const berta = ledger.openAccount("berta", false, "EUR").id;
  ledger.transfer(alice, berta, 5_000);
  const entry = ledger.statement(berta)[0];
  assert.equal(entry.currency, "EUR");
  assert.equal(entry.amount, "46.00");
});

it("API transfer with currency", () => {
  const api = withRates(makeApi());
  const alice = api.handle("POST", "/accounts", { name: "alice" }).body.id;
  const berta = api.handle("POST", "/accounts", { name: "berta", currency: "EUR" }).body.id;
  api.handle("POST", `/accounts/${alice}/deposits`, { amount: "100.00" });
  const r = api.handle("POST", "/transfers", { from: alice, to: berta, amount: "10.00", currency: "EUR" });
  assert.equal(r.status, 201);
  assert.equal(r.body.currency, "EUR");
  assert.equal(api.handle("GET", `/accounts/${berta}`).body.balance, "10.00");
});

it("API rejects unknown currency", () => {
  assert.equal(makeApi().handle("POST", "/accounts", { name: "x", currency: "DOGE" }).status, 400);
});

it("API quote", () => {
  const r = withRates(makeApi()).handle("GET", "/fx/quote?from=EUR&to=USD&amount=0.03");
  assert.equal(r.status, 200);
  assert.equal(r.body.converted, "0.05");
});

it("API set rate", () => {
  const api = makeApi();
  assert.equal(api.handle("PUT", "/fx/rates/USD/CHF", { rate: "0.88" }).status, 200);
  assert.equal(api.handle("GET", "/fx/quote?from=USD&to=CHF&amount=10.00").body.converted, "8.80");
});

it("API quote without rate is 503", () => {
  assert.equal(makeApi().handle("GET", "/fx/quote?from=CHF&to=JPY&amount=1.00").status, 503);
});
