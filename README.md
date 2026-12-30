# Midwest Natural Gas & Energy Procurement Paper Desk

A clean, leak-free, automated **paper-trading & hedging desk for Natural Gas** modeled after how an energy management firm like **Avant Energy** (Minneapolis) helps municipal utilities and large energy users manage fuel-cost risk.

**Zero paid data. Pure Python stdlib. Works out of the box with no API keys.**

## Quick Start

```bash
# Run the walk-forward backtest + Promotion Gate experiment log + daily pipeline + dashboard build
PYTHONPATH=src python3 -m desk.pipeline --offline-seed

# Run the live pipeline (uses free FRED + Open-Meteo feeds; EIA when EIA_API_KEY is set; NNG Risk Brief)
PYTHONPATH=src python3 -m desk.pipeline

# Run tests (anti-leakage, friction, HTTP retry)
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Open `docs/index.html` (or `docs/overview.html`) in a browser to explore the dark-desk dashboard.

## Data Sources & API Keys

| Feed | Source | API Key Required? | Fallback When Missing/Offline |
|---|---|---|---|
| Henry Hub Spot (`DHHNGSP`) | FRED public CSV | No | Seeded/cached history (`data/snapshots/`) |
| Lower 48 & Midwest Storage | EIA Open Data API v2 | Yes (`EIA_API_KEY`, free) | Seasonal neutral / cached snapshot |
| Midwest HDD/CDD Weather | Open-Meteo API | No | Seeded/cached history (`data/snapshots/`) |
| Pipeline Notices / OFOs | Northern Natural Gas (NNG) | No | `UNKNOWN` Risk Brief banner (never fails run) |

## Core Rules
- **Strict anti-leakage:** Decision cutoff is **11:00 AM CT**. Every feature must be published strictly *before* the cutoff.
- **Forward-only walk-forward backtests:** No random shuffles.
- **Realistic friction:** Conservative `$0.04/MMBtu` round-trip hedge execution/basis cost on traded hedge volume.
- **Promotion Gate:** Ideas live in `reports/experiments/*.json` and stay offline unless they beat the champion on risk-adjusted metrics **both overall and with the single biggest outlier month removed**.
- **Freeze & incubate:** Once live data feeds are wired up, freeze the models and collect 30–60 real daily runs before tuning.

## Dashboard Pages (`docs/`)
- `overview.html` — Static, interview-ready walkthrough (never churned by daily runs)
- `index.html` — Live Cockpit (auto-rebuilt daily)
- `champion.html` — Champion one-pager & anti-leakage feature sheet
- `research.html` — Backtest charts, Promotion Gate rules, & `reports/experiments/*.json` log
- `models.html` — Plain-English guide to P10/P50/P90 forecasts, risk controls, simulator, & glossary

## Automation
`.github/workflows/daily_desk.yml` runs on weekdays at `:17` past the hour (off-peak minute) via GitHub Actions, rebuilds the live pages, and commits only changed data/dashboard files (leaving `docs/overview.html` untouched).
