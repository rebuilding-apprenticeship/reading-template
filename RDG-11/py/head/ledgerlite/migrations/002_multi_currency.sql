-- Multi-currency. Every account has one currency; every amount is stored in its currency's minor
-- unit (cents for USD, whole yen for JPY), so "cents" is no longer the right name.
ALTER TABLE accounts ADD COLUMN currency TEXT NOT NULL DEFAULT 'USD';

ALTER TABLE transfers RENAME COLUMN amount_cents TO amount_minor;
ALTER TABLE transfers ADD COLUMN currency TEXT NOT NULL DEFAULT 'USD';
ALTER TABLE transfers ADD COLUMN fx_rate TEXT;

ALTER TABLE entries RENAME COLUMN amount_cents TO amount_minor;
ALTER TABLE entries ADD COLUMN currency TEXT NOT NULL DEFAULT 'USD';

-- One row per currency pair, written by the nightly import. rate is a decimal string.
CREATE TABLE fx_rates (
  base       TEXT NOT NULL,
  quote      TEXT NOT NULL,
  rate       TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (base, quote)
);
