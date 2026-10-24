# Finance Dashboard - Claude Skills File

This file contains information about the repository structure, architecture, and development patterns for the Finance Dashboard application.

## Project Overview

**Purpose:** Personal finance management application for tracking spending, budgets, investments (stocks/crypto), loans, savings goals, and taxes.

**Technology Stack:**
- Python 3.x with Tkinter/ttkbootstrap for GUI (`src/`) — the original desktop app
- SQLite database for data persistence, accessed through `src/data_manager.py`
- FastAPI backend (`api/`) that wraps `DataManager` with a REST API (branch `react_refactor` only — see below)
- React + Vite + TypeScript + Tailwind frontend (`frontend/`), talking to the FastAPI backend (branch `react_refactor` only)
- PyInstaller for building the standalone Tkinter executable
- Matplotlib for charts and visualizations (Tkinter app only; the React frontend charts independently)

**Target Platform:** Windows (primary), macOS (secondary)

## Branch Situation (read this first)

This repo is mid-rewrite and the branches diverge meaningfully — check `git status`/`git branch -vv` before assuming which codebase you're in:

- **`main`** / **`custom_tkinter`** — the pure Tkinter desktop app described in most of this document. No `api/` or `frontend/` directories.
- **`react_refactor`** — adds a FastAPI backend (`api/`) and a React web frontend (`frontend/`) *on top of* the unchanged `src/` Tkinter code. Both UIs currently read/write the same `finance_data.db` through the same `DataManager`. `main` reverted an earlier attempt at this refactor ("Revert 'latest before refactor'"), so this is not yet merged back and should be treated as an active experiment, not the trunk.

The sections below describe `src/` (applies to all branches) first, then a dedicated section for the `api/`/`frontend/` layer (`react_refactor` only).

## Repository Structure

```
FinanceDashboard/
├── src/                          # Main source code
│   ├── finance_dashboard_main.py # Application entry point
│   ├── dashboard.py              # Main dashboard with tab notebook
│   ├── data_manager.py           # Database operations (SQLite)
│   ├── loading_screen.py         # Startup loading screen
│   ├── scaling.py                # DPI/scaling manager
│   ├── Logger.py                 # Logging utilities
│   ├── constants.py              # App-wide constants
│   ├── utils.py                  # Shared utility functions
│   ├── tutorial.py               # First-run tutorial system
│   ├── api_keys.py               # API key configuration
│   ├── stock_cache.py            # Stock data caching
│   ├── crypto_cache.py           # Crypto data caching
│   └── tabs/                     # Tab modules (see below)
├── api/                          # FastAPI backend (react_refactor branch only)
│   ├── main.py                   # Route definitions, wraps DataManager
│   ├── auth.py                   # AuthManager - register/login/MFA (not wired to data routes)
│   ├── models.py                 # Pydantic request/response models
│   └── requirements.txt          # Separate from root requirements.txt — not merged
├── frontend/                     # React/Vite/TS web UI (react_refactor branch only)
│   └── src/
│       ├── pages/                # One file per route; several are large god-components
│       ├── components/           # Generic UI primitives
│       ├── api/client.ts         # Hand-written fetch wrapper, no auth header
│       └── types/
├── build.py                      # PyInstaller build script (Tkinter app only)
├── build.bat                     # Windows build batch file
├── requirements.txt              # Python dependencies (Tkinter app only)
├── FinanceDashboard.spec         # PyInstaller spec (Windows)
├── FinanceDashboard_macos.spec   # PyInstaller spec (macOS)
└── README.md                     # User documentation
```

## Tab Module Structure

Each tab follows a consistent pattern in `src/tabs/`:

