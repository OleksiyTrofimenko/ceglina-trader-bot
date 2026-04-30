"""Binance exchange connector.

Thin wrapper around `ccxt.binance` providing structured logging, retries on
transient errors, and a strict surface area: only read-only methods needed
for Block 2 (`fetch_ohlcv`, `fetch_time`).

Idempotency contract for future order methods (DO NOT REMOVE)
-------------------------------------------------------------
Future order methods (`place_order`, `cancel_order` — added in a later
block) will require a deterministic ``clientOrderId`` derived from
``(symbol, side, signal_timestamp_ms, strategy_id)``. The same logical
signal MUST always produce the same ``clientOrderId`` so retries are
idempotent on the exchange side. Never call ``exchange.create_order``
without a ``clientOrderId``.

This is a future-self instruction: when you wire up order placement, the
retry policy below will silently double-submit unless every call carries
a stable client-side ID. The matching test in tests/test_connector.py
guards this docstring against accidental deletion.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, TypeVar

import ccxt
from loguru import logger
from tenacity import (
    RetryCallState,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_random_exponential,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from config import Settings

T = TypeVar("T")

# Retry policy knobs. Class-level so tests can monkeypatch them to zero
# for fast execution without disabling retry behaviour itself.
RETRY_MAX_ATTEMPTS = 5
RETRY_WAIT_MIN_SECONDS = 1.0
RETRY_WAIT_MAX_SECONDS = 10.0

# Transient ccxt errors — worth retrying.
RETRYABLE_EXCEPTIONS: tuple[type[BaseException], ...] = (
    ccxt.NetworkError,
    ccxt.RateLimitExceeded,
    ccxt.ExchangeNotAvailable,
    ccxt.RequestTimeout,
)


def _log_retry(retry_state: RetryCallState) -> None:
    exc = retry_state.outcome.exception() if retry_state.outcome else None
    fn = retry_state.fn
    method_name = getattr(fn, "__name__", "unknown") if fn is not None else "unknown"
    logger.warning(
        "api_call_retry method={method} attempt={attempt} error_type={error_type}",
        event="api_call_retry",
        method=method_name,
        attempt=retry_state.attempt_number,
        error_type=type(exc).__name__ if exc else None,
    )


def _retry(fn: Callable[..., T]) -> Callable[..., T]:
    """Apply the project-standard tenacity retry policy."""
    decorator = retry(
        retry=retry_if_exception_type(RETRYABLE_EXCEPTIONS),
        stop=stop_after_attempt(RETRY_MAX_ATTEMPTS),
        wait=wait_random_exponential(min=RETRY_WAIT_MIN_SECONDS, max=RETRY_WAIT_MAX_SECONDS),
        before_sleep=_log_retry,
        reraise=True,
    )
    return decorator(fn)


class BinanceConnector:
    """Read-only Binance wrapper. Order placement lives in a later block."""

    def __init__(self, settings: Settings, exchange: ccxt.Exchange | None = None) -> None:
        self._settings = settings
        if exchange is not None:
            # Dependency-injection path used by tests.
            self._exchange = exchange
        else:
            self._exchange = ccxt.binance(
                {
                    "apiKey": settings.binance_api_key.get_secret_value(),
                    "secret": settings.binance_api_secret.get_secret_value(),
                    "enableRateLimit": True,
                }
            )
        if settings.trading_mode == "testnet":
            self._exchange.set_sandbox_mode(True)

    @property
    def exchange(self) -> ccxt.Exchange:
        """Access underlying ccxt instance (for advanced introspection only)."""
        return self._exchange

    @_retry
    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        since: int | None = None,
        limit: int = 500,
    ) -> list[list[float]]:
        """Fetch raw OHLCV candles. Returns ccxt's list-of-lists unchanged."""
        logger.info(
            "api_call_start method=fetch_ohlcv symbol={symbol} timeframe={timeframe} "
            "since={since} limit={limit}",
            event="api_call_start",
            method="fetch_ohlcv",
            symbol=symbol,
            timeframe=timeframe,
            since=since,
            limit=limit,
        )
        started = time.perf_counter()
        try:
            result: list[list[float]] = self._exchange.fetch_ohlcv(symbol, timeframe, since, limit)
        except RETRYABLE_EXCEPTIONS:
            # Let tenacity handle the retry; bubble up so the decorator sees it.
            raise
        except (
            ccxt.AuthenticationError,
            ccxt.BadSymbol,
            ccxt.BadRequest,
            ccxt.InvalidOrder,
            ccxt.PermissionDenied,
        ) as exc:
            logger.error(
                "api_call_failed method=fetch_ohlcv error_type={error_type} error_msg={error_msg}",
                event="api_call_failed",
                method="fetch_ohlcv",
                error_type=type(exc).__name__,
                error_msg=str(exc),
            )
            raise
        duration_ms = (time.perf_counter() - started) * 1000.0
        logger.info(
            "api_call_done method=fetch_ohlcv duration_ms={duration_ms:.2f} n_rows={n_rows}",
            event="api_call_done",
            method="fetch_ohlcv",
            duration_ms=duration_ms,
            n_rows=len(result),
        )
        return result

    @_retry
    def fetch_time(self) -> int:
        """Return Binance server time in milliseconds since epoch."""
        logger.info(
            "api_call_start method=fetch_time",
            event="api_call_start",
            method="fetch_time",
        )
        started = time.perf_counter()
        try:
            server_time: int = self._exchange.fetch_time()
        except RETRYABLE_EXCEPTIONS:
            raise
        except (
            ccxt.AuthenticationError,
            ccxt.BadSymbol,
            ccxt.BadRequest,
            ccxt.InvalidOrder,
            ccxt.PermissionDenied,
        ) as exc:
            logger.error(
                "api_call_failed method=fetch_time error_type={error_type} error_msg={error_msg}",
                event="api_call_failed",
                method="fetch_time",
                error_type=type(exc).__name__,
                error_msg=str(exc),
            )
            raise
        duration_ms = (time.perf_counter() - started) * 1000.0
        logger.info(
            "api_call_done method=fetch_time duration_ms={duration_ms:.2f}",
            event="api_call_done",
            method="fetch_time",
            duration_ms=duration_ms,
        )
        return server_time
