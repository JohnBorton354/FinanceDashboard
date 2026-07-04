# Finance Dashboard

A comprehensive personal finance management application built with Python and Tkinter/ttkbootstrap. Track your income, expenses, investments, savings, loans, and more with an intuitive graphical interface.

## Features

### Home Tab
- **Dashboard Overview**: Quick summary of net worth, income, expenses, and savings rate
- **Budget Tracking**: Set monthly/yearly budgets by category with visual progress indicators
- **Spending Analysis**: View spending patterns by category with charts and breakdowns

### Transaction Management
- **Input Tab**: Add income and expense transactions with categories and subcategories
- **Import Tab**: Import transactions from CSV files (bank statements, credit card exports)
- **Categories**: Customize transaction categories with Income, Expense, and Contribution types

### Investments
- **Stock Discovery**: Search and browse S&P 500 stocks and ETFs with real-time data from Yahoo Finance
  - Price charts with multiple time periods (1D, 1W, 1M, 3M, 6M, 1Y, 5Y, Max)
  - Market cap, P/E ratio, sector information
  - Performance tracking with gain/loss indicators
  - Background data refresh with progress indicator and cancel support
- **Stock Holdings**: Track your stock positions with cost basis and gains
- **Portfolio Management**: Organize holdings into portfolios with transaction history (buy/sell)
- **Stock Summary**: Market analysis and portfolio performance overview
- **Crypto Discovery**: Browse and track cryptocurrencies using CoinGecko API
  - Price charts and market cap data
  - Search by name or symbol

### Savings
- Track multiple savings accounts with balances and interest rates
- View total savings and growth over time

### Loans
- Track mortgages, auto loans, student loans, and other debts
- View remaining balances, interest rates, and monthly payments
- Calculate payoff timelines

### Taxes
- **Tax Calculator**: Estimate federal and state income taxes
  - Support for all 50 US states with accurate tax brackets
  - Filing status options (Single, Married Filing Jointly, Head of Household)
  - Deductions (standard or itemized)
  - Pre-tax contributions (401k, HSA, IRA)
- **Cost of Living Comparison**: Compare living costs between any US cities
  - Enter any city/town (uses state averages for unknown cities)
  - Categories: Rent, Groceries, Transportation, Healthcare, Utilities
  - Live rent data from API for accurate estimates
  - Tax comparison between states
  - Calculate equivalent salary needed to maintain lifestyle

### Forecast
- Financial projections based on current income, expenses, and savings
- Visualize net worth growth over time

### Profile & Settings
- User profile with name, location, and financial goals
- Custom category management
- Application settings and preferences

## Installation

### Requirements
- Python 3.10+
- Dependencies listed in `requirements.txt`

### Setup
```bash
# Clone the repository
git clone https://github.com/yourusername/FinanceDashboard.git
cd FinanceDashboard

# Create virtual environment (optional but recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the application
python src/main.py
```

### Building Executable
```bash
# Windows
build.bat

# macOS
python -m PyInstaller FinanceDashboard_macos.spec
```

## Database Schema

The application uses SQLite for local data storage. Database files are stored in the `Database/` directory.

### Core Tables

#### transactions
Stores all income and expense transactions.
```sql
CREATE TABLE transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL,
    amount REAL NOT NULL,
    transaction_type_id INTEGER NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (transaction_type_id) REFERENCES transaction_types(id)
)
```

#### transaction_types
Defines transaction categories and subcategories.
```sql
CREATE TABLE transaction_types (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    description TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL CHECK(type IN ('Income', 'Expense', 'Contribution')),
    category TEXT NOT NULL,
    subcategory TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

#### budgets
Monthly and yearly budget targets by category.
```sql
CREATE TABLE budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    amount REAL NOT NULL,
    period_type TEXT NOT NULL CHECK(period_type IN ('monthly', 'yearly')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(category, period_type)
)
```

### Asset & Liability Tables

#### savings_accounts
```sql
CREATE TABLE savings_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    bank TEXT,
    balance REAL DEFAULT 0,
    interest_rate REAL DEFAULT 0,
    account_type TEXT,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

#### loans
```sql
CREATE TABLE loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    original_amount REAL DEFAULT 0,
    remaining_balance REAL DEFAULT 0,
    interest_rate REAL DEFAULT 0,
    monthly_payment REAL DEFAULT 0,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

#### possessions
Track valuable possessions and their current values.
```sql
CREATE TABLE possessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    purchase_date DATE,
    purchase_price REAL DEFAULT 0,
    current_value REAL DEFAULT 0,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

### Investment Tables

