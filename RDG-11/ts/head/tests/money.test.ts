// Amounts in more than one currency: parsing, printing, converting.
import assert from "node:assert/strict";
import { it } from "node:test";
import { UnsupportedCurrency, ValidationError } from "../ledgerlite/errors.ts";
import { convert, display, formatMinor, parseAmount, parseRate, rateToString } from "../ledgerlite/money.ts";

it("parse by currency", () => {
  const cases: Array<[string, string, number]> = [
    ["12.34", "USD", 1234], ["0.05", "EUR", 5], ["1500", "JPY", 1500], ["7", "GBP", 700], ["2.5", "CHF", 250],
  ];
  for (const [text, currency, minor] of cases) assert.equal(parseAmount(text, currency), minor, `${text} ${currency}`);
});

it("yen have no decimal places", () => {
  assert.throws(() => parseAmount("10.5", "JPY"), ValidationError);
});

it("unknown currency", () => {
  assert.throws(() => parseAmount("1.00", "XXX"), UnsupportedCurrency);
});

it("format by currency", () => {
  assert.equal(formatMinor(1234, "USD"), "12.34");
  assert.equal(formatMinor(-5, "EUR"), "-0.05");
  assert.equal(formatMinor(1500, "JPY"), "1500");
  assert.equal(formatMinor(0, "GBP"), "0.00");
});

it("rates round-trip as text", () => {
  for (const text of ["0.92", "1.5", "0.0068", "147"]) assert.equal(rateToString(parseRate(text)), text);
});

it("convert USD to EUR", () => {
  assert.deepEqual(convert({ minor: 10_000, currency: "USD" }, "EUR", parseRate("0.92")), { minor: 9_200, currency: "EUR" });
});

it("convert same currency is unchanged", () => {
  assert.deepEqual(convert({ minor: 123, currency: "GBP" }, "GBP", parseRate("1")), { minor: 123, currency: "GBP" });
});

it("convert rounds half to even", () => {
  // 0.03 EUR at 1.5 is 0.045 USD: half a cent, rounded to the even cent.
  assert.deepEqual(convert({ minor: 3, currency: "EUR" }, "USD", parseRate("1.5")), { minor: 4, currency: "USD" });
  // 0.01 EUR at 1.5 is 0.015 USD: rounded to the even cent, 0.02.
  assert.deepEqual(convert({ minor: 1, currency: "EUR" }, "USD", parseRate("1.5")), { minor: 2, currency: "USD" });
});

it("convert JPY to USD", () => {
  // 2,500 JPY at 0.0068 USD per yen.
  assert.deepEqual(convert({ minor: 2_500, currency: "JPY" }, "USD", parseRate("0.0068")), { minor: 17, currency: "USD" });
});

it("display rounds to the minor unit", () => {
  assert.equal(display(12_345n, 1_000n, "USD"), "12.35");
  assert.equal(display(14_996n, 10n, "JPY"), "1500");
});