```
tabs/
├── home/                    # Home section
│   ├── home_tab.py         # Net worth overview, charts
│   ├── spending_tab.py     # Transaction history, spending analysis
│   └── budget_tab.py       # Budget management
├── investments/             # Investment tracking
│   ├── stock_holdings_tab.py    # Current stock positions
│   ├── stock_summary_tab.py     # Portfolio summary
│   ├── stock_discovery_tab.py   # Research new stocks
│   ├── stock_management_tab.py  # Add/edit stock holdings
│   ├── portfolio_data_tab.py    # Portfolio data management
│   └── crypto_discovery_tab.py  # Crypto research
├── taxes/                   # Tax planning
│   ├── taxes_tab.py        # Tax calculator
│   └── cost_of_living_tab.py # City cost comparison
├── savings/                 # Savings goals
│   └── savings_tab.py      # Goal tracking
├── loans/                   # Loan management
│   └── loans_tab.py        # Loan tracking
├── forecast/                # Financial forecasting
│   └── forecast_tab.py     # Future projections
├── data/                    # Data management
│   ├── input_tab.py        # Manual transaction entry
│   └── import_tab.py       # CSV/file imports
├── profile/                 # User settings
│   ├── profile_tab.py      # Personal info
│   ├── settings_tab.py     # App settings
│   └── categories_tab.py   # Transaction categories
└── unused/                  # Deprecated/experimental tabs
```

## Architecture Patterns

### 1. Tab Base Pattern
All tabs inherit from a common structure:
```python
class SomeTab:
    def __init__(self, parent, data_manager, logger=None):
        self.parent = parent
        self.data_manager = data_manager
        self.logger = logger or Logger.get_logger()
        self._create_widgets()

    def _create_widgets(self):
        # Build UI components
        pass

    def refresh(self, cache_only=False):
        # Reload data and update display
        pass
```

### 2. Background Threading Pattern
Heavy operations use background threads to keep UI responsive:
```python
def _do_heavy_work(self):
    self._show_loading()
    thread = threading.Thread(target=self._background_task, daemon=True)
    thread.start()

def _background_task(self):
    try:
        result = self._fetch_data()
        self.parent.after(0, lambda: self._update_ui(result))
    except Exception as e:
        self.parent.after(0, lambda: self._show_error(str(e)))
```

### 3. Cancellable Operations Pattern
Long-running operations support cancellation:
```python
self._operation_cancelled = False

def _on_cancel(self):
    self._operation_cancelled = True

def _background_work(self):
    for i, item in enumerate(items):
        if self._operation_cancelled:
            break
        # Process item
```

### 4. Data Manager Pattern
All database operations go through `DataManager`:
```python
# Get data
df = self.data_manager.get_transactions_df()
budgets = self.data_manager.get_budgets()

# Save data
self.data_manager.add_transaction(date, desc, amount, category)
self.data_manager.update_budget(category, amount)
```

## Database Schema Overview

The SQLite database (`finance_data.db`) contains 20+ tables:

**Core Tables:**
- `transactions` - Income/expense records
- `budgets` - Monthly budget limits by category
- `categories` - Transaction categories
- `possessions` - Physical assets (cars, property)
- `investments` - Investment accounts

**Investment Tables:**
- `stock_holdings` - Stock positions
- `stock_transactions` - Buy/sell history
- `crypto_holdings` - Crypto positions
- `crypto_transactions` - Crypto trades
- `stock_data_cache` - Cached market data
- `crypto_data_cache` - Cached crypto data

**Other Tables:**
- `loans` - Loan tracking
- `savings_goals` - Savings targets
- `recurring_transactions` - Scheduled transactions
- `profile` - User profile data
- `settings` - App configuration

## Known Architecture Issues in `data_manager.py`

`DataManager` (`src/data_manager.py`) is a single 5,400-line class with ~193 methods covering every domain (transactions, loans, savings, subscriptions, portfolios, stock/crypto cache, profile, tax). It's used unchanged by both the Tkinter app and the FastAPI layer. Specific things to know before adding to it:

