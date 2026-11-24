-- Accounts, transfers, and the entries that make up every balance.
CREATE TABLE accounts (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  name            TEXT NOT NULL UNIQUE,
  allow_overdraft INTEGER NOT NULL DEFAULT 0,
  created_at      TEXT NOT NULL,
  closed_at       TEXT
);

CREATE TABLE transfers (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  from_account    INTEGER NOT NULL REFERENCES accounts(id),
  to_account      INTEGER NOT NULL REFERENCES accounts(id),
  amount_cents    INTEGER NOT NULL CHECK (amount_cents > 0),
  memo            TEXT NOT NULL DEFAULT '',
  idempotency_key TEXT UNIQUE,
  created_at      TEXT NOT NULL
);

-- Two per transfer: minus on the source, plus on the destination.
CREATE TABLE entries (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  transfer_id  INTEGER NOT NULL REFERENCES transfers(id),
  account_id   INTEGER NOT NULL REFERENCES accounts(id),
  amount_cents INTEGER NOT NULL
);

CREATE INDEX entries_by_account ON entries (account_id, id);
