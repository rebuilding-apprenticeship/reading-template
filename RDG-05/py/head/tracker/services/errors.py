"""Errors the services raise. The errors middleware turns them into responses with .status."""


class ServiceError(Exception):
    status = 400


class Invalid(ServiceError):
    status = 422


class NotFound(ServiceError):
    status = 404


class Conflict(ServiceError):
    status = 409
