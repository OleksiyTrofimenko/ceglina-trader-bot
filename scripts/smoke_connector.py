"""Smoke test for the Binance connector.

Talks to Binance Testnet end-to-end (no mocks). Verifies clock drift between
local machine and the exchange, then pulls 5 recent 4h candles for BTC/USDT.

Run from the project root:

    .venv/Scripts/python.exe scripts/smoke_connector.py

Exit codes: 0 on success, 1 on any failure.
"""

from __future__ import annotations

import sys
import time
from datetime import UTC, datetime
from pathlib import Path

# Allow `python scripts/smoke_connector.py` from project root by ensuring the
# repo root is on sys.path before importing first-party modules.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from loguru import logger  # noqa: E402

from config import Settings  # noqa: E402
from connector import BinanceConnector  # noqa: E402

SMOKE_SYMBOL = "BTC/USDT"
SMOKE_TIMEFRAME = "4h"
SMOKE_LIMIT = 5


def _format_candle(candle: list[float]) -> str:
    ts_ms, open_, high, low, close, volume = candle
    ts = datetime.fromtimestamp(ts_ms / 1000, tz=UTC)
    return (
        f"[{ts.strftime('%Y-%m-%d %H:%M UTC')} | "
        f"o={open_:.2f} h={high:.2f} l={low:.2f} c={close:.2f} v={volume:.4f}]"
    )


def main() -> int:
    settings = Settings.from_env()
    connector = BinanceConnector(settings)

    local_before_ms = int(time.time() * 1000)
    server_time_ms = connector.fetch_time()
    local_after_ms = int(time.time() * 1000)
    local_mid_ms = (local_before_ms + local_after_ms) // 2
    drift_ms = server_time_ms - local_mid_ms
    sign = "+" if drift_ms >= 0 else "-"
    sys.stdout.write(
        f"server_time={server_time_ms} local_mid={local_mid_ms} "
        f"drift={sign}{abs(drift_ms)}ms (|drift|={abs(drift_ms)}ms)\n"
    )

    candles = connector.fetch_ohlcv(SMOKE_SYMBOL, SMOKE_TIMEFRAME, limit=SMOKE_LIMIT)
    sys.stdout.write(f"\nLast {len(candles)} candles for {SMOKE_SYMBOL} {SMOKE_TIMEFRAME}:\n")
    for candle in candles:
        sys.stdout.write(f"  {_format_candle(candle)}\n")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        logger.exception("smoke_connector_failed error_type={t}", t=type(exc).__name__)
        raise SystemExit(1) from exc
