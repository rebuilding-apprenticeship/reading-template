// Exchange rates: the table and the cache in front of it.
import assert from "node:assert/strict";
import { it } from "node:test";
import { RateUnavailable, ValidationError } from "../ledgerlite/errors.ts";
import { CachedRates, type RateProvider } from "../ledgerlite/fx.ts";
import { parseRate, type Rate, rateToString } from "../ledgerlite/money.ts";
import { FakeMonotonic, makeApi, withRates } from "./helpers.ts";

class CountingRates implements RateProvider {
  calls = 0;
  value: Rate;
  constructor(value: string) {
    this.value = parseRate(value);
  }
  rate(): Rate {
    this.calls++;
    return this.value;
  }
}

it("rate from the table", () => {
  assert.equal(rateToString(withRates(makeApi()).rates.rate("USD", "EUR")), "0.92");
});

it("same currency is one", () => {
  assert.equal(rateToString(makeApi().rates.rate("CHF", "CHF")), "1");
});

it("inverse rate is derived", () => {
  const api = makeApi();
  api.rates.setRate("USD", "GBP", parseRate("0.8"));
  assert.equal(rateToString(api.rates.rate("GBP", "USD")), "1.25");
});

it("missing rate", () => {
  assert.throws(() => makeApi().rates.rate("CHF", "JPY"), RateUnavailable);
});

it("rate must be positive", () => {
  assert.throws(() => makeApi().rates.setRate("USD", "EUR", parseRate("0")), ValidationError);
});

it("setRate replaces the old one", () => {
  const api = makeApi();
  api.rates.setRate("USD", "EUR", parseRate("0.92"));
  api.rates.setRate("USD", "EUR", parseRate("0.93"));
  assert.equal(rateToString(api.rates.rate("USD", "EUR")), "0.93");
});

it("cache reads the source once", () => {
  const source = new CountingRates("0.92");
  const cache = new CachedRates(source, 300, new FakeMonotonic().read);
  assert.equal(rateToString(cache.rate("USD", "EUR")), "0.92");
  assert.equal(rateToString(cache.rate("USD", "EUR")), "0.92");
  assert.equal(source.calls, 1);
});

it("cache keeps pairs apart", () => {
  const source = new CountingRates("0.92");
  const cache = new CachedRates(source, 300, new FakeMonotonic().read);
  cache.rate("USD", "EUR");
  cache.rate("EUR", "USD");
  assert.equal(source.calls, 2);
});

it("clear empties the cache", () => {
  const source = new CountingRates("0.92");
  const cache = new CachedRates(source, 300, new FakeMonotonic().read);
  cache.rate("USD", "EUR");
  cache.clear();
  cache.rate("USD", "EUR");
  assert.equal(source.calls, 2);
});
