# Finance Dashboard

A personal finance management web app: track spending, budgets, investments (stocks/crypto), loans, savings goals, and taxes. FastAPI backend + React/Vite/TypeScript frontend, backed by a local SQLite database.

## Stack

- **Backend** (`api/`): FastAPI, wrapping `DataManager` (`src/data_manager.py`) and its domain repositories (`src/repositories/`) over a SQLite database (`Database/finance_data.db`).
- **Frontend** (`frontend/`): React + Vite + TypeScript + Tailwind, talking to the API through `frontend/src/api/client.ts` via Vite's dev proxy.

## Running it

```powershell
.\start-dev.ps1
```

First run installs `api/.venv` and `frontend/node_modules` automatically (skip with `-SkipInstall` on later runs). This starts:
- API at `http://127.0.0.1:8000` (interactive docs at `/docs`)
- Frontend at `http://localhost:3000`

```powershell
.\stop-dev.ps1
```

Stops both and cleans up their process trees. Logs for each run land in `Logs/api-dev.log` / `Logs/api-dev.err.log` and `Logs/frontend-dev.log` / `Logs/frontend-dev.err.log`.

## Features

- **Home**: net worth overview, budget tracking by category, spending analysis
- **Transactions**: manual entry, CSV import with source labeling/history/gap detection, custom categories
- **Investments**: stock holdings and discovery (Yahoo Finance via `yfinance`), crypto holdings and discovery (CoinGecko), portfolios
- **Savings**: multiple savings accounts/goals with balances and growth tracking
- **Loans**: mortgages, auto loans, student loans — balances, rates, payoff timelines
- **Taxes**: federal/state/city tax estimation across one or more jobs per year (e.g. a job change mid-year in a new state), combined and per-job breakdowns
- **Forecast**: projected net worth based on current trends

## Repository layout

```
FinanceDashboard/
├── api/                     # FastAPI backend
│   ├── main.py              # Route definitions
│   ├── auth.py              # AuthManager (register/login/MFA — not yet enforced on data routes)
│   ├── models.py            # Pydantic request/response models
│   └── requirements.txt
├── frontend/                # React/Vite/TS web UI
│   └── src/
│       ├── pages/           # One file per route
│       ├── components/      # Generic UI primitives
│       └── api/client.ts    # Fetch wrapper
├── src/                     # Shared backend logic (used only by api/, no UI code here)
│   ├── data_manager.py      # Facade over the repositories below
│   ├── repositories/        # One module per domain (transactions, loans, tax, etc.)
│   ├── database_schema.py   # Centralized table/column/migration definitions
│   ├── tax_calculator.py    # Pure tax-math functions used by the tax API routes
│   ├── stock_cache.py / crypto_cache.py   # Market data caching
│   └── constants.py, Logger.py, technical_indicators.py, api_keys.py
├── Database/finance_data.db # SQLite database (gitignored)
├── start-dev.ps1 / stop-dev.ps1
└── CLAUDE.md                # Architecture notes for AI-assisted development
```

See `CLAUDE.md` for architecture details, known gaps, and development patterns.

## Known gaps

- Auth isn't enforced on data routes yet — `get_current_user` exists but nothing outside `/api/auth/*` depends on it.
- Password hashing is hand-rolled SHA256+salt, not bcrypt/scrypt/argon2 — fine for local single-user use, not for anything internet-facing.
- No automated test suite yet.
- No packaged build — this runs via `uvicorn`/`vite dev` locally; there's no installer/executable.
