// Amounts: integers in the currency's minor unit inside, decimal strings at the edges. Never floats.
//
// The minor unit depends on the currency: cents for USD and EUR, pence for GBP, whole yen for JPY.
// EXPONENTS says how many decimal places each supported currency has. Exchange rates are exact
// decimals (Rate: digits / 10^scale), so conversion is integer arithmetic on BigInts.
import { UnsupportedCurrency, ValidationError } from "./errors.ts";

export const EXPONENTS: Record<string, number> = { USD: 2, EUR: 2, GBP: 2, CHF: 2, JPY: 0 };
export const DEFAULT_CURRENCY = "USD";

export interface Money {
  minor: number;
  currency: string;
}

/** An exact decimal: digits / 10^scale. "0.0068" is { digits: 68n, scale: 4 }. */
export interface Rate {
  digits: bigint;
  scale: number;
}

export function exponent(currency: string): number {
  const places = EXPONENTS[currency];
  if (places === undefined) throw new UnsupportedCurrency(`unsupported currency '${currency}'`);
  return places;
}

/** "12.34" -> 1234 for USD, "1500" -> 1500 for JPY. The amount must be a string, positive, with no
 *  more decimal places than the currency has. */
export function parseAmount(text: unknown, currency = DEFAULT_CURRENCY): number {
  if (typeof text !== "string") throw new ValidationError('amount must be a string such as "12.34"');
  const m = /^(\d+)(?:\.(\d*))?$/.exec(text.trim());
  if (!m) throw new ValidationError(`amount "${text}" is not a number`);
  const places = exponent(currency);
  const fraction = (m[2] ?? "").replace(/0+$/, "");
  if (fraction.length > places) throw new ValidationError(`amount has more than ${places} decimal places for ${currency}`);
  const minor = Number(m[1]) * 10 ** places + Number(fraction.padEnd(places, "0") || "0");
  if (minor <= 0) throw new ValidationError("amount must be greater than zero");
  return minor;
}

/** 1234 USD -> "12.34", 1500 JPY -> "1500", -5 EUR -> "-0.05". */
export function formatMinor(minor: number, currency = DEFAULT_CURRENCY): string {
  const places = exponent(currency);
  const sign = minor < 0 ? "-" : "";
  const abs = Math.abs(minor);
  if (places === 0) return `${sign}${abs}`;
  const unit = 10 ** places;
  return `${sign}${Math.floor(abs / unit)}.${String(abs % unit).padStart(places, "0")}`;
}

/** Kept for existing callers: USD cents. */
export function formatCents(cents: number): string {
  return formatMinor(cents, "USD");
}

export function parseRate(text: string): Rate {
  const m = /^(\d+)(?:\.(\d+))?$/.exec(text.trim());
  if (!m) throw new ValidationError(`rate "${text}" must be a decimal string such as "0.92"`);
  const fraction = m[2] ?? "";
  return { digits: BigInt(m[1] + fraction), scale: fraction.length };
}

export function rateToString(rate: Rate): string {
  if (rate.scale === 0) return rate.digits.toString();
  const s = rate.digits.toString().padStart(rate.scale + 1, "0");
  return `${s.slice(0, -rate.scale)}.${s.slice(-rate.scale)}`;
}

/** amount in the currency `to`, at `rate` units of `to` per unit of amount.currency.
 *
 *  Rounds half to even (banker's rounding) to the minor unit of `to`, so that rounding errors don't
 *  drift in one direction over many conversions. */
export function convert(amount: Money, to: string, rate: Rate): Money {
  if (amount.currency === to) return amount;
  const numerator = BigInt(amount.minor) * rate.digits * 10n ** BigInt(exponent(to));
  const denominator = 10n ** BigInt(exponent(to) + rate.scale);
  return { minor: Number(roundHalfEven(numerator, denominator)), currency: to };
}

function roundHalfEven(numerator: bigint, denominator: bigint): bigint {
  const q = numerator / denominator;
  const twice = 2n * (numerator % denominator);
  if (twice > denominator || (twice === denominator && q % 2n === 1n)) return q + 1n;
  return q;
}

/** numerator / denominator (in major units) for people, rounded to the currency's minor unit. */
export function display(numerator: bigint, denominator: bigint, currency: string): string {
  const unit = 10n ** BigInt(exponent(currency));
  const minor = (2n * numerator * unit + denominator) / (2n * denominator);
  return formatMinor(Number(minor), currency);
}
