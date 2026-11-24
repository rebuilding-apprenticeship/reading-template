// Errors the service raises. The API turns each into its status code.

export class LedgerError extends Error {
  status = 500;
}

export class ValidationError extends LedgerError {
  status = 400;
}

export class UnsupportedCurrency extends ValidationError {}

export class NotFound extends LedgerError {
  status = 404;
}

export class Conflict extends LedgerError {
  status = 409;
}

export class InsufficientFunds extends LedgerError {
  status = 422;
}

/** No exchange rate for a currency pair. Retrying later may work. */
export class RateUnavailable extends LedgerError {
  status = 503;
}