- **SQL injection via string formatting**, not parameter binding, in a few methods that take free-text user input (transaction description/notes): `update_transaction`, `update_all_similar_transactions`, `get_transaction`. (Most other methods correctly use `?` placeholders — these are the exceptions, not the pattern.) Fix opportunistically when touching these methods; don't copy their pattern elsewhere.
- **No connection pooling or WAL mode.** `get_connection()` opens a fresh `sqlite3.connect()` per call with no `journal_mode=WAL` and no busy timeout. This was fine with a single Tkinter process; now that `api/main.py` holds a long-lived shared `DataManager` across FastAPI's request threads, concurrent writes (e.g. Tkinter app + browser tab open at once) can hit `database is locked`.
- **Stock and crypto logic is duplicated nearly 1:1** — `calculate_stock_technicals`/`calculate_crypto_technicals`, separate SMA/RSI implementations, parallel `stock_cache.py`/`crypto_cache.py` caching classes. A generic asset-type-parameterized cache would remove most of this.
- **Business/domain math lives inside the data-access class** — loan/savings interest calculations, subscription due-date recurrence, and technical indicators are computed inside `DataManager` rather than a separate service layer, making them harder to reuse (e.g. the frontend reimplements loan amortization instead of calling into this logic).
- If/when this gets refactored: the natural split is one repository class per domain (transactions, loans, savings, subscriptions, profile/categories, portfolios) plus one unified security-price-cache class for stock+crypto, with `DataManager` kept as a thin facade that delegates to them so the ~40+ existing call sites in `src/tabs/` and `api/main.py` don't need a flag-day rewrite. A small shared `db.py` helper (WAL mode, bound-parameter `update_fields()`/`fetch_df()` helpers) would close the injection/locking issues above without committing to a full SQLAlchemy migration — SQLAlchemy+Alembic is worth it later only if this becomes a real multi-user service, not for the current single-file SQLite use case.

## External API Integrations

### Yahoo Finance (yfinance)
- Stock prices, historical data, company info
- Used in: `stock_discovery_tab.py`, `stock_holdings_tab.py`

### CoinGecko API
- Cryptocurrency prices and market data
- Used in: `crypto_discovery_tab.py`, `crypto_cache.py`

### RapidAPI Cost of Living
- City cost comparison data
- Used in: `cost_of_living_tab.py`
- Requires API key in `api_keys.py`

## Web Rewrite Layer (`api/` + `frontend/`, `react_refactor` branch)

