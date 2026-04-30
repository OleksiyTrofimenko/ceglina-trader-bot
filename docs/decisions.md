# Architecture Decision Records

Each ADR is one decision, one file. This page is the index.

| #   | Title                                  | Status   | Owed before                                                  |
| --- | -------------------------------------- | -------- | ------------------------------------------------------------ |
| 001 | [Why EMA crossover for the demo bot](adr-001-ema-crossover.md) | Accepted | —                                                            |
| 002 | [Backtest methodology](adr-002-backtest-methodology.md)         | TODO     | any EMA crossover backtest result is treated as evidence     |
| 003 | [Execution model](adr-003-execution-model.md)                   | TODO     | the first testnet order is placed                            |
| 004 | [Graduation criteria (testnet → real)](adr-004-graduation-criteria.md) | TODO     | any real-money deployment                                    |

## Conventions

- Filename: `adr-NNN-short-slug.md`, lowercase, hyphenated.
- Status values: `Proposed`, `Accepted`, `Superseded by ADR-XXX`, `Deprecated`, `TODO` (stub).
- One ADR = one decision. Don't bundle.
- ADRs are append-only. To change a decision, write a new ADR that supersedes the old one; do not edit history.
