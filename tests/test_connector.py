from __future__ import annotations

import re
from pathlib import Path
from unittest.mock import MagicMock

import ccxt
import pytest

import connector as connector_module
from config import Settings
from connector import BinanceConnector


@pytest.fixture(autouse=True)
def _zero_retry_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make tenacity backoff effectively zero so tests run fast."""
    monkeypatch.setattr(connector_module, "RETRY_WAIT_MIN_SECONDS", 0.0)
    monkeypatch.setattr(connector_module, "RETRY_WAIT_MAX_SECONDS", 0.0)


@pytest.fixture
def settings() -> Settings:
    return Settings(trading_mode="testnet")


def _build_connector(settings: Settings, mock_exchange: MagicMock) -> BinanceConnector:
    # Fresh decorator binding: re-import to pick up monkeypatched wait values
    # for this test only. Decorators are applied at class-definition time, so
    # we instead rebuild the wrapped methods here via the public injection.
    return BinanceConnector(settings=settings, exchange=mock_exchange)


def test_fetch_ohlcv_forwards_kwargs(settings: Settings) -> None:
    mock_exchange = MagicMock()
    expected = [[1, 2.0, 3.0, 1.5, 2.5, 100.0]]
    mock_exchange.fetch_ohlcv.return_value = expected

    conn = _build_connector(settings, mock_exchange)
    result = conn.fetch_ohlcv("BTC/USDT", "4h", since=1700000000000, limit=42)

    mock_exchange.fetch_ohlcv.assert_called_once_with("BTC/USDT", "4h", 1700000000000, 42)
    assert result == expected


def test_fetch_ohlcv_retries_on_network_error_and_succeeds(settings: Settings) -> None:
    mock_exchange = MagicMock()
    expected = [[9, 1.0, 1.0, 1.0, 1.0, 1.0]]
    mock_exchange.fetch_ohlcv.side_effect = [
        ccxt.NetworkError("transient 1"),
        ccxt.NetworkError("transient 2"),
        expected,
    ]

    conn = _build_connector(settings, mock_exchange)
    result = conn.fetch_ohlcv("BTC/USDT", "4h")

    assert mock_exchange.fetch_ohlcv.call_count == 3
    assert result == expected


def test_fetch_ohlcv_does_not_retry_on_bad_symbol(settings: Settings) -> None:
    mock_exchange = MagicMock()
    mock_exchange.fetch_ohlcv.side_effect = ccxt.BadSymbol("no such market")

    conn = _build_connector(settings, mock_exchange)
    with pytest.raises(ccxt.BadSymbol):
        conn.fetch_ohlcv("FOO/BAR", "4h")

    assert mock_exchange.fetch_ohlcv.call_count == 1


def test_fetch_ohlcv_retries_on_rate_limit_exceeded(settings: Settings) -> None:
    mock_exchange = MagicMock()
    expected = [[1, 1.0, 1.0, 1.0, 1.0, 1.0]]
    mock_exchange.fetch_ohlcv.side_effect = [
        ccxt.RateLimitExceeded("slow down"),
        ccxt.RateLimitExceeded("slow down again"),
        expected,
    ]

    conn = _build_connector(settings, mock_exchange)
    result = conn.fetch_ohlcv("BTC/USDT", "4h")

    assert mock_exchange.fetch_ohlcv.call_count >= 2
    assert result == expected


def test_fetch_time_returns_int_from_underlying_call(settings: Settings) -> None:
    mock_exchange = MagicMock()
    mock_exchange.fetch_time.return_value = 1714492800000

    conn = _build_connector(settings, mock_exchange)
    result = conn.fetch_time()

    assert result == 1714492800000
    mock_exchange.fetch_time.assert_called_once_with()


def test_sandbox_mode_enabled_for_testnet(settings: Settings) -> None:
    mock_exchange = MagicMock()
    BinanceConnector(settings=settings, exchange=mock_exchange)
    mock_exchange.set_sandbox_mode.assert_called_once_with(True)


def test_client_order_id_docstring_present() -> None:
    source = Path("connector.py").read_text(encoding="utf-8")
    pattern = re.compile(
        r"deterministic\s*``?clientOrderId``?\s*derived\s+from\s*"
        r"``?\(\s*symbol\s*,\s*side\s*,\s*signal_timestamp_ms\s*,\s*strategy_id\s*\)``?",
        re.IGNORECASE | re.DOTALL,
    )
    assert pattern.search(source), (
        "clientOrderId idempotency docstring is missing or malformed in connector.py — "
        "this guardrail must not be removed."
    )
    assert "Never call" in source and "create_order" in source
