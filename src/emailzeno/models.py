"""Typed response models for the EmailZeno SDK.

All models are tolerant of unknown/missing fields (forward-compat, and to
absorb the reduced test-mode response shapes described in
``sdks/CONTRACT.md`` section 11). Every field beyond a model's minimal core
is optional.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


def _get(data: dict[str, Any], *keys: str) -> Any:
    """Return the first present (non-KeyError) value among ``keys``."""
    for key in keys:
        if key in data:
            return data[key]
    return None


@dataclass
class Signal:
    """A single verification signal (from ``VerifyResult.signals``)."""

    key: str | None = None
    label: str | None = None
    kind: str | None = None
    detail: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Signal:
        return cls(
            key=data.get("key"),
            label=data.get("label"),
            kind=data.get("kind"),
            detail=data.get("detail"),
        )


@dataclass
class VerifyResult:
    """Result of a single-email verification.

    Exposes both the EmailZeno v1 field set and the Emailable-compatible
    alias fields (additive). Fields beyond the test-mode reduced core
    (``email, status, flags, smtp_code, smtp_message, mx_host, duration_ms,
    test_mode, credit_charged, credit_skip_reason``) are nullable so a
    response from an ``ec_test_`` key deserializes cleanly.
    """

    # v1 core
    email: str | None = None
    status: str | None = None
    flags: list[str] = field(default_factory=list)
    smtp_code: int | None = None
    smtp_message: str | None = None
    mx_host: str | None = None
    duration_ms: int | None = None
    quality_score: int | float | None = None
    quality_band: str | None = None
    mx_provider: str | None = None
    is_free_mailbox: bool | None = None
    signals: list[Signal] = field(default_factory=list)
    credit_charged: int | float | None = None
    credit_skip_reason: str | None = None

    # Emailable-compat aliases (additive)
    state: str | None = None
    reason: str | None = None
    score: int | float | None = None
    free: bool | None = None
    role: bool | None = None
    disposable: bool | None = None
    accept_all: bool | None = None
    mailbox_full: bool | None = None
    smtp_provider: str | None = None
    did_you_mean: str | None = None
    domain: str | None = None
    user: str | None = None
    mx_record: str | None = None
    duration: int | float | None = None

    # test-mode marker
    test_mode: bool | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VerifyResult:
        signals_raw = data.get("signals") or []
        signals = [
            Signal.from_dict(s) if isinstance(s, dict) else Signal(key=str(s))
            for s in signals_raw
        ]
        return cls(
            email=data.get("email"),
            status=data.get("status"),
            flags=list(data.get("flags") or []),
            smtp_code=data.get("smtp_code"),
            smtp_message=data.get("smtp_message"),
            mx_host=data.get("mx_host"),
            duration_ms=data.get("duration_ms"),
            quality_score=data.get("quality_score"),
            quality_band=data.get("quality_band"),
            mx_provider=data.get("mx_provider"),
            is_free_mailbox=data.get("is_free_mailbox"),
            signals=signals,
            credit_charged=data.get("credit_charged"),
            credit_skip_reason=data.get("credit_skip_reason"),
            state=data.get("state"),
            reason=data.get("reason"),
            score=data.get("score"),
            free=data.get("free"),
            role=data.get("role"),
            disposable=data.get("disposable"),
            accept_all=data.get("accept_all"),
            mailbox_full=data.get("mailbox_full"),
            smtp_provider=data.get("smtp_provider"),
            did_you_mean=data.get("did_you_mean"),
            domain=data.get("domain"),
            user=data.get("user"),
            mx_record=data.get("mx_record"),
            duration=data.get("duration"),
            test_mode=data.get("test_mode"),
        )

    def is_deliverable(self) -> bool:
        """True when ``state == "deliverable"``."""
        return self.state == "deliverable"

    def is_risky(self) -> bool:
        """True when ``state == "risky"``."""
        return self.state == "risky"

    def is_valid(self) -> bool:
        """True when ``status == "valid"``."""
        return self.status == "valid"


@dataclass
class BulkJob:
    """Handle returned by ``verify_bulk`` (HTTP 202, live mode).

    In test mode, ``verify_bulk`` returns HTTP 200 with inlined ``results``
    instead of a job handle — see ``sdks/CONTRACT.md`` section 11. This
    model accommodates both shapes: ``results`` is populated only in the
    test-mode case, and ``job_id``/``id`` are ``None`` in that case.
    """

    job_id: int | None = None
    id: str | None = None
    email_count: int | None = None
    status: str | None = None
    message: str | None = None
    credits_used: int | float | None = None

    # Test-mode-only fields (see CONTRACT §11)
    test_mode: bool | None = None
    results: list[VerifyResult] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BulkJob:
        results_raw = data.get("results") or []
        results = [VerifyResult.from_dict(r) for r in results_raw]
        job_id = data.get("job_id")
        return cls(
            job_id=job_id,
            id=data.get("id") if data.get("id") is not None else (
                str(job_id) if job_id is not None else None
            ),
            email_count=data.get("email_count"),
            status=data.get("status"),
            message=data.get("message"),
            credits_used=data.get("credits_used"),
            test_mode=data.get("test_mode"),
            results=results,
        )


NON_TERMINAL_STATUSES = frozenset({"queued", "pending", "processing"})
TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})


@dataclass
class JobStatus:
    """Job status from ``get_job(id)`` — the ``jobResource`` envelope.

    The API response is enveloped as ``{"job": {...}}``; callers get this
    model already unwrapped from the ``job`` key by the client.
    """

    id: str | int | None = None
    status: str | None = None
    total_emails: int | None = None
    processed_emails: int | None = None
    progress_pct: int | float | None = None
    summary: dict[str, Any] | None = None
    queued_at: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    duration_seconds: int | float | None = None
    credits_consumed: int | float | None = None
    error_message: str | None = None
    created_at: str | None = None
    file_upload: Any = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> JobStatus:
        # Tolerate callers passing either the enveloped {"job": {...}} body
        # or an already-unwrapped job dict.
        job_raw = data.get("job")
        job: dict[str, Any] = job_raw if isinstance(job_raw, dict) else data
        return cls(
            id=job.get("id"),
            status=job.get("status"),
            total_emails=job.get("total_emails"),
            processed_emails=job.get("processed_emails"),
            progress_pct=job.get("progress_pct"),
            summary=job.get("summary"),
            queued_at=job.get("queued_at"),
            started_at=job.get("started_at"),
            completed_at=job.get("completed_at"),
            duration_seconds=job.get("duration_seconds"),
            credits_consumed=job.get("credits_consumed"),
            error_message=job.get("error_message"),
            created_at=job.get("created_at"),
            file_upload=job.get("file_upload"),
        )

    def is_terminal(self) -> bool:
        return self.status in TERMINAL_STATUSES


@dataclass
class JobResultRow:
    """Per-email row from ``get_job_results`` — same vocabulary as VerifyResult."""

    result: VerifyResult

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> JobResultRow:
        return cls(result=VerifyResult.from_dict(data))


@dataclass
class DailyQuota:
    limit: int | None = None
    used: int | None = None
    remaining: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DailyQuota:
        return cls(
            limit=data.get("limit"),
            used=data.get("used"),
            remaining=data.get("remaining"),
        )


@dataclass
class Plan:
    name: str | None = None
    code: str | None = None
    billing_period: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Plan:
        return cls(
            name=data.get("name"),
            code=data.get("code"),
            billing_period=data.get("billing_period"),
        )


@dataclass
class Usage:
    """Account usage from ``get_usage()`` — credits + plan + daily quota."""

    credits_balance: int | float | None = None
    plan: Plan | None = None
    daily_quota: DailyQuota | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Usage:
        plan_raw = data.get("plan")
        quota_raw = data.get("daily_quota")
        return cls(
            credits_balance=data.get("credits_balance"),
            plan=Plan.from_dict(plan_raw) if isinstance(plan_raw, dict) else None,
            daily_quota=(
                DailyQuota.from_dict(quota_raw) if isinstance(quota_raw, dict) else None
            ),
        )


@dataclass
class Page:
    """Generic paginated list envelope."""

    items: list[dict[str, Any]] = field(default_factory=list)
    page: int | None = None
    per_page: int | None = None
    total: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any], items_key: str = "data") -> Page:
        items = data.get(items_key)
        if items is None:
            items = data.get("items") or []
        meta_raw = data.get("meta")
        meta: dict[str, Any] = meta_raw if isinstance(meta_raw, dict) else data
        return cls(
            items=list(items),
            page=meta.get("current_page") or meta.get("page"),
            per_page=meta.get("per_page"),
            total=meta.get("total"),
        )
