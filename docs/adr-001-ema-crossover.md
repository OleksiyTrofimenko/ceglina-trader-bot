# ADR-001: Why EMA crossover for the demo bot

**Status:** Accepted
**Date:** 2026-04-30
**Decision-maker:** Oleksii (advised by quant-researcher)

## Context

We are in Phase 1 of the project: a demo bot on Binance Testnet, BTC/USDT, 4h timeframe. The objective is operational — prove that the full pipeline (data, signal, sizing, order placement, stops, state recovery, monitoring, alerts) runs reliably for weeks without manual intervention. We need *some* signal generator to drive that pipeline, and it should be the simplest defensible one.

## Five-question hypothesis check

### 1. Economic intuition
Weak. The story is "trends persist on 4h crypto due to slow information diffusion and behavioural momentum, and a 50/200 EMA cross filters noise." In a market as liquid and over-studied as BTC/USDT spot, that edge — if it ever existed — is largely arbitraged away. A naive long-only MA crossover here is closer to "noise + structural long-bias of BTC" than to a real anomaly. We accept the strategy for Phase 1 *despite* this, not because of it: the goal is infrastructure, not alpha.

### 2. Falsifiability
- **Operational rejection:** any of — missed signal, missed stop placement, state desync vs exchange, unhandled exception crashing the loop, double-orders, position size violating the 1%-risk rule.
- **Strategic rejection (informational):** out-of-sample (paper + testnet) net-of-cost expectancy worse than buy-and-hold BTC over the same window AND Sharpe < 0.3 over a 100+ trade sample. That is the bar for "this signal is strictly worse than doing nothing."

### 3. Sample size
Backtest window proposal: 2019-01-01 to 2026-04-30 (~7.3 years, ~16,000 4h candles). Historical 50/200 EMA crosses on BTC 4h fire roughly every 4-8 weeks per direction; long-only that is on the order of 50-100 round-trip trades. **Below the 100-trade threshold for any confident statistical claim.** We treat backtest metrics as directional, not significant.

### 4. Degrees of freedom
Tunable knobs: fast EMA period, slow EMA period, stop %, TP %, timeframe, pair, long/short toggle, entry filter (none), exit logic (reverse cross vs TP/SL race). Eight knobs against ~50-100 trades = severe overfitting surface. **Commitment:** parameters are frozen at (50, 200, 2%, 4%, 4h, BTC/USDT, long-only) before the backtest is run. No in-sample reoptimization. If the result is bad, we accept it; we do not search for a "better" parameter set on the same data.

### 5. Regime dependency
Works (historically): sustained directional trends with low chop, e.g. BTC 2020-Q4 through 2021-Q1, 2023-Q4 through 2024-Q1. Fails: range-bound, mean-reverting, or high-volatility whipsaw regimes — every cross is a fakeout, every stop gets clipped. 2018, mid-2019, and most of 2022 are textbook killers for this strategy. Long-only on a 7-year window biased toward BTC's secular rise will flatter the result; we should look at returns conditional on regime, not just the headline.

## What "success" and "failure" mean

**Operational success (Phase 1, primary):**
- Bot runs unattended for 4+ consecutive weeks on testnet without crash or manual intervention.
- 100% of generated signals result in an order attempt; 100% of filled entries have a live stop on the exchange within the same loop iteration.
- State file reconciles cleanly with the exchange on every restart (including forced kills).
- All risk limits (1% per trade, 1 concurrent position, 3% daily DD halt) hold under live load.
- Telegram alerts fire on every fill, stop hit, and error; no silent failures in logs.

**Strategic outcome (Phase 1, secondary, informational only):**
- A backtest Sharpe in roughly [-0.5, +1.0] net of fees and 5-10 bps slippage is *consistent* with what a generic long-only MA crossover does on BTC. Inside that band, no conclusion either way.
- A win rate near 30-40% with R:R 1:2 is the normal shape of a trend-following payoff. Do not "fix" it.

**Failure conditions that should trigger reconsideration:**
- Any operational failure mode listed above — fix the bug, do not change the strategy.
- Strategic results too good to be true: backtest **Sharpe > 3**, or win rate > 65%, or max drawdown < 5%, or PnL dominated by 1-2 trades. Each is a strong prior for a bug (look-ahead bias, fee/slippage omission, survivorship in data, off-by-one on signal-vs-fill bar). Stop and audit before believing the number.

## Decision

We adopt EMA(50/200) crossover on BTC/USDT 4h **as a signal source for infrastructure testing**, not as a profit-seeking strategy. Real-money graduation requires a separate strategic evaluation in a later ADR, on a different (and likely more selective) signal.

## Consequences

- Commits us to: freezing the eight strategy parameters above before backtest; accepting whatever number the backtest produces; treating Phase 1 KPIs as operational, not financial.
- Does **not** commit us to: ever trading this strategy with real money. Phase 1 PnL on testnet is not evidence of edge.
- Follow-on ADRs needed before any real-money step:
  - **ADR-002 (backtest methodology):** data source, fee model, slippage assumption, signal-to-fill bar lag, survivorship, walk-forward vs single backtest. To be reviewed by backtest-critic.
  - **ADR-003 (execution model assumptions for live):** order types, partial fills, stop placement semantics on Binance, reconciliation rules, idempotency via clientOrderId.
  - **ADR-004 (graduation criteria from testnet to real money):** minimum paper-trading window, required out-of-sample stats, pre-flight checklist owned by risk-manager.
