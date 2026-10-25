# Finance Dashboard - Claude Skills File

This file contains information about the repository structure, architecture, and development patterns for the Finance Dashboard application.

## Project Overview

**Purpose:** Personal finance management web app for tracking spending, budgets, investments (stocks/crypto), loans, savings goals, and taxes.

**Technology Stack:**
- FastAPI backend (`api/`) wrapping `DataManager` (`src/data_manager.py`) with a REST API
- React + Vite + TypeScript + Tailwind frontend (`frontend/`), talking to the API via Vite's dev proxy
- SQLite database (`Database/finance_data.db`), accessed through `src/data_manager.py` and the per-domain repository mixins in `src/repositories/`

**Target Platform:** Runs locally via `start-dev.ps1` (Windows; `uvicorn` + `vite dev` under the hood, so it's portable to macOS/Linux too, just untested there).

## Branch Situation

- **`main`** / **`custom_tkinter`** — an older pure-Tkinter desktop app. Not touched by this branch; if you need that codebase, switch branches.
- **`react_refactor`** (this branch) — the FastAPI + React web app described below. The Tkinter UI (`src/tabs/`, `src/dashboard.py`, etc.) that used to coexist with it on this branch has been removed entirely; `src/` now contains only backend logic shared by `api/`.

## Repository Structure

```
FinanceDashboard/
├── api/                          # FastAPI backend
│   ├── main.py                   # Route definitions, wraps DataManager
│   ├── auth.py                   # AuthManager - register/login/MFA (not wired to data routes)
│   ├── models.py                 # Pydantic request/response models
│   └── requirements.txt
├── frontend/                     # React/Vite/TS web UI
│   └── src/
│       ├── pages/                # One file per route
│       ├── components/           # Generic UI primitives (Input, Select, Button, Modal, ...)
│       ├── api/client.ts         # Hand-written fetch wrapper, no auth header
│       └── types/
├── src/                          # Shared backend logic only - no UI code lives here anymore
│   ├── data_manager.py           # Thin facade composed from the repositories/ mixins below
│   ├── database_schema.py        # Centralized table/column/index/migration definitions
│   ├── tax_calculator.py         # Pure tax-math functions (brackets, FICA, state/city rates)
│   ├── repositories/              # One mixin module per domain - see below
│   ├── stock_cache.py / crypto_cache.py   # Market data caching, imported directly by api/main.py
│   ├── technical_indicators.py
│   ├── constants.py, Logger.py
│   └── api_keys.py               # Gitignored, holds a RapidAPI key - currently unused (the
│                                  # Tkinter-only cost-of-living feature that used it was removed
│                                  # and has no React equivalent yet)
├── Database/finance_data.db      # SQLite database (gitignored)
├── start-dev.ps1 / stop-dev.ps1   # Launch/stop both servers for local dev
└── README.md
```

## Architecture Patterns

### 1. Repository Pattern
`DataManager` (`src/data_manager.py`) holds only schema bootstrap (`__init__`, `get_connection`, `init_database` and its migration helpers). Every domain's CRUD lives in its own mixin under `src/repositories/` (`transactions.py`, `loans.py`, `tax.py`, `import_history.py`, etc.), composed into `DataManager` via multiple inheritance. When adding a new domain:
1. Add table(s) to `src/database_schema.py` (`TABLES` dict, `TABLE_CREATION_ORDER`, `INDEXES` as needed)
2. Add a new `XyzMixin` class in `src/repositories/xyz.py` with the domain's CRUD methods
3. Import it and add it to `DataManager`'s base classes in `src/data_manager.py`
4. Add routes in `api/main.py` that call the new `DataManager` methods and reshape the result
5. Add a page/section in `frontend/src/pages/` calling the new routes through `frontend/src/api/client.ts`

Business/domain math that isn't pure data access (e.g. tax brackets) lives in its own module (`src/tax_calculator.py`) rather than inside a repository mixin, and is called directly from the API route - this is deliberate, see "Known Architecture Issues" below.

### 2. API Route Pattern
Routes in `api/main.py` are grouped by domain with `# ====` section headers, call `DataManager`/repository methods close to directly, and reshape the result into the Pydantic response models defined in `api/models.py`. Request bodies use Pydantic models (`TransactionCreate`, `TaxJobCreate`, `ImportConfirmRequest`, etc.) for validation.

### 3. Frontend Data Fetching
Pages use `@tanstack/react-query` (`useQuery`/`useMutation`/`useQueries`) against `frontend/src/api/client.ts`, which is a thin typed `fetch` wrapper (see `api.tax.*`, `api.importSources.*` for recent examples). No Redux/Zustand. Mutations invalidate the relevant query keys on success rather than manually patching cached state.

## Database Schema Overview

The SQLite database (`Database/finance_data.db`) contains 30+ tables. Centrally defined in `src/database_schema.py`.

**Core Tables:**
- `transactions` - Income/expense records (description lives on `transaction_types`, not here)
- `budgets` - Monthly budget limits by category
- `transaction_types` / `custom_categories` - Transaction categories
- `possessions` - Physical assets (cars, property)
- `investments` - Investment accounts

**Investment Tables:**
- `stock_holdings`, `stock_transactions`, `crypto_holdings`, `crypto_transactions`
- `stock_cache`/`stock_securities`/`stock_price_history` etc., `crypto_cache`/`crypto_price_history` etc. - cached market data

**Tax Tables:**
- `tax_years` - Year-level settings: filing status, dependents, standard/itemized deduction, IRA contributions, other credits (applies once per return, not per job)
- `tax_jobs` - One row per job held during a tax year (FK to `tax_years`, `ON DELETE CASCADE`), so a mid-year move to a new state/employer is just a second row: label, state, city, salary, bonus, retirement/HSA contributions
- `tax_data` - **Deprecated**, superseded by the two tables above (which support more than one job per year). Left in place, unused, purely as the source for a one-time migration (`TaxMixin.migrate_legacy_tax_data`, run automatically from `init_database`) of whatever was previously entered.

**Import Tracking Tables:**
- `import_sources` - Labeled sources for CSV imports (e.g. "Capital One"), with a `source_type` (`credit_card`/`income_statement`/`other`)
- `import_history` - One row per imported file: source, filename, sha256 `file_hash` (for re-import detection), row count, and the date range derived from the file's own transaction dates (used for gap detection between consecutive imports of the same source)

**Other Tables:**
- `loans`, `savings_accounts`, `subscriptions`, `portfolios`, `user_profile`

## Known Architecture Issues in `data_manager.py`

`DataManager` is a facade composed of per-domain repository mixins (`src/repositories/`), used by `api/main.py`. Specific things to know before adding to it:

- **SQL injection via string formatting**, not parameter binding, in a few methods that take free-text user input (transaction description/notes): `update_transaction`, `update_all_similar_transactions`, `get_transaction`. (Most other methods correctly use `?` placeholders - these are the exceptions, not the pattern.) Fix opportunistically when touching these methods; don't copy their pattern elsewhere.
- **No connection pooling or WAL mode.** `get_connection()` opens a fresh `sqlite3.connect()` per call with no `journal_mode=WAL` and no busy timeout. `api/main.py` holds a long-lived shared `DataManager` across FastAPI's request threads, so concurrent writes can hit `database is locked` under load.
- **Stock and crypto logic is duplicated nearly 1:1** between `src/stock_cache.py`/`src/crypto_cache.py` (imported directly by `api/main.py` for live market-data routes) and the DB-backed `src/repositories/stock_price_cache.py`/`crypto_price_cache.py` mixins. A generic asset-type-parameterized cache would remove most of this.
- When adding a schema change that a prior table's rows need migrating into (like the `tax_data` → `tax_years`/`tax_jobs` split), prefer a one-time repository method that no-ops once the new table has rows, called from `init_database`, over trying to `ALTER TABLE`/rebuild in SQLite - see `TaxMixin.migrate_legacy_tax_data` for the pattern. Don't use `INSERT OR REPLACE` on a table that has dependent rows via `ON DELETE CASCADE` elsewhere - it deletes-then-reinserts (new `id`), which cascades and wipes the dependents. `TaxMixin.save_tax_year` does an explicit `SELECT`-then-`UPDATE`/`INSERT` for exactly this reason.

## External API Integrations

### Yahoo Finance (yfinance)
Stock prices, historical data, company info - used by `api/main.py`'s `/api/stocks/*` routes via `src/stock_cache.py`.

### CoinGecko API
Cryptocurrency prices and market data - used by `api/main.py`'s `/api/crypto/*` routes via `src/crypto_cache.py`.

### RapidAPI Cost of Living
Was used by the now-removed Tkinter cost-of-living tab. `src/api_keys.py` still holds the key (gitignored, never committed - keep it that way) but nothing currently calls it; there's no React equivalent yet.

## Known Gaps (web app)

- **Auth is not actually enforced.** `api/auth.py`'s `AuthManager` (register/login/MFA) is real, but `get_current_user` in `api/main.py` is only called from the `/api/auth/*` routes themselves - no data route (`/api/transactions`, `/api/loans`, etc.) depends on it, and the frontend never attaches an `Authorization` header. Anyone who can reach the API has full read/write access regardless of login state.
- **Password hashing is hand-rolled SHA256+salt** (`api/auth.py: hash_password`), not bcrypt/scrypt/argon2. Fine for a local single-user tool today, not fine if this ever becomes internet-facing.
- **Net worth / forecast projections are recomputed client-side** in `frontend/src/pages/Forecast.tsx` instead of calling a shared endpoint (there is no `/api/forecast`); loan amortization is similarly duplicated between `frontend/src/pages/Loans.tsx` and `src/data_manager.py`.
- No tests, no error boundaries in the React app.
- No packaged build - this runs via `uvicorn`/`vite dev` locally; there's no installer/executable (the old PyInstaller build was Tkinter-only and was removed along with it).

## Development

```powershell
.\start-dev.ps1          # first run: installs api/.venv + frontend/node_modules
.\start-dev.ps1 -SkipInstall   # subsequent runs
.\stop-dev.ps1
```

API at `http://127.0.0.1:8000` (docs at `/docs`), frontend at `http://localhost:3000`. Logs in `Logs/api-dev.log` / `Logs/api-dev.err.log` and `Logs/frontend-dev.log` / `Logs/frontend-dev.err.log`. `start-dev.ps1` refuses to start if `.dev-pids.json` points at still-alive processes, and cleans up the file itself if those processes have already exited.

### Common Gotcha: Sum Operations Over Mixed Dicts

When dealing with dictionaries that contain metadata keys alongside numeric ones:
```python
# Wrong - fails if dict has non-numeric values mixed in
total = sum(data.values())

# Correct - explicit numeric keys
expense_keys = ['rent', 'groceries', 'transportation']
total = sum(data.get(k, 0) for k in expense_keys)
```

## Testing

No automated test suite yet, for either the API or the frontend. Manual testing: run `start-dev.ps1`, exercise the relevant page in the browser, and check `Logs/api-dev.err.log` for tracebacks.

## Important Notes

- All file paths on the Python side use `get_data_path()`/`get_app_base_path()` (`src/data_manager.py`) for portability; `api/main.py` resolves the DB path explicitly against `Database/finance_data.db` relative to the repo root rather than relying on `cwd`.
- `src/api_keys.py` holds a live RapidAPI key and is correctly gitignored; it has never been committed. Keep it that way - don't `git add -f` it or paste its contents into commits/PRs.
