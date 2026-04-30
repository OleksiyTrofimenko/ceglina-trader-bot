"""Application configuration.

All tunable parameters and secrets land here as a pydantic v2 model. No magic
numbers elsewhere in the codebase — see CLAUDE.md "Configs through pydantic".

Secrets are loaded from a `.env` file via python-dotenv at import time, then
read off `os.environ` by `Settings.from_env()`. We intentionally do NOT use
pydantic-settings (not pinned in requirements.txt) — the explicit classmethod
makes the env-var contract obvious and easy to monkeypatch in tests.
"""

from __future__ import annotations

import os
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field, SecretStr, field_validator

# Load .env once at import. If the file is missing we silently fall back to
# the real process environment — that is the desired behaviour in CI / prod.
load_dotenv()

TradingMode = Literal["testnet"]


class Settings(BaseModel):
    """Runtime configuration. Immutable after construction."""

    model_config = {"frozen": True}

    binance_api_key: SecretStr = Field(default=SecretStr(""))
    binance_api_secret: SecretStr = Field(default=SecretStr(""))
    telegram_bot_token: SecretStr = Field(default=SecretStr(""))
    telegram_chat_id: str = Field(default="")
    trading_mode: TradingMode = Field(default="testnet")

    @field_validator("trading_mode", mode="before")
    @classmethod
    def _reject_live_mode(cls, value: object) -> object:
        # We refuse `live` explicitly with a pointer to ADR-004 so the user
        # doesn't accidentally promote the bot to real money before graduation.
        # Any *other* invalid value falls through to pydantic's standard
        # Literal-validation error.
        if value == "live":
            raise ValueError(
                "live mode is gated by ADR-004 graduation criteria — "
                "see docs/adr-004-graduation-criteria.md"
            )
        return value

    @classmethod
    def from_env(cls) -> Settings:
        """Construct Settings from environment variables (uppercased field names)."""
        return cls(
            binance_api_key=SecretStr(os.environ.get("BINANCE_API_KEY", "")),
            binance_api_secret=SecretStr(os.environ.get("BINANCE_API_SECRET", "")),
            telegram_bot_token=SecretStr(os.environ.get("TELEGRAM_BOT_TOKEN", "")),
            telegram_chat_id=os.environ.get("TELEGRAM_CHAT_ID", ""),
            trading_mode=os.environ.get("TRADING_MODE", "testnet"),  # type: ignore[arg-type]
        )