#### portfolios
Group stock/crypto holdings into portfolios.
```sql
CREATE TABLE portfolios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    count_in_networth INTEGER DEFAULT 1,
    cash_balance REAL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

#### stock_holdings
Individual stock positions.
```sql
CREATE TABLE stock_holdings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    shares REAL NOT NULL DEFAULT 0,
    purchase_price REAL DEFAULT 0,
    purchase_date DATE,
    notes TEXT,
    portfolio_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (portfolio_id) REFERENCES portfolios(id)
)
```

#### stock_transactions
Buy/sell transaction history for stocks.
```sql
CREATE TABLE stock_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    holding_id INTEGER,
    symbol TEXT NOT NULL,
    transaction_type TEXT NOT NULL,
    shares REAL NOT NULL,
    price_per_share REAL DEFAULT 0,
    transaction_date DATE,
    portfolio_id INTEGER,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (portfolio_id) REFERENCES portfolios(id)
)
```

#### crypto_holdings
Cryptocurrency positions.
```sql
CREATE TABLE crypto_holdings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coin_id TEXT NOT NULL,
    symbol TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 0,
    purchase_price REAL DEFAULT 0,
    purchase_date DATE,
    notes TEXT,
    portfolio_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (portfolio_id) REFERENCES portfolios(id)
)
```

### Cache Tables (Market Data)

#### stock_securities
Persisted list of tracked securities (S&P 500, ETFs, etc.).
```sql
CREATE TABLE stock_securities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    name TEXT,
    sector TEXT,
    security_type TEXT DEFAULT 'Stock',
    is_sp500 INTEGER DEFAULT 0,
    list_name TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(symbol, list_name)
)
```

#### stock_cache
Registry of tracked stocks with fundamentals.
```sql
CREATE TABLE stock_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT UNIQUE NOT NULL,
    name TEXT,
    sector TEXT,
    industry TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    closed_at TIMESTAMP
)
```

#### stock_price_history
Historical price data for stocks.
```sql
CREATE TABLE stock_price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_id INTEGER NOT NULL,
    date DATE NOT NULL,
    close_price REAL NOT NULL,
    open_price REAL,
    high_price REAL,
    low_price REAL,
    volume INTEGER,
    FOREIGN KEY (stock_id) REFERENCES stock_cache(id),
    UNIQUE(stock_id, date)
)
```

#### stock_daily_metrics
Technical indicators and fundamentals for analysis.
```sql
CREATE TABLE stock_daily_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_id INTEGER NOT NULL,
    date DATE NOT NULL,
    pe_ratio REAL,
    pb_ratio REAL,
    peg_ratio REAL,
    forward_pe REAL,
    dividend_yield REAL,
    profit_margin REAL,
    fifty_two_week_high REAL,
    fifty_two_week_low REAL,
    current_price REAL,
    sma_50 REAL,
    sma_200 REAL,
    rsi_14 REAL,
    volume INTEGER,
    avg_volume_10d INTEGER,
    beta REAL,
    FOREIGN KEY (stock_id) REFERENCES stock_cache(id),
    UNIQUE(stock_id, date)
)
```

#### crypto_cache
Registry of tracked cryptocurrencies.
```sql
CREATE TABLE crypto_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coin_id TEXT UNIQUE NOT NULL,
    symbol TEXT NOT NULL,
    name TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    closed_at TIMESTAMP
)
```

#### crypto_price_history
Historical price data for cryptocurrencies.
```sql
CREATE TABLE crypto_price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    crypto_id INTEGER NOT NULL,
    date DATE NOT NULL,
    close_price REAL NOT NULL,
    volume REAL,
    FOREIGN KEY (crypto_id) REFERENCES crypto_cache(id),
    UNIQUE(crypto_id, date)
)
```

### User & Settings Tables

#### user_profile
Key-value store for user settings and profile data.
```sql
CREATE TABLE user_profile (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL UNIQUE,
    value TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

#### custom_categories
User-defined transaction categories.
```sql
CREATE TABLE custom_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_type TEXT NOT NULL CHECK(transaction_type IN ('Income', 'Expense', 'Contribution')),
    category TEXT NOT NULL,
    subcategory TEXT,
    budget_period TEXT DEFAULT 'monthly',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(transaction_type, category, subcategory)
)
```

#### hidden_categories
Track which default categories the user has hidden.
```sql
CREATE TABLE hidden_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_type TEXT NOT NULL,
    category TEXT NOT NULL,
    subcategory TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(transaction_type, category, subcategory)
)
```

#### tax_data
Yearly tax information for tax calculations.
```sql
CREATE TABLE tax_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL UNIQUE,
    salary REAL DEFAULT 0,
    other_income REAL DEFAULT 0,
    filing_status TEXT DEFAULT 'Single',
    state TEXT DEFAULT '',
    dependents INTEGER DEFAULT 0,
    retirement_contrib REAL DEFAULT 0,
    hsa_contrib REAL DEFAULT 0,
    ira_contrib REAL DEFAULT 0,
    other_pretax REAL DEFAULT 0,
    deduction_type TEXT DEFAULT 'standard',
    mortgage_interest REAL DEFAULT 0,
    salt REAL DEFAULT 0,
    charitable REAL DEFAULT 0,
    medical REAL DEFAULT 0,
    other_itemized REAL DEFAULT 0,
    other_credits REAL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

## Data Sources

- **Stock Data**: Yahoo Finance (via yfinance library)
- **Cryptocurrency Data**: CoinGecko API (free tier)
- **Cost of Living Data**: RapidAPI Cost of Living API (optional, for live rent data)

## Configuration

### API Keys (Optional)
For live rent data in the Cost of Living calculator, add your RapidAPI key to `src/api_keys.py`:
```python
RAPIDAPI_KEY = "your_api_key_here"
RAPIDAPI_HOST = "cost-of-living-and-prices.p.rapidapi.com"
```

Note: `api_keys.py` is gitignored and should not be committed to version control.

## License

MIT License - See LICENSE file for details.
