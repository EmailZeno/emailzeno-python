"""Shared pytest fixtures for the emailzeno SDK test suite."""

from __future__ import annotations

import time

import pytest

from emailzeno import EmailZeno

FAKE_API_KEY = "ec_test_EXAMPLE"
BASE_URL = "https://app.emailzeno.com/api"


@pytest.fixture(autouse=True)
def _no_real_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip real backoff delays so retry tests run fast.

    `emailzeno._http` does `import time` at module scope, so patching the
    `time.sleep` attribute on the shared `time` module object (found via
    `sys.modules`) affects the same call the transport layer makes.
    """
    monkeypatch.setattr(time, "sleep", lambda _seconds: None)


@pytest.fixture
def client() -> EmailZeno:
    return EmailZeno(api_key=FAKE_API_KEY, base_url=BASE_URL, max_retries=2)
