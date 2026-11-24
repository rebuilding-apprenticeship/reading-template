// Errors the services throw. The errors middleware turns them into responses with .status.

export class ServiceError extends Error {
  get status(): number {
    return 400;
  }
}

export class Invalid extends ServiceError {
  get status(): number {
    return 422;
  }
}

export class NotFound extends ServiceError {
  get status(): number {
    return 404;
  }
}

export class Conflict extends ServiceError {
  get status(): number {
    return 409;
  }
}
