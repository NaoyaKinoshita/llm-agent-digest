import json
import logging
from collections.abc import Iterator

import pytest
import structlog

from common.log import configure_logging


@pytest.fixture(autouse=True)
def _restore_structlog() -> Iterator[None]:
    before = structlog.get_config()
    yield
    structlog.configure(**before)


def _log_error(caplog: pytest.LogCaptureFixture) -> dict[str, str]:
    configure_logging("common")
    with caplog.at_level(logging.INFO):
        structlog.get_logger("common.test").error("failed")
    return json.loads(caplog.messages[-1])


def test_CloudRunでは重大度を付け_時刻をJSTにする(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    monkeypatch.setenv("K_SERVICE", "a2a-okaki")
    log = _log_error(caplog)
    assert log["severity"] == "ERROR"
    assert log["timestamp"].endswith("+09:00")


def test_手元では時刻をUTCのままにする(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    monkeypatch.delenv("K_SERVICE", raising=False)
    log = _log_error(caplog)
    assert "severity" not in log
    assert log["timestamp"].endswith("Z")
