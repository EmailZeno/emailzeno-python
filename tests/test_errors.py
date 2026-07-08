"""Tests for the error taxonomy (CONTRACT §4) mapped from HTTP status codes."""

from __future__ import annotations

import httpx
import pytest
import respx

from emailzeno import (
    AuthenticationError,
    EmailZeno,
    InsufficientCreditsError,
    PermissionError,
    RateLimitError,
    ServiceUnavailableError,
    ValidationError,
)
from tests.conftest import BASE_URL


@respx.mock
def test_401_maps_to_authentication_error(client: EmailZeno) -> None:
    respx.post(f"{BASE_URL}/v1/verify").mock(
        return_value=httpx.Response(401, json={"message": "Invalid API key"})
    )
    with pytest.raises(AuthenticationError) as exc_info:
        client.verify("someone@example.com")
    assert exc_info.value.status == 401


@respx.mock
def test_402_maps_to_insufficient_credits_error(client: EmailZeno) -> None:
    respx.post(f"{BASE_URL}/v1/verify").mock(
        return_value=httpx.Response(
            402, json={"message": "Not enough credits", "required": 1, "balance": 0}
        )
    )
    with pytest.raises(InsufficientCreditsError) as exc_info:
        client.verify("someone@example.com")
    assert exc_info.value.required == 1
    assert exc_info.value.balance == 0


@respx.mock
def test_403_maps_to_permission_error(client: EmailZeno) -> None:
    respx.get(f"{BASE_URL}/v1/autoresponders/connections").mock(
        return_value=httpx.Response(
            403, json={"message": "Missing permission", "code": "missing_permission"}
        )
    )
    with pytest.raises(PermissionError) as exc_info:
        client.autoresponders.list_connections()
    assert exc_info.value.code == "missing_permission"


@respx.mock
def test_422_maps_to_validation_error(client: EmailZeno) -> None:
    respx.post(f"{BASE_URL}/v1/verify").mock(
        return_value=httpx.Response(
            422,
            json={
                "message": "The email field is invalid.",
                "errors": {"email": ["The email field is invalid."]},
            },
        )
    )
    with pytest.raises(ValidationError) as exc_info:
        client.verify("someone@example.com")
    assert exc_info.value.errors == {"email": ["The email field is invalid."]}


@respx.mock
def test_429_maps_to_rate_limit_error_with_retry_after(client: EmailZeno) -> None:
    """verify() is a POST — must surface the 429, not retry it."""
    respx.post(f"{BASE_URL}/v1/verify").mock(
        return_value=httpx.Response(
            429, headers={"Retry-After": "12"}, json={"message": "Too many requests"}
        )
    )
    with pytest.raises(RateLimitError) as exc_info:
        client.verify("someone@example.com")
    assert exc_info.value.retry_after == 12.0


@respx.mock
def test_503_maps_to_service_unavailable_error(client: EmailZeno) -> None:
    respx.post(f"{BASE_URL}/v1/verify").mock(
        return_value=httpx.Response(503, json={"message": "Engine unavailable"})
    )
    with pytest.raises(ServiceUnavailableError):
        client.verify("someone@example.com")


@respx.mock
def test_504_maps_to_service_unavailable_error(client: EmailZeno) -> None:
    respx.post(f"{BASE_URL}/v1/verify").mock(
        return_value=httpx.Response(504, json={"message": "Upstream timeout"})
    )
    with pytest.raises(ServiceUnavailableError):
        client.verify("someone@example.com")