`api/main.py` is a FastAPI app that constructs one module-level `DataManager` (pointed at the root `finance_data.db`, not the Tkinter app's AppData copy) and exposes it as REST routes, grouped by domain (transactions, savings accounts, loans, assets, subscriptions, portfolios, stock/crypto holdings, budgets, categories, dashboard summary, import/export, stock & crypto market data, auth). It does not introduce a service layer — routes call `DataManager` methods almost directly and reshape the result.

`frontend/` is a near-complete React app (react-query for data fetching, no Redux/Zustand) with one page per nav section, hitting the API through `frontend/src/api/client.ts` via Vite's dev proxy (`frontend/vite.config.ts`) to `localhost:8000`.

**Known gaps in this layer, worth knowing before building on it further:**
- **Auth is not actually enforced.** `api/auth.py`'s `AuthManager` (register/login/MFA) is real, but `get_current_user` in `api/main.py` is only called from the `/api/auth/*` routes themselves — no data route (`/api/transactions`, `/api/loans`, etc.) depends on it, and the frontend never attaches an `Authorization` header. Anyone who can reach the API has full read/write access regardless of login state.
- **Password hashing is hand-rolled SHA256+salt** (`api/auth.py: hash_password`), not bcrypt/scrypt/argon2. Fine for a local single-user tool today, not fine if this ever becomes internet-facing.
- **Financial math is duplicated between Python and TypeScript** and can drift: loan amortization is implemented independently in `frontend/src/pages/Loans.tsx` and `src/data_manager.py` (loan balance methods); net worth / forecast projections are recomputed client-side in `frontend/src/pages/Forecast.tsx` instead of calling a shared endpoint (there is no `/api/forecast`).
- **The PyInstaller build has not been updated at all** for this stack — `build.py`, the `.spec` files, and `requirements.txt`/`requirements-build.txt` have no reference to `api/`, `frontend/`, `fastapi`, or `uvicorn`. There is currently no packaged way to ship the web version; it only runs via `uvicorn`/`vite dev` locally.
- No tests, no error boundaries in the React app, and no root README documentation for how to run `api/` + `frontend/` together.

## Key Development Patterns

### Adding a New Tab
1. Create `src/tabs/section/new_tab.py`
2. Implement `__init__`, `_create_widgets`, `refresh`
3. Export in `src/tabs/section/__init__.py`
4. Import and add to notebook in `src/dashboard.py`

### Working with Charts
Uses matplotlib with tkinter backend:
```python
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
fig, ax = plt.subplots()
canvas = FigureCanvasTkAgg(fig, parent)
canvas.get_tk_widget().pack()
```

### Caching Strategy
- Stock/crypto data cached in SQLite
- Cache checked before API calls
- `cache_only=True` parameter skips network requests
- Cache expiration based on `last_updated` timestamps

### Logging
```python
from Logger import Logger
logger = Logger.get_logger()
logger.info("Message")
logger.debug("Debug info")
logger.exception("Error occurred", exception)
```

## Build Process

### Development
```bash
cd src
python finance_dashboard_main.py
```

### Production Build (Windows)
```bash
python build.py
# or
build.bat
```

### Production Build (macOS)
```bash
pyinstaller FinanceDashboard_macos.spec
```

## Common Tasks

### Fix Type Errors in Sum Operations
When dealing with dictionaries that contain metadata keys (like `_data_source`):
```python
# Wrong - will fail if dict has non-numeric values
total = sum(data.values())

# Correct - explicit numeric keys
expense_keys = ['rent', 'groceries', 'transportation']
total = sum(data.get(k, 0) for k in expense_keys)
```

### State Average Calculations
For unknown cities, calculate averages from known cities in the same state:
```python
def _get_state_average_costs(self, state: str) -> Dict:
    state_cities = [costs for key, costs in CITY_AVG_COSTS.items()
                    if key.endswith(f", {state}")]
    if not state_cities:
        return NATIONAL_AVG_COSTS.copy()
    # Calculate averages...
```

### Adding Refresh Progress
```python
def _update_refresh_progress(self, current: int, total: int):
    pct = int((current / total) * 100)
    self.loading_label.config(text=f"Loading... {current}/{total} ({pct}%)")
    self.progress_bar['value'] = pct
```

## Testing

Currently no automated test suite anywhere in the repo — Tkinter app, FastAPI backend, or React frontend. Manual testing approach for the Tkinter app:
1. Run application: `python src/finance_dashboard_main.py`
2. Navigate through all tabs
3. Test CRUD operations on transactions, budgets, etc.
4. Verify charts render correctly
5. Test with sample data in `tutorial_sample_data.csv`

## Important Notes

- All file paths use `get_data_path()` or `get_resource_path()` for portability
- The app stores data in user's AppData folder (Windows) or equivalent
- Loading screen uses frame overlay pattern, not separate window
- Tab refresh operations support `cache_only` parameter for fast startup
- Always use `self.parent.after(0, callback)` to update UI from background threads
- `src/tabs/unused/` (`asset_tab.py`, `visualization_tab.py`, `timeline_tab.py`, `analysis_tab.py`, ~4,000 lines total) is not imported anywhere outside itself — confirmed dead code, not just "deprecated"
- `src/api_keys.py` holds a live RapidAPI key and is correctly gitignored; it has never been committed. Keep it that way — don't `git add -f` it or paste its contents into commits/PRs
