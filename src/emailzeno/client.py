"""EmailZeno API client."""

from __future__ import annotations

import time
from typing import Any

from ._http import HttpClient
from .errors import EmailZenoError
from .models import (
    TERMINAL_STATUSES,
    BulkJob,
    JobStatus,
    Page,
    Usage,
    VerifyResult,
)


class _Autoresponders:
    """Namespace for ``autoresponders.*`` methods (permission-gated).

    A key lacking the required ``autoresponders.view`` / ``autoresponders.push``
    permission gets HTTP 403 ``{code: "missing_permission"}``, mapped to
    :class:`~emailzeno.errors.PermissionError_` by the transport layer.
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list_connections(self) -> Page:
        data = self._http.get("/v1/autoresponders/connections")
        return Page.from_dict(data)

    def list_lists(self, connection_id: str | int) -> Page:
        data = self._http.get(f"/v1/autoresponders/connections/{connection_id}/lists")
        return Page.from_dict(data)

    def push_job(
        self,
        job_id: str | int,
        connection_id: str | int,
        list_id: str | int,
        *,
        filters: dict[str, Any] | None = None,
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        """Push job results to a connected ESP list.

        Mutating (writes to a third-party ESP) — never auto-retried, per
        CONTRACT §5.
        """
        payload: dict[str, Any] = {"connection_id": connection_id, "list_id": list_id}
        if filters is not None:
            payload["filters"] = filters
        if tags is not None:
            payload["tags"] = tags
        result = self._http.post(f"/v1/autoresponders/jobs/{job_id}/push", json=payload)
        return result if isinstance(result, dict) else {}

    def get_push(self, push_id: str | int) -> dict[str, Any]:
        result = self._http.get(f"/v1/autoresponders/pushes/{push_id}")
        return result if isinstance(result, dict) else {}


class EmailZeno:
    """Client for the EmailZeno bulk SMTP email verification API.

    Args:
        api_key: Your EmailZeno API key (``ec_live_...`` or ``ec_test_...``).
        base_url: API base URL. Must be ``https://`` unless ``allow_insecure=True``.
        timeout: Per-request timeout in seconds for standard requests.
        bulk_timeout: Per-request timeout in seconds for ``verify_bulk``
            (test-mode bulk calls inline synchronous verification and can
            take longer than a standard request).
        max_retries: Max retry attempts for idempotent GET requests only.
            POST requests are never auto-retried (see CONTRACT §5).
        user_agent: Optional custom ``User-Agent`` header value.
        allow_insecure: Set True to permit a non-HTTPS ``base_url`` (e.g. for
            local development against a plain-HTTP test server).

    Raises:
        ValueError: If ``base_url`` is not HTTPS and ``allow_insecure`` is False,
            or if ``api_key`` is empty.
    """

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = "https://app.emailzeno.com/api",
        timeout: float = 15,
        bulk_timeout: float = 60,
        max_retries: int = 2,
        user_agent: str | None = None,
        allow_insecure: bool = False,
    ) -> None:
        if not api_key:
            raise ValueError("api_key is required")
        if not allow_insecure and not base_url.startswith("https://"):
            raise ValueError(
                "base_url must use https:// (the Bearer key is sent on every request; "
                "pass allow_insecure=True to override for local development)"
            )

        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout
        self._bulk_timeout = bulk_timeout
        self._max_retries = max_retries

        self._http = HttpClient(
            base_url=self._base_url,
            api_key=api_key,
            timeout=timeout,
            max_retries=max_retries,
            user_agent=user_agent,
        )
        # Separate transport instance for the longer bulk-verify timeout;
        # shares the same underlying transport type/config otherwise.
        self._bulk_http = HttpClient(
            base_url=self._base_url,
            api_key=api_key,
            timeout=bulk_timeout,
            max_retries=max_retries,
            user_agent=user_agent,
        )

        self.autoresponders = _Autoresponders(self._http)

    def close(self) -> None:
        """Close underlying HTTP connections."""
        self._http.close()
        self._bulk_http.close()

    def __enter__(self) -> EmailZeno:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # -- Core -----------------------------------------------------------

    def verify(self, email: str, *, deep_probe: bool = False) -> VerifyResult:
        """Verify a single email address.

        Credit-mutating — never auto-retried on failure (CONTRACT §5).

        Raises:
            emailzeno.errors.EmailZenoError: On any API error, per the
                status-code taxonomy in CONTRACT §4.
        """
        if not email or not isinstance(email, str):
            raise ValueError("email must be a non-empty string")
        payload: dict[str, Any] = {"email": email}
        if deep_probe:
            payload["deep_probe"] = True
        data = self._http.post("/v1/verify", json=payload)
        return VerifyResult.from_dict(data if isinstance(data, dict) else {})

    def verify_bulk(self, emails: list[str] | str, *, deep_probe: bool = False) -> BulkJob:
        """Submit a bulk verification job.

        ``emails`` may be a list of up to 100,000 addresses, or a CSV
        string (comma/newline separated) which is split into a list
        client-side before sending — the server requires an array and
        rejects a raw string with a 422 (CONTRACT §2).

        Returns a :class:`~emailzeno.models.BulkJob` handle. In live mode
        this is a queued-job handle (HTTP 202, no results). In test mode
        (``ec_test_`` keys) the server responds HTTP 200 with inlined
        ``results`` and no ``job_id`` — check ``.test_mode`` /
        ``.results`` to distinguish (CONTRACT §11).

        Credit-mutating — never auto-retried on failure (CONTRACT §5).

        Raises:
            ValueError: If ``emails`` is empty or exceeds 100,000 entries.
            emailzeno.errors.EmailZenoError: On any API error.
        """
        email_list = self._normalize_emails(emails)
        payload: dict[str, Any] = {"emails": email_list}
        if deep_probe:
            payload["deep_probe"] = True
        response = self._bulk_http.post("/v1/verify/bulk", json=payload)
        return BulkJob.from_dict(response if isinstance(response, dict) else {})

    @staticmethod
    def _normalize_emails(emails: list[str] | str) -> list[str]:
        if isinstance(emails, str):
            # SDK-side convenience: split a CSV/newline-separated string.
            parts = [p.strip() for p in emails.replace("\n", ",").split(",")]
            email_list = [p for p in parts if p]
        else:
            email_list = list(emails)

        if not email_list:
            raise ValueError("emails must not be empty")
        if len(email_list) > 100_000:
            raise ValueError("emails must not exceed 100,000 entries")
        return email_list

    def get_job(self, job_id: str | int) -> JobStatus:
        """Fetch job status. The only job-status route available to API keys."""
        data = self._http.get(f"/v1/jobs/{job_id}")
        return JobStatus.from_dict(data if isinstance(data, dict) else {})

    def list_jobs(
        self,
        *,
        status: str | None = None,
        since: str | None = None,
        page: int = 1,
        per_page: int = 20,
    ) -> Page:
        """List jobs, paginated."""
        params: dict[str, Any] = {"page": page, "per_page": per_page}
        if status is not None:
            params["status"] = status
        if since is not None:
            params["since"] = since
        data = self._http.get("/v1/jobs", params=params)
        return Page.from_dict(data if isinstance(data, dict) else {})

    def get_job_results(
        self, job_id: str | int, *, page: int = 1, per_page: int = 50
    ) -> Page:
        """Fetch a page of per-email results for a job — the canonical bulk-results path."""
        params = {"page": page, "per_page": per_page}
        data = self._http.get(f"/v1/jobs/{job_id}/results", params=params)
        return Page.from_dict(data if isinstance(data, dict) else {})

    def export_job_results(self, job_id: str | int) -> str:
        """Fetch raw CSV export of job results."""
        response = self._http.get_raw(f"/v1/jobs/{job_id}/results/export")
        return response.text

    def ping(self) -> dict[str, Any]:
        """Lightweight auth/account check. Does not consume credits."""
        data = self._http.get("/v1/ping")
        return data if isinstance(data, dict) else {}

    def get_usage(self) -> Usage:
        """Account credits, plan, and daily quota. Use this for balance checks."""
        data = self._http.get("/v1/usage")
        return Usage.from_dict(data if isinstance(data, dict) else {})

    def get_usage_series(self, days: int = 30) -> list[dict[str, Any]]:
        """Daily verification + push counts for the last ``days`` days (1-90)."""
        if not 1 <= days <= 90:
            raise ValueError("days must be between 1 and 90")
        data = self._http.get("/v1/usage/series", params={"days": days})
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            series = data.get("data") or data.get("series")
            if isinstance(series, list):
                return series
        return []

    # -- Helpers ----------------------------------------------------------

    def wait_for_job(
        self,
        job_id: str | int,
        *,
        poll_interval: float = 2.0,
        timeout: float = 300.0,
    ) -> JobStatus:
        """Poll ``get_job`` until the job reaches a terminal state.

        Exits on ANY terminal state (``completed``, ``failed``, ``cancelled``).
        Returns on ``completed``; raises :class:`EmailZenoError` on ``failed``
        or ``cancelled``. Always bounded by ``timeout`` — a failed job never
        transitions to ``completed``, so unconditional polling would hang
        forever; in-flight jobs are also lost on engine restart by design.

        Raises:
            EmailZenoError: If the job reaches ``failed``/``cancelled``, or
                if ``timeout`` elapses before a terminal state is reached.
        """
        if poll_interval <= 0:
            raise ValueError("poll_interval must be positive")
        if timeout <= 0:
            raise ValueError("timeout must be positive")

        deadline = time.monotonic() + timeout
        while True:
            job = self.get_job(job_id)
            if job.status == "completed":
                return job
            if job.status in ("failed", "cancelled"):
                raise EmailZenoError(
                    f"Job {job_id} ended with status {job.status!r}",
                    code=job.status,
                    body={"job": job},
                )
            if job.status not in TERMINAL_STATUSES:
                # Unknown status values are treated as non-terminal and
                # keep polling until the timeout, per CONTRACT §3.
                pass

            if time.monotonic() >= deadline:
                raise EmailZenoError(
                    f"Timed out after {timeout}s waiting for job {job_id} "
                    f"(last status: {job.status!r})"
                )

            remaining = deadline - time.monotonic()
            time.sleep(min(poll_interval, max(remaining, 0)))
            if time.monotonic() >= deadline:
                raise EmailZenoError(
                    f"Timed out after {timeout}s waiting for job {job_id} "
                    f"(last status: {job.status!r})"
                )


__all__ = ["EmailZeno"]
