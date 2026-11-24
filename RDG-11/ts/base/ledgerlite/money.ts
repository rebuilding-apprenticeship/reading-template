// Amounts: integer cents inside, decimal strings at the edges. Never floats.
import { ValidationError } from "./errors.ts";

/** "12.34" -> 1234. The amount must be a string, positive, with at most two decimal places. */
export function parseAmount(text: unknown): number {
  if (typeof text !== "string") throw new ValidationError('amount must be a string such as "12.34"');
  const m = /^(\d+)(?:\.(\d*))?$/.exec(text.trim());
  if (!m) throw new ValidationError(`amount "${text}" is not a number`);
  const fraction = (m[2] ?? "").replace(/0+$/, "");
  if (fraction.length > 2) throw new ValidationError("amount has more than two decimal places");
  const cents = Number(m[1]) * 100 + Number(fraction.padEnd(2, "0"));
  if (cents <= 0) throw new ValidationError("amount must be greater than zero");
  return cents;
}

/** 1234 -> "12.34", -5 -> "-0.05". */
export function formatCents(cents: number): string {
  const sign = cents < 0 ? "-" : "";
  const abs = Math.abs(cents);
  return `${sign}${Math.floor(abs / 100)}.${String(abs % 100).padStart(2, "0")}`;
}
