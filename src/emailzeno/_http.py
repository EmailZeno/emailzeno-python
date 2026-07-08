"""Internal HTTP transport: auth header, retry policy, error mapping.

Not part of the public API — import from :mod:`emailzeno` instead.

Retry policy (CONTRACT §5, load-bearing):
    - GET requests retry on 429 (honoring ``Retry-After``) and 5xx with
      exponential backoff, up to ``max_retries`` attempts.
    - POST requests are NEVER auto-retried, regardless of status or
      transport failure. Credit-mutating endpoints must not be resubmitted
      blindly — a blind retry after a 503 can double-charge (the server's
      503 refund path is best-effort and may already have failed) and a
      blind retry on `push` duplicates ESP writes.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from .errors import (
    AuthenticationError,
    ConnectionError_,
    EmailZenoError,
    EmailZenoTimeoutError,
    InsufficientCreditsError,
    PermissionError_,
    RateLimitError,
    ServiceUnavailableError,
    ValidationError,
)

_RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})


def _parse_retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("Retry-After")
    if raw is None:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _safe_json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def raise_for_error(response: httpx.Response) -> None:
    """Raise the appropriate :class:`EmailZenoError` subclass for a non-2xx response.

    No-op for 2xx responses.
    """
    if response.status_code < 400:
        return

    body = _safe_json(response)
    message = "EmailZeno API error"
    code = None
    if isinstance(body, dict):
        message = body.get("message") or body.get("error") or message
        code = body.get("code")

    status = response.status_code

    if status == 401:
        raise AuthenticationError(message, status=status, code=code, body=body)
    if status == 402:
        required = body.get("required") if isinstance(body, dict) else None
        balance = body.get("balance") if isinstance(body, dict) else None
        raise InsufficientCreditsError(
            message, status=status, code=code, body=body, required=required, balance=balance
        )
    if status == 403:
        raise PermissionError_(message, status=status, code=code, body=body)
    if status == 422:
        errors = body.get("errors") if isinstance(body, dict) else None
        raise ValidationError(message, status=status, code=code, body=body, errors=errors)
    if status == 429:
        retry_after = _parse_retry_after(response)
        raise RateLimitError(
            message, status=status, code=code, body=body, retry_after=retry_after
        )
    if status in (503, 504):
        raise ServiceUnavailableError(message, status=status, code=code, body=body)

    raise EmailZenoError(message, status=status, code=code, body=body)


class HttpClient:
    """Thin wrapper around :class:`httpx.Client` implementing the SDK's
    auth header, retry policy, and error mapping.
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        timeout: float,
        max_retries: int,
        user_agent: str | None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "User-Agent": user_agent or "emailzeno-python/0.1.0",
        }
        self._client = httpx.Client(
            base_url=base_url,
            headers=headers,
            timeout=timeout,
            transport=transport,
        )
        self._max_retries = max_retries

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def _send(self, method: str, path: str, *, retryable: bool, **kwargs: Any) -> httpx.Response:
        attempts = 0
        max_attempts = (self._max_retries + 1) if retryable else 1
        last_exc: Exception | None = None

        while attempts < max_attempts:
            attempts += 1
            try:
                response = self._client.request(method, path, **kwargs)
            except httpx.TimeoutException as exc:
                last_exc = exc
                if retryable and attempts < max_attempts:
                    time.sleep(self._backoff_seconds(attempts))
                    continue
                raise EmailZenoTimeoutError(str(exc) or "Request timed out") from exc
            except httpx.RequestError as exc:
                last_exc = exc
                if retryable and attempts < max_attempts:
                    time.sleep(self._backoff_seconds(attempts))
                    continue
                raise ConnectionError_(str(exc) or "Connection failed") from exc

            if retryable and response.status_code in _RETRYABLE_STATUSES:
                if attempts < max_attempts:
                    wait = _parse_retry_after(response) if response.status_code == 429 else None
                    time.sleep(wait if wait is not None else self._backoff_seconds(attempts))
                    continue

            return response

        # Unreachable in practice (loop always returns or raises), but keeps
        # type checkers satisfied and guards against future refactors.
        if last_exc is not None:
            raise ConnectionError_(str(last_exc))
        raise EmailZenoError("Request failed with no response")

    @staticmethod
    def _backoff_seconds(attempt: int) -> float:
        return float(min(0.5 * (2 ** (attempt - 1)), 8.0))

    def get(self, path: str, *, params: dict[str, Any] | None = None) -> Any:
        response = self._send("GET", path, retryable=True, params=params)
        raise_for_error(response)
        return _safe_json(response)

    def get_raw(self, path: str, *, params: dict[str, Any] | None = None) -> httpx.Response:
        """GET that returns the raw response (for non-JSON payloads like CSV export)."""
        response = self._send("GET", path, retryable=True, params=params)
        raise_for_error(response)
        return response

    def post(self, path: str, *, json: dict[str, Any] | None = None) -> Any:
        # Never retryable: credit-mutating / non-idempotent endpoints.
        response = self._send("POST", path, retryable=False, json=json)
        raise_for_error(response)
        return _safe_json(response)
