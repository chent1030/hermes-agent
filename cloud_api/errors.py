from __future__ import annotations


class CloudAPIError(Exception):
    """Base exception for cloud API domain failures."""


class ConflictError(CloudAPIError):
    """Raised when a unique or business conflict prevents an operation."""


class NotFoundError(CloudAPIError):
    """Raised when a requested domain object does not exist."""


class PermissionDeniedError(CloudAPIError):
    """Raised when the principal lacks permission for an operation."""


class AuthenticationError(CloudAPIError):
    """Raised when a token or credential is invalid."""
