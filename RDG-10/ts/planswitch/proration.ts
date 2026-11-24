// Proration: what part of a period's price is left after a given day.
// Dates are "YYYY-MM-DD" strings, treated as UTC calendar days.

// Billing periods are a month long, and we bill every month as 30 days, the same way
// the invoicing job does, so the numbers on a switch match the numbers on the invoice.
export const DAYS_PER_PERIOD = 30;

const DAY_MS = 24 * 60 * 60 * 1000;

/** Whole days from today (inclusive) to the end of the period (exclusive). */
export function daysLeft(periodEnd: string, today: string): number {
  const diff = Math.round((Date.parse(`${periodEnd}T00:00:00Z`) - Date.parse(`${today}T00:00:00Z`)) / DAY_MS);
  return Math.max(0, diff);
}

/** The share of `price` (cents) for `days` days of a period, rounded down to the cent. */
export function prorate(price: number, days: number): number {
  if (days <= 0) return 0;
  return Math.floor((price * days) / DAYS_PER_PERIOD);
}
