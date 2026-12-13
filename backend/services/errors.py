"""Service-level errors, mapped to HTTP status codes by main.py's exception handlers."""


class ServiceError(Exception):
    status_code = 500

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class InvalidInput(ServiceError):
    status_code = 422


class NotFound(ServiceError):
    status_code = 404


class Conflict(ServiceError):
    status_code = 409


class Unauthorized(ServiceError):
    status_code = 401


class Forbidden(ServiceError):
    """Authenticated, but not allowed (disabled account or missing role)."""
    status_code = 403


class ServiceUnavailable(ServiceError):
    status_code = 503
