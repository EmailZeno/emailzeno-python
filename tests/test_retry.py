"""Tests for GET-only retry policy (CONTRACT §5)."""

from __future__ import annotations

import httpx
import pytest
import respx

from emailzeno import EmailZeno, EmailZenoError, ServiceUnavailableError
from tests.conftest import BASE_URL, FAKE_API_KEY


@respx.mock
def test_get_retries_on_503_then_succeeds() -> None:
    call_count = 0

    def responder(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            return httpx.Response(503, json={"message": "unavailable"})
        return httpx.Response(200, json={"ok": True, "credits_balance": 100})

    respx.get(f"{BASE_URL}/v1/ping").mock(side_effect=responder)

    client = EmailZeno(api_key=FAKE_API_KEY, base_url=BASE_URL, max_retries=3)
    result = client.ping()

    assert call_count == 3
    assert result["ok"] is True


@respx.mock
def test_get_exhausts_retries_and_raises() -> None:
    call_count = 0

    def responder(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(503, json={"message": "unavailable"})

    respx.get(f"{BASE_URL}/v1/ping").mock(side_effect=responder)

    client = EmailZeno(api_key=FAKE_API_KEY, base_url=BASE_URL, max_retries=2)
    with pytest.raises(ServiceUnavailableError):
        client.ping()

    assert call_count == 3  # initial attempt + 2 retries


@respx.mock
def test_get_does_not_retry_other_4xx() -> None:
    call_count = 0

    def responder(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(404, json={"message": "not found"})

    respx.get(f"{BASE_URL}/v1/jobs/999").mock(side_effect=responder)

    client = EmailZeno(api_key=FAKE_API_KEY, base_url=BASE_URL, max_retries=3)
    with pytest.raises(EmailZenoError):
        client.get_job(999)

    assert call_count == 1


@respx.mock
def test_get_retries_on_429() -> None:
    call_count = 0

    def responder(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        if call_count < 2:
            return httpx.Response(429, headers={"Retry-After": "0"}, json={"message": "slow down"})
        return httpx.Response(200, json={"ok": True})

    respx.get(f"{BASE_URL}/v1/ping").mock(side_effect=responder)

    client = EmailZeno(api_key=FAKE_API_KEY, base_url=BASE_URL, max_retries=2)
    result = client.ping()

    assert call_count == 2
    assert result["ok"] is True
