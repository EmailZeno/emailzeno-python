"""Tests for EmailZeno.verify() and EmailZeno.verify_bulk()."""

from __future__ import annotations

import httpx
import pytest
import respx

from emailzeno import EmailZeno, EmailZenoError, ValidationError
from tests.conftest import BASE_URL, FAKE_API_KEY


@respx.mock
def test_verify_happy_path(client: EmailZeno) -> None:
    respx.post(f"{BASE_URL}/v1/verify").mock(
        return_value=httpx.Response(
            200,
            json={
                "email": "someone@example.com",
                "status": "valid",
                "flags": [],
                "smtp_code": 250,
                "smtp_message": "OK",
                "mx_host": "mx.example.com",
                "duration_ms": 120,
                "quality_score": 92,
                "quality_band": "excellent",
                "mx_provider": "google",
                "is_free_mailbox": False,
                "signals": [{"key": "syntax", "label": "Syntax OK", "kind": "ok"}],
                "credit_charged": 1,
                "credit_skip_reason": None,
                "state": "deliverable",
                "reason": "accepted_email",
                "score": 92,
            },
        )
    )

    result = client.verify("someone@example.com")

    assert result.email == "someone@example.com"
    assert result.status == "valid"
    assert result.state == "deliverable"
    assert result.is_deliverable() is True
    assert result.is_valid() is True
    assert result.signals[0].key == "syntax"


@respx.mock
def test_verify_test_mode_reduced_shape(client: EmailZeno) -> None:
    """§11: ec_test_ keys return a reduced field set; extra fields must be None."""
    respx.post(f"{BASE_URL}/v1/verify").mock(
        return_value=httpx.Response(
            200,
            json={
                "email": "someone@example.com",
                "status": "valid",
                "flags": [],
                "smtp_code": 250,
                "smtp_message": "OK",
                "mx_host": "mx.example.com",
                "duration_ms": 5,
                "test_mode": True,
                "credit_charged": 0,
                "credit_skip_reason": "test_mode",
            },
        )
    )

    result = client.verify("someone@example.com")

    assert result.test_mode is True
    assert result.status == "valid"
    # Fields absent in test mode must be None, not raise.
    assert result.quality_score is None
    assert result.quality_band is None
    assert result.mx_provider is None
    assert result.is_free_mailbox is None
    assert result.signals == []
    assert result.state is None


def test_verify_rejects_empty_email(client: EmailZeno) -> None:
    with pytest.raises(ValueError):
        client.verify("")


@respx.mock
def test_verify_does_not_retry_on_503() -> None:
    """CONTRACT §5: verify is credit-mutating and must NEVER auto-retry."""
    call_count = 0

    def responder(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(503, json={"message": "engine unavailable"})

    respx.post(f"{BASE_URL}/v1/verify").mock(side_effect=responder)

    client = EmailZeno(api_key=FAKE_API_KEY, base_url=BASE_URL, max_retries=3)
    with pytest.raises(EmailZenoError):
        client.verify("someone@example.com")

    assert call_count == 1, "verify() must not be retried on 503"


@respx.mock
def test_verify_does_not_retry_on_timeout() -> None:
    call_count = 0

    def responder(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        raise httpx.ReadTimeout("timed out", request=request)

    respx.post(f"{BASE_URL}/v1/verify").mock(side_effect=responder)

    client = EmailZeno(api_key=FAKE_API_KEY, base_url=BASE_URL, max_retries=3)
    with pytest.raises(EmailZenoError):
        client.verify("someone@example.com")

    assert call_count == 1, "verify() must not be retried on timeout"


@respx.mock
def test_verify_bulk_does_not_retry_on_503() -> None:
    call_count = 0

    def responder(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(503, json={"message": "engine unavailable"})

    respx.post(f"{BASE_URL}/v1/verify/bulk").mock(side_effect=responder)

    client = EmailZeno(api_key=FAKE_API_KEY, base_url=BASE_URL, max_retries=3)
    with pytest.raises(EmailZenoError):
        client.verify_bulk(["a@example.com", "b@example.com"])

    assert call_count == 1, "verify_bulk() must not be retried on 503"


@respx.mock
def test_verify_bulk_live_mode_returns_job_handle(client: EmailZeno) -> None:
    respx.post(f"{BASE_URL}/v1/verify/bulk").mock(
        return_value=httpx.Response(
            202,
            json={
                "job_id": 42,
                "id": "42",
                "email_count": 2,
                "status": "queued",
                "message": "Job queued",
                "credits_used": 2,
            },
        )
    )

    job = client.verify_bulk(["a@example.com", "b@example.com"])

    assert job.job_id == 42
    assert job.status == "queued"
    assert job.results == []
    assert job.test_mode is None


@respx.mock
def test_verify_bulk_test_mode_inlines_results(client: EmailZeno) -> None:
    """§11: test-mode verify_bulk returns HTTP 200 with inlined results, no job_id."""
    respx.post(f"{BASE_URL}/v1/verify/bulk").mock(
        return_value=httpx.Response(
            200,
            json={
                "status": "completed",
                "email_count": 1,
                "results": [
                    {
                        "email": "a@example.com",
                        "status": "valid",
                        "flags": [],
                        "test_mode": True,
                    }
                ],
                "test_mode": True,
            },
        )
    )

    job = client.verify_bulk(["a@example.com"])

    assert job.job_id is None
    assert job.test_mode is True
    assert len(job.results) == 1
    assert job.results[0].email == "a@example.com"


@respx.mock
def test_verify_bulk_splits_csv_string(client: EmailZeno) -> None:
    captured_payload: dict[str, object] = {}

    def responder(request: httpx.Request) -> httpx.Response:
        import json

        nonlocal captured_payload
        captured_payload = json.loads(request.content)
        return httpx.Response(
            202,
            json={"job_id": 1, "email_count": 3, "status": "queued", "credits_used": 3},
        )

    respx.post(f"{BASE_URL}/v1/verify/bulk").mock(side_effect=responder)

    client.verify_bulk("a@example.com, b@example.com,\nc@example.com")

    assert captured_payload["emails"] == [
        "a@example.com",
        "b@example.com",
        "c@example.com",
    ]


def test_verify_bulk_rejects_empty_list(client: EmailZeno) -> None:
    with pytest.raises(ValueError):
        client.verify_bulk([])


def test_verify_bulk_rejects_too_many_emails(client: EmailZeno) -> None:
    with pytest.raises(ValueError):
        client.verify_bulk([f"user{i}@example.com" for i in range(100_001)])


@respx.mock
def test_verify_bulk_server_rejects_string_with_422(client: EmailZeno) -> None:
    """Documents server behavior if the SDK ever sends a raw string (it must not)."""
    error_message = "The emails field must be an array."
    respx.post(f"{BASE_URL}/v1/verify/bulk").mock(
        return_value=httpx.Response(
            422,
            json={"message": error_message, "errors": {"emails": [error_message]}},
        )
    )

    # Force a scenario where normalization would fail to catch it — not
    # reachable via the public API since _normalize_emails always splits
    # strings, but confirms ValidationError parsing works end-to-end.
    with pytest.raises(ValidationError) as exc_info:
        client._http.post("/v1/verify/bulk", json={"emails": "not-an-array"})

    assert "emails" in exc_info.value.errors
