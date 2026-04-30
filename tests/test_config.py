from __future__ import annotations

import pytest
from pydantic import ValidationError

from config import Settings


def test_from_env_reads_all_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BINANCE_API_KEY", "key-abc")
    monkeypatch.setenv("BINANCE_API_SECRET", "secret-xyz")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "tg-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "12345")
    monkeypatch.setenv("TRADING_MODE", "testnet")

    settings = Settings.from_env()

    assert settings.binance_api_key.get_secret_value() == "key-abc"
    assert settings.binance_api_secret.get_secret_value() == "secret-xyz"
    assert settings.telegram_bot_token.get_secret_value() == "tg-token"
    assert settings.telegram_chat_id == "12345"
    assert settings.trading_mode == "testnet"


def test_live_mode_rejected_with_adr_pointer() -> None:
    with pytest.raises(ValidationError) as exc_info:
        Settings(trading_mode="live")  # type: ignore[arg-type]
    assert "ADR-004" in str(exc_info.value)


def test_testnet_mode_accepted() -> None:
    settings = Settings(trading_mode="testnet")
    assert settings.trading_mode == "testnet"


def test_missing_api_keys_default_to_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "BINANCE_API_KEY",
        "BINANCE_API_SECRET",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID",
        "TRADING_MODE",
    ):
        monkeypatch.delenv(var, raising=False)

    settings = Settings.from_env()

    assert settings.binance_api_key.get_secret_value() == ""
    assert settings.binance_api_secret.get_secret_value() == ""
    assert settings.telegram_bot_token.get_secret_value() == ""
    assert settings.telegram_chat_id == ""
    assert settings.trading_mode == "testnet"


def test_invalid_trading_mode_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(trading_mode="production")  # type: ignore[arg-type]
