"""Tests for EmailZeno() constructor validation (CONTRACT §1)."""

from __future__ import annotations

import pytest

from emailzeno import EmailZeno


def test_rejects_http_base_url_by_default() -> None:
    with pytest.raises(ValueError, match="https"):
        EmailZeno(api_key="ec_test_EXAMPLE", base_url="http://app.emailzeno.com/api")


def test_allows_http_base_url_with_allow_insecure() -> None:
    client = EmailZeno(
        api_key="ec_test_EXAMPLE",
        base_url="http://localhost:8080/api",
        allow_insecure=True,
    )
    assert client is not None
    client.close()


def test_rejects_empty_api_key() -> None:
    with pytest.raises(ValueError):
        EmailZeno(api_key="")


def test_accepts_https_base_url_by_default() -> None:
    client = EmailZeno(api_key="ec_test_EXAMPLE")
    assert client is not None
    client.close()


def test_context_manager_closes_client() -> None:
    with EmailZeno(api_key="ec_test_EXAMPLE") as client:
        assert client is not None
