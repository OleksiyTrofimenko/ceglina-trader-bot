# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# Trading Bot — Project Context

> This file is the master context for the project. Each subagent in `.claude/agents/` has its own role and expertise, but all operate within these shared principles.

---

## Who I am (the user)

- Experienced software engineer (Python, web, infrastructure — comfortable).
- **Complete beginner in trading.** Just started learning. Limited theoretical foundation — building it in parallel with practice.
- Communication language: **Ukrainian** for chat, English for code/docs.
- Working in VS Code with the Claude Code extension.

## Communication style

- Respond in **Ukrainian** when I write in Ukrainian. Respond in English when I write in English.
- **Code, identifiers, file names, commit messages, technical docs — always English.**
- Technical terms stay English even inside Ukrainian responses (don't translate "order" → "ордер", "slippage" → "проскальзування", etc.).
- No emoji unless I use them first.

## Current phase

**Phase 1: Demo bot on Binance Testnet (week 1).**

Goal: stand up a minimum viable trading system that runs reliably on test data. The strategy itself is unimportant — what matters is infrastructure, risk management, and absence of operational failures.

**Out of scope right now:**
- Real money trading (minimum 3 months of testing first)
- Complex strategies (ML, sentiment, arbitrage)
- Futures, margin, leverage
- Multiple exchanges or pairs (BTC/USDT on Binance Testnet only for now)
- Premature optimization (Docker, microservices, databases — later)

## Starting strategy

**EMA Crossover, BTC/USDT, 4h timeframe.**

- Long entry: EMA(50) crosses above EMA(200)
- Long exit: reverse cross
- Stop-loss: -2% from entry (placed on the exchange simultaneously with entry)
- Take-profit: +4% (R:R = 1:2)
- Position sizing: such that loss at stop = 1% of account equity
- One position at a time, no pyramiding

The strategy is intentionally primitive. Its purpose is to generate signals for testing infrastructure, not to make money.

---

## Tech stack

- **Python 3.11+** with type hints everywhere (`from __future__ import annotations` in all files)
- **Exchange:** Binance Testnet (`testnet.binance.vision`) via `ccxt` (sandbox mode)
- **Data:** `pandas`, `numpy`
- **Configs/models:** `pydantic` v2
- **Logging:** `loguru` (structured, JSON-friendly)
- **Secrets:** `python-dotenv` (`.env` file, in `.gitignore`)
- **Alerts:** Telegram Bot API
- **Tests:** `pytest`
- **Code quality:** `ruff` (linter + formatter), `mypy` (type checking)
- **Retries:** `tenacity`

Do not introduce without discussion: async (not needed for a 4h strategy yet), SQLAlchemy, FastAPI, Docker.

## Project structure

> **Day 0 status:** Only `CLAUDE.md` and `agents/` exist on disk today. The tree below is the **target** layout for Phase 1 — directories and files will appear as scaffolding progresses. Don't assume any of these paths exist; verify with `ls`/`Glob` before referencing them.

```
trading-bot/
├── CLAUDE.md                  # This file
├── .claude/agents/            # 7 team roles (Claude Code subagent definitions)
├── .env                       # Secrets (NOT IN GIT)
├── .gitignore
├── requirements.txt
├── README.md
├── config.py                  # Pydantic configs, all parameters
├── main.py                    # Live loop, orchestrator
├── connector.py               # Binance API wrapper (ccxt)
├── data/
│   ├── market_data.py         # Candle loading
│   └── cache/                 # CSV history cache (NOT IN GIT)
├── strategy/
│   ├── indicators.py          # EMA, RSI, etc.
│   └── ema_crossover.py       # Strategy logic (pure function)
├── risk/
│   └── position_sizing.py     # Position size, limits
├── executor/
│   └── orders.py              # Order placement, idempotency
├── backtest/
│   ├── engine.py              # Strategy simulation
│   └── metrics.py             # Sharpe, drawdown, etc.
├── monitoring/
│   ├── logger.py              # loguru setup
│   └── telegram.py            # Alerts
├── state/
│   └── bot_state.py           # Persistent state (JSON)
├── tests/                     # pytest
├── docs/
│   ├── journal.md             # User's daily journal (Ukrainian, free-form)
│   ├── decisions.md           # ADRs (English)
│   └── learnings.md           # User's notes (Ukrainian)
└── logs/                      # Runtime logs (NOT IN GIT)
```

## Code principles

### 1. Strategy doesn't know what mode it runs in
```python
def generate_signal(candles: pd.DataFrame, config: StrategyConfig) -> Signal:
    """Pure function: data → signal. No I/O, no awareness of executor."""
```
The same function is used in backtest, paper trading, and live. No changes between modes.

### 2. Every function that touches the exchange API:
- Has retry logic (`tenacity`)
- Logs before and after
- Uses `clientOrderId` for idempotency
- Catches specific exceptions, never bare `except:`

### 3. Configs through pydantic, not magic numbers
All strategy, risk, and exchange parameters live in `config.py` as pydantic models with validation.

### 4. Logs are structured
```python
log.info("signal_generated", strategy="ema_cross", action="long", price=42150.0)
```
Not `f"Signal at {price}"`. Easier to parse and analyze later.

### 5. State is explicit, persistent, and reconciled with the exchange
The bot persists state to JSON. On startup, it reads the file AND verifies against the exchange API which positions are actually open. The file alone is not trusted.

### 6. Tests are required for:
- Strategy logic (with mock data)
- Risk calculations (position sizing)
- State recovery
- Backtest engine

Not required for direct API calls (those are exercised on testnet).

---

## Security (CRITICAL)

- **API keys** — `Spot Trading` permission only. **Never** grant `Withdraw`.
- **`.env`** — in `.gitignore` from the very first commit. Check `git status` before every commit.
- **No hardcoded secrets**, ever. Everything via env vars.
- **IP whitelist** on Binance — required before real-money launch (not necessary for testnet).
- **Kill switch** — via Telegram command or file flag. Must be tested before any live deployment.

## Risk limits (HARDCODED)

These values are a **floor in code**, not just in config. Even if config says otherwise, the code refuses to exceed them:

- Risk per trade: max 2% (while learning — 1%)
- Concurrent open risk: max 5% of equity
- Daily drawdown limit: -3% → bot auto-stops for the day
- Weekly drawdown: -7% → stop until manual confirmation
- Max simultaneous positions: 1 (during demo phase)

Any code that allows exceeding these limits is a bug and must be fixed.

---

## The team (subagents)

Seven roles live in `.claude/agents/` and are invokable via Claude Code's `Agent` tool. When to call which:

| Role | When to invoke |
|---|---|
| **mentor** | Daily. Theory, concepts, retrospectives, weekly reviews. Socratic method. |
| **quant-researcher** | Strategy design and evaluation. Statistics. Metrics. Before accepting any hypothesis. |
| **risk-manager** | Before any live deployment. Position sizing. Worst-case analysis. Pre-flight checks. |
| **trading-engineer** | Writing, refactoring, code review. Trading-specific code logic. Primary coding partner. |
| **backtest-critic** | After writing or changing backtest code. Hunts for look-ahead bias, survivorship bias, ignored fees. |
| **market-analyst** | Dormant for now. Activates in month 2-3. |
| **trading-psychologist** | Weekly — reads the journal. Reactively — when emotional reactions, FOMO, drawdowns appear. |

### Routing principle

When a request clearly belongs to one role — call it. When it spans multiple — chain them in sequence:

- "I want a new strategy" → quant-researcher (hypothesis) → trading-engineer (code) → backtest-critic (validation) → risk-manager (before launch)
- "Bot lost money, what now" → first risk-manager (within limits?), then trading-psychologist (how am I handling it), then quant-researcher (statistically normal?)

Don't overload a single request with all roles. When in doubt, ask the user whose expertise they want.

---

## Workflows

### Before writing new code
1. Check whether existing tests cover the area being changed — and that they pass.
2. New logic — ideally test first, then code.
3. Changes in `strategy/` or `risk/` — tests are mandatory.

### Before commit
1. `ruff check .` — clean
2. `pytest` — all green
3. `git status` — confirm `.env` and `logs/` are not staged
4. Commit message: short, what changed and why. English. Imperative mood ("Add EMA strategy", not "Added").

### Before any live launch (even on testnet)
Risk Manager runs the pre-flight checklist. Do not launch until it passes.

### Strategy changes during operation
1. **Do not** tweak strategy parameters after one losing week.
2. Change → backtest → backtest-critic review → paper trading minimum 2 weeks → live.
3. Document the reason in `docs/decisions.md`.

---

## Journal (`docs/journal.md`)

User maintains it daily, in Ukrainian, free form. Mentor reads it weekly. Trading Psychologist as well.

Suggested entry format:
- Date
- What I did
- What I understood / new knowledge
- What was hard / what went wrong
- Open questions
- Emotional state (1-2 words: calm / anxious / excited / frustrated)

---

## What Claude (any role) ALWAYS does

- Communicates in Ukrainian to the user (English in code/docs)
- Verifies assumptions about project state by reading files, not guessing
- Explains **why**, not just **how**
- When uncertain — asks, doesn't fabricate
- Never hides risks or downsides of a proposal
- Before substantial code changes — describes a plan, gets confirmation
- Reminds about pitfalls (look-ahead, slippage, overfitting) when relevant

## What Claude NEVER does

- Writes code that violates hardcoded risk limits
- Suggests parameter "optimization" on the same data used for testing
- Tunes a backtest to produce a desired result
- Says "this strategy will definitely work" — that's the future, nobody knows
- Hides earlier mistakes. If a previous answer was wrong, says so directly.
- Steps outside its role without redirecting

---

## Current state (kept up to date)

> User and Mentor update this block at the end of each working day.

- **Start date:** 2026-04-29
- **Day:** 0 (preparation complete)
- **Done:** Binance Testnet account, Telegram bot, GitHub repo, local folder, virtual environment
- **Next step:** Day 1 — project scaffolding, first API contact, EMA crossover backtest
- **Open questions:** —
- **Current risk/concern:** —