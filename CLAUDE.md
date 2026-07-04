# Finance Dashboard - Claude Skills File

This file contains information about the repository structure, architecture, and development patterns for the Finance Dashboard application.

## Project Overview

**Purpose:** Personal finance management desktop application for tracking spending, budgets, investments (stocks/crypto), loans, savings goals, and taxes.

**Technology Stack:**
- Python 3.x with Tkinter/ttkbootstrap for GUI
- SQLite database for data persistence
- PyInstaller for building standalone executables
- Matplotlib for charts and visualizations

**Target Platform:** Windows (primary), macOS (secondary)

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
├── build.py                      # PyInstaller build script
├── build.bat                     # Windows build batch file
├── requirements.txt              # Python dependencies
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

Currently no automated test suite. Manual testing approach:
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
