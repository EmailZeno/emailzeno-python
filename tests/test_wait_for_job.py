"""Tests for EmailZeno.wait_for_job() (CONTRACT §6)."""

from __future__ import annotations

import httpx
import pytest
import respx

from emailzeno import EmailZeno, EmailZenoError
from tests.conftest import BASE_URL


def _job_response(status: str) -> httpx.Response:
    return httpx.Response(200, json={"job": {"id": 1, "status": status, "total_emails": 10}})


@respx.mock
def test_wait_for_job_returns_on_completed(
    client: EmailZeno, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("time.sleep", lambda _s: None)
    call_count = 0

    def responder(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return _job_response("processing" if call_count < 3 else "completed")

    respx.get(f"{BASE_URL}/v1/jobs/1").mock(side_effect=responder)

    result = client.wait_for_job(1, poll_interval=0.01, timeout=5)

    assert result.status == "completed"
    assert call_count == 3


@respx.mock
def test_wait_for_job_raises_on_failed(client: EmailZeno) -> None:
    respx.get(f"{BASE_URL}/v1/jobs/1").mock(return_value=_job_response("failed"))

    with pytest.raises(EmailZenoError, match="failed"):
        client.wait_for_job(1, poll_interval=0.01, timeout=5)


@respx.mock
def test_wait_for_job_raises_on_cancelled(client: EmailZeno) -> None:
    respx.get(f"{BASE_URL}/v1/jobs/1").mock(return_value=_job_response("cancelled"))

    with pytest.raises(EmailZenoError, match="cancelled"):
        client.wait_for_job(1, poll_interval=0.01, timeout=5)


@respx.mock
def test_wait_for_job_honors_timeout(client: EmailZeno, monkeypatch: pytest.MonkeyPatch) -> None:
    """A job stuck in 'processing' forever must raise once the timeout elapses,
    never hang indefinitely."""
    respx.get(f"{BASE_URL}/v1/jobs/1").mock(return_value=_job_response("processing"))

    fake_time = [0.0]

    def fake_monotonic() -> float:
        return fake_time[0]

    def fake_sleep(seconds: float) -> None:
        fake_time[0] += seconds

    monkeypatch.setattr("time.monotonic", fake_monotonic)
    monkeypatch.setattr("time.sleep", fake_sleep)

    with pytest.raises(EmailZenoError, match="Timed out"):
        client.wait_for_job(1, poll_interval=1, timeout=3)


def test_wait_for_job_rejects_non_positive_poll_interval(client: EmailZeno) -> None:
    with pytest.raises(ValueError):
        client.wait_for_job(1, poll_interval=0, timeout=5)


def test_wait_for_job_rejects_non_positive_timeout(client: EmailZeno) -> None:
    with pytest.raises(ValueError):
        client.wait_for_job(1, poll_interval=1, timeout=0)
