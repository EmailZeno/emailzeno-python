"""Error taxonomy for the EmailZeno SDK.

Every API error is *thrown*, never returned. All exceptions extend
:class:`EmailZenoError`. See ``sdks/CONTRACT.md`` section 4 for the
canonical mapping this module implements.
"""

from __future__ import annotations

from typing import Any


class EmailZenoError(Exception):
    """Base exception for all EmailZeno SDK errors.

    Attributes:
        message: Human-readable error message.
        status: HTTP status code, if the error originated from an API response.
        code: Server-provided error code, if present (e.g. ``missing_permission``).
        body: The raw parsed response body, if present.
    """

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: str | None = None,
        body: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.body = body

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.message


class AuthenticationError(EmailZenoError):
    """Raised on HTTP 401 — invalid or missing API key."""


class InsufficientCreditsError(EmailZenoError):
    """Raised on HTTP 402 — account lacks credits for the request.

    Attributes:
        required: Credits required for the request, if provided by the server.
        balance: Current credit balance, if provided by the server.
    """

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: str | None = None,
        body: Any = None,
        required: int | float | None = None,
        balance: int | float | None = None,
    ) -> None:
        super().__init__(message, status=status, code=code, body=body)
        self.required = required
        self.balance = balance


class PermissionError_(EmailZenoError):
    """Raised on HTTP 403 — the API key lacks a required permission.

    Named ``PermissionError_`` to avoid shadowing the Python builtin
    ``PermissionError``; imported/exported as ``PermissionError`` from the
    package root per the contract's naming.
    """


class ValidationError(EmailZenoError):
    """Raised on HTTP 422 — request failed server-side validation.

    Attributes:
        errors: Mapping of field name to list of error messages.
    """

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: str | None = None,
        body: Any = None,
        errors: dict[str, list[str]] | None = None,
    ) -> None:
        super().__init__(message, status=status, code=code, body=body)
        self.errors = errors or {}


class RateLimitError(EmailZenoError):
    """Raised on HTTP 429 — rate limit exceeded.

    Attributes:
        retry_after: Seconds to wait before retrying, from the
            ``Retry-After`` header, if present.
    """

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: str | None = None,
        body: Any = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message, status=status, code=code, body=body)
        self.retry_after = retry_after


class ServiceUnavailableError(EmailZenoError):
    """Raised on HTTP 503/504 — engine/SMTP unavailable or upstream timeout."""


class EmailZenoTimeoutError(EmailZenoError):
    """Raised when a request exceeds the configured client timeout."""

    def __init__(self, message: str = "Request timed out") -> None:
        super().__init__(message)


class ConnectionError_(EmailZenoError):
    """Raised on transport/connection failure (e.g. DNS, TCP refused).

    Named ``ConnectionError_`` to avoid shadowing the Python builtin
    ``ConnectionError``; imported/exported as ``ConnectionError`` from the
    package root per the contract's naming.
    """

    def __init__(self, message: str = "Connection failed") -> None:
        super().__init__(message)


__all__ = [
    "EmailZenoError",
    "AuthenticationError",
    "InsufficientCreditsError",
    "PermissionError_",
    "ValidationError",
    "RateLimitError",
    "ServiceUnavailableError",
    "EmailZenoTimeoutError",
    "ConnectionError_",
]
