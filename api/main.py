"""
Finance Dashboard API - FastAPI backend
Wraps the existing DataManager for REST API access
"""

from fastapi import FastAPI, HTTPException, Query, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from typing import Optional, List
from datetime import date, datetime
import sys
import os
import io
import csv
import hashlib

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

# Initialize logger before importing DataManager
from Logger import Logger
Logger.initialize()

from data_manager import DataManager
import tax_calculator
from models import (
    TransactionCreate, TransactionUpdate, TransactionResponse,
    SavingsAccountCreate, SavingsAccountUpdate, SavingsAccountResponse,
    LoanCreate, LoanUpdate, LoanResponse,
    AssetCreate, AssetUpdate, AssetResponse,
    SubscriptionCreate, SubscriptionUpdate, SubscriptionResponse,
    PortfolioCreate, PortfolioResponse,
    StockHoldingCreate, StockHoldingResponse,
    CryptoHoldingCreate, CryptoHoldingResponse,
    BudgetCreate, BudgetResponse,
    DashboardSummary, NetWorthDataPoint, SpendingByCategory,
    CategoryList, ProfileData,
    TaxYearSettings, TaxJobCreate, TaxJobResponse,
    ImportSourceCreate, ImportSourceResponse, ImportHistoryResponse, ImportConfirmRequest,
)

app = FastAPI(
    title="Finance Dashboard API",
    version="1.0.0",
    description="REST API for the Finance Dashboard application"
)

# CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize data manager with the correct database path (absolute path to root db)
db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Database', 'finance_data.db'))
print(f"[API] Using database: {db_path}")
print(f"[API] Database exists: {os.path.exists(db_path)}")
data_manager = DataManager(db_file=db_path)

# Verify stock data is accessible on startup
try:
    securities = data_manager.get_all_securities_with_data()
    print(f"[API] Loaded {len(securities)} securities with price data")
except Exception as e:
    print(f"[API] Warning: Could not load securities: {e}")

# Need pandas for dataframe operations
import pandas as pd
import numpy as np

def clean_df_for_json(df: pd.DataFrame) -> list:
    """Convert DataFrame to list of dicts, handling NaN and date values"""
    if df.empty:
        return []
    # Make a copy to avoid modifying original
    df = df.copy()
    # Convert date columns to strings
    for col in df.columns:
        if df[col].dtype == 'datetime64[ns]' or 'date' in col.lower():
            df[col] = df[col].astype(str)
    # Convert to records and replace NaN with None
    records = df.to_dict('records')
    for record in records:
        for key, value in record.items():
            if pd.isna(value):
                record[key] = None
    return records


# =============================================================================
# TRANSACTIONS
# =============================================================================

@app.get("/api/transactions", response_model=List[TransactionResponse])
def get_transactions(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    type: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = Query(default=500, le=5000),
    offset: int = 0
):
    """Get transactions with optional filters"""
    df = data_manager.get_transactions_df()
    if df.empty:
        return []

    # Apply filters
    if start_date:
        df = df[df['date'] >= str(start_date)]
    if end_date:
        df = df[df['date'] <= str(end_date)]
    if type:
        df = df[df['type'] == type]
    if category:
        df = df[df['category'] == category]

    # Sort by date descending
    df = df.sort_values('date', ascending=False)

    # Pagination
    df = df.iloc[offset:offset + limit]
    return clean_df_for_json(df)


@app.get("/api/transactions/{transaction_id}", response_model=TransactionResponse)
def get_transaction(transaction_id: int):
    """Get a single transaction"""
    df = data_manager.get_transactions_df()
    row = df[df['id'] == transaction_id]
    if row.empty:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return row.iloc[0].to_dict()


@app.post("/api/transactions", response_model=TransactionResponse)
def create_transaction(transaction: TransactionCreate):
    """Create a new transaction"""
    new_id = data_manager.add_transaction(
        date=str(transaction.date),
        amount=transaction.amount,
        description=transaction.description,
        trans_type=transaction.type,
        category=transaction.category,
        subcategory=transaction.subcategory
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create transaction")

    return {
        "id": new_id,
        **transaction.model_dump()
    }


@app.put("/api/transactions/{transaction_id}")
def update_transaction(transaction_id: int, transaction: TransactionUpdate):
    """Update an existing transaction"""
    update_data = transaction.model_dump(exclude_unset=True)
    if 'date' in update_data:
        update_data['date'] = str(update_data['date'])

    success = data_manager.update_transaction(transaction_id, **update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return {"status": "updated", "id": transaction_id}


@app.delete("/api/transactions/{transaction_id}")
def delete_transaction(transaction_id: int):
    """Delete a transaction"""
    success = data_manager.delete_transaction(transaction_id)
    if not success:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return {"status": "deleted", "id": transaction_id}


# =============================================================================
# SAVINGS ACCOUNTS
# =============================================================================

@app.get("/api/savings-accounts", response_model=List[SavingsAccountResponse])
def get_savings_accounts():
    """Get all savings accounts"""
    df = data_manager.get_savings_accounts_df()
    return clean_df_for_json(df)


@app.get("/api/savings-accounts/pinned", response_model=List[SavingsAccountResponse])
def get_pinned_accounts():
    """Get accounts marked to show on home"""
    return data_manager.get_home_pinned_accounts()


@app.post("/api/savings-accounts", response_model=SavingsAccountResponse)
def create_savings_account(account: SavingsAccountCreate):
    """Create a new savings account"""
    new_id = data_manager.add_savings_account(
        name=account.name,
        bank=account.bank,
        balance=account.balance,
        interest_rate=account.interest_rate,
        account_type=account.account_type,
        opened_date=str(account.opened_date) if account.opened_date else None,
        notes=account.notes,
        show_on_home=account.show_on_home,
        goal_amount=account.goal_amount
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create account")
    return {"id": new_id, **account.model_dump()}


@app.put("/api/savings-accounts/{account_id}")
def update_savings_account(account_id: int, account: SavingsAccountUpdate):
    """Update a savings account"""
    update_data = account.model_dump(exclude_unset=True)
    if 'opened_date' in update_data and update_data['opened_date']:
        update_data['opened_date'] = str(update_data['opened_date'])

    success = data_manager.update_savings_account(account_id, **update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Account not found")
    return {"status": "updated", "id": account_id}


@app.delete("/api/savings-accounts/{account_id}")
def delete_savings_account(account_id: int):
    """Delete a savings account"""
    success = data_manager.delete_savings_account(account_id)
    if not success:
        raise HTTPException(status_code=404, detail="Account not found")
    return {"status": "deleted", "id": account_id}


# =============================================================================
# LOANS
# =============================================================================

@app.get("/api/loans", response_model=List[LoanResponse])
def get_loans():
    """Get all loans"""
    df = data_manager.get_loans_df()
    return clean_df_for_json(df)


@app.post("/api/loans", response_model=LoanResponse)
def create_loan(loan: LoanCreate):
    """Create a new loan"""
    origination_date_str = str(loan.origination_date) if loan.origination_date else None
    new_id = data_manager.add_loan(
        name=loan.name,
        type=loan.type,
        original_amount=loan.original_amount,
        remaining_balance=loan.remaining_balance,
        interest_rate=loan.interest_rate,
        monthly_payment=loan.monthly_payment,
        origination_date=origination_date_str,
        notes=loan.notes
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create loan")
    return {
        "id": new_id,
        "name": loan.name,
        "type": loan.type,
        "original_amount": loan.original_amount,
        "remaining_balance": loan.remaining_balance,
        "interest_rate": loan.interest_rate,
        "monthly_payment": loan.monthly_payment,
        "origination_date": origination_date_str,
        "notes": loan.notes
    }


@app.put("/api/loans/{loan_id}")
def update_loan(loan_id: int, loan: LoanUpdate):
    """Update an existing loan"""
    origination_date_str = str(loan.origination_date) if loan.origination_date else None
    success = data_manager.update_loan(
        loan_id=loan_id,
        name=loan.name,
        type=loan.type,
        original_amount=loan.original_amount,
        remaining_balance=loan.remaining_balance,
        interest_rate=loan.interest_rate,
        monthly_payment=loan.monthly_payment,
        origination_date=origination_date_str,
        notes=loan.notes
    )
    if not success:
        raise HTTPException(status_code=404, detail="Loan not found")
    return {"status": "updated", "id": loan_id}


@app.delete("/api/loans/{loan_id}")
def delete_loan(loan_id: int):
    """Delete a loan"""
    success = data_manager.delete_loan(loan_id)
    if not success:
        raise HTTPException(status_code=404, detail="Loan not found")
    return {"status": "deleted", "id": loan_id}


# =============================================================================
# ASSETS (POSSESSIONS)
# =============================================================================

@app.get("/api/assets")
def get_assets():
    """Get all assets/possessions"""
    df = data_manager.get_possessions_df()
    return clean_df_for_json(df)


@app.post("/api/assets")
def create_asset(asset: AssetCreate):
    """Create a new asset/possession"""
    new_id = data_manager.add_possession(
        name=asset.name,
        category=asset.category,
        purchase_date=str(asset.purchase_date) if asset.purchase_date else None,
        purchase_price=asset.purchase_price,
        current_value=asset.current_value,
        notes=asset.notes
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create asset")
    return {"id": new_id, **asset.model_dump()}


@app.put("/api/assets/{asset_id}")
def update_asset(asset_id: int, asset: AssetUpdate):
    """Update an asset/possession"""
    update_data = asset.model_dump(exclude_unset=True)
    if 'purchase_date' in update_data and update_data['purchase_date']:
        update_data['purchase_date'] = str(update_data['purchase_date'])
    success = data_manager.update_possession(asset_id, **update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Asset not found")
    return {"status": "updated", "id": asset_id}


@app.delete("/api/assets/{asset_id}")
def delete_asset(asset_id: int):
    """Delete an asset/possession"""
    success = data_manager.delete_possession(asset_id)
    if not success:
        raise HTTPException(status_code=404, detail="Asset not found")
    return {"status": "deleted", "id": asset_id}


# =============================================================================
# SUBSCRIPTIONS
# =============================================================================

@app.get("/api/subscriptions", response_model=List[SubscriptionResponse])
def get_subscriptions():
    """Get all subscriptions"""
    df = data_manager.get_subscriptions_df()
    return clean_df_for_json(df)


@app.post("/api/subscriptions")
def create_subscription(subscription: SubscriptionCreate):
    """Create a new subscription"""
    new_id = data_manager.add_subscription(
        description=subscription.description,
        amount=subscription.amount,
        type=subscription.type,
        category=subscription.category,
        subcategory=subscription.subcategory,
        frequency=subscription.frequency,
        start_date=str(subscription.start_date),
        end_date=str(subscription.end_date) if subscription.end_date else None,
        is_active=subscription.is_active,
        notes=subscription.notes
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create subscription")
    return {"id": new_id, **subscription.model_dump()}


@app.put("/api/subscriptions/{subscription_id}")
def update_subscription(subscription_id: int, subscription: SubscriptionUpdate):
    """Update a subscription"""
    update_data = subscription.model_dump(exclude_unset=True)
    if 'start_date' in update_data:
        update_data['start_date'] = str(update_data['start_date'])
    if 'end_date' in update_data and update_data['end_date']:
        update_data['end_date'] = str(update_data['end_date'])

    success = data_manager.update_subscription(subscription_id, **update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return {"status": "updated", "id": subscription_id}


@app.delete("/api/subscriptions/{subscription_id}")
def delete_subscription(subscription_id: int):
    """Delete a subscription"""
    success = data_manager.delete_subscription(subscription_id)
    if not success:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return {"status": "deleted", "id": subscription_id}


@app.post("/api/subscriptions/generate")
def generate_subscription_transactions():
    """Generate due subscription transactions"""
    generated = data_manager.process_all_due_subscriptions()
    return {"generated_count": len(generated) if generated else 0, "transaction_ids": generated or []}


# =============================================================================
# PORTFOLIOS & STOCK HOLDINGS
# =============================================================================

@app.get("/api/portfolios", response_model=List[PortfolioResponse])
def get_portfolios():
    """Get all portfolios"""
    return data_manager.get_portfolios()


@app.post("/api/portfolios")
def create_portfolio(portfolio: PortfolioCreate):
    """Create a new portfolio"""
    new_id = data_manager.create_portfolio(
        name=portfolio.name,
        count_in_networth=portfolio.count_in_networth
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create portfolio")
    return {"id": new_id, **portfolio.model_dump()}


@app.delete("/api/portfolios/{portfolio_id}")
def delete_portfolio(portfolio_id: int, delete_holdings: bool = False):
    """Delete a portfolio"""
    success = data_manager.delete_portfolio(portfolio_id, delete_holdings=delete_holdings)
    if not success:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return {"status": "deleted", "id": portfolio_id}


@app.get("/api/stock-holdings", response_model=List[StockHoldingResponse])
def get_stock_holdings(portfolio_id: Optional[int] = None):
    """Get stock holdings, optionally filtered by portfolio"""
    if portfolio_id is not None:
        df = data_manager.get_portfolio_holdings(portfolio_id if portfolio_id != -1 else None)
    else:
        df = data_manager.get_stock_holdings_df()
    return clean_df_for_json(df)


@app.post("/api/stock-holdings")
def create_stock_holding(holding: StockHoldingCreate):
    """Add a new stock holding"""
    new_id = data_manager.add_stock_holding(
        symbol=holding.symbol,
        shares=holding.shares,
        purchase_price=holding.purchase_price,
        purchase_date=str(holding.purchase_date) if holding.purchase_date else None,
        portfolio_id=holding.portfolio_id,
        notes=holding.notes
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create holding")
    return {"id": new_id, **holding.model_dump()}


@app.delete("/api/stock-holdings/{holding_id}")
def delete_stock_holding(holding_id: int):
    """Delete a stock holding"""
    success = data_manager.delete_stock_holding(holding_id)
    if not success:
        raise HTTPException(status_code=404, detail="Holding not found")
    return {"status": "deleted", "id": holding_id}


# =============================================================================
# CRYPTO HOLDINGS
# =============================================================================

@app.get("/api/crypto-holdings", response_model=List[CryptoHoldingResponse])
def get_crypto_holdings(portfolio_id: Optional[int] = None):
    """Get crypto holdings, optionally filtered by portfolio"""
    df = data_manager.get_crypto_holdings_df(portfolio_id)
    return clean_df_for_json(df)


@app.post("/api/crypto-holdings")
def create_crypto_holding(holding: CryptoHoldingCreate):
    """Add a new crypto holding"""
    new_id = data_manager.add_crypto_holding(
        coin_id=holding.coin_id,
        symbol=holding.symbol,
        amount=holding.amount,
        purchase_price=holding.purchase_price,
        purchase_date=str(holding.purchase_date) if holding.purchase_date else None,
        portfolio_id=holding.portfolio_id,
        notes=holding.notes
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create holding")
    return {"id": new_id, **holding.model_dump()}


@app.delete("/api/crypto-holdings/{holding_id}")
def delete_crypto_holding(holding_id: int):
    """Delete a crypto holding"""
    success = data_manager.delete_crypto_holding(holding_id)
    if not success:
        raise HTTPException(status_code=404, detail="Holding not found")
    return {"status": "deleted", "id": holding_id}


@app.get("/api/crypto/cached")
def get_cached_crypto():
    """Get all cached crypto data from database including prices and market caps"""
    try:
        cryptos = data_manager.get_all_crypto_with_data()

        return [{
            "coinId": c['coin_id'],
            "symbol": c['symbol'],
            "name": c['name'],
            "price": c['price'],
            "change": c['change'],
            "changePercent": c['change_percent'],
            "marketCap": c['market_cap'],
            "lastUpdated": c['last_updated'],
        } for c in cryptos]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/crypto/period-changes")
def get_crypto_period_changes(period: str = "1mo"):
    """Get percentage change over a time period for all crypto"""
    try:
        changes = data_manager.get_bulk_crypto_period_changes(period)
        return changes
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/crypto/{coin_id}/price")
def get_crypto_price(coin_id: str):
    """Get current crypto price from CoinGecko"""
    try:
        from crypto_cache import CryptoCache
        cache = CryptoCache()
        price_data = cache.get_price(coin_id)
        if not price_data:
            raise HTTPException(status_code=404, detail="Crypto not found")
        return price_data
    except ImportError:
        raise HTTPException(status_code=500, detail="Crypto cache not available")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/crypto/{coin_id}/history")
def get_crypto_history(coin_id: str, period: str = "1y"):
    """Get historical prices for a crypto from cache"""
    try:
        from datetime import datetime, timedelta

        history_all = data_manager.get_crypto_price_history(coin_id)
        if not history_all:
            return {"data": [], "stale": True, "message": "No data - please refresh"}

        # Use current date as end_date
        end_date = datetime.now()

        # Check if data is stale
        dates = sorted(history_all.keys())
        latest_data_date = datetime.strptime(dates[-1], '%Y-%m-%d')
        days_old = (end_date - latest_data_date).days
        is_stale = days_old > 5

        # Calculate start date based on period
        if period == '1d':
            start_date = end_date - timedelta(days=1)
        elif period == '5d' or period == '1w':
            start_date = end_date - timedelta(days=7)
        elif period == '1mo':
            start_date = end_date - timedelta(days=30)
        elif period == '3mo':
            start_date = end_date - timedelta(days=90)
        elif period == '6mo':
            start_date = end_date - timedelta(days=180)
        elif period == '1y':
            start_date = end_date - timedelta(days=365)
        elif period == '2y':
            start_date = end_date - timedelta(days=730)
        elif period == '5y':
            start_date = end_date - timedelta(days=1825)
        else:
            start_date = end_date - timedelta(days=365)

        start_str = start_date.strftime('%Y-%m-%d')

        # Filter to the period
        filtered = {d: p for d, p in history_all.items() if d >= start_str}

        data = [
            {"date": date, "close": price}
            for date, price in sorted(filtered.items())
        ]

        if not data:
            return {"data": [], "stale": True, "message": "No data - please refresh"}

        return {
            "data": data,
            "stale": is_stale,
            "lastDate": dates[-1],
            "message": f"Data is {days_old} days old - please refresh" if is_stale else None
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# =============================================================================
# BUDGETS
# =============================================================================

@app.get("/api/budgets", response_model=List[BudgetResponse])
def get_budgets():
    """Get all budgets"""
    budgets = data_manager.get_budgets()
    return budgets if budgets else []


@app.post("/api/budgets")
def save_budgets(budgets: List[BudgetCreate]):
    """Save budgets (replaces existing)"""
    budget_dict = {b.category: b.amount for b in budgets}
    success = data_manager.save_budgets(budget_dict)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to save budgets")
    return {"status": "saved", "count": len(budgets)}


# =============================================================================
# CATEGORIES
# =============================================================================

@app.get("/api/categories/{transaction_type}", response_model=CategoryList)
def get_categories(transaction_type: str):
    """Get categories for a transaction type"""
    categories = data_manager.get_categories(transaction_type)
    return {"categories": categories}


@app.get("/api/categories/{transaction_type}/{category}/subcategories", response_model=CategoryList)
def get_subcategories(transaction_type: str, category: str):
    """Get subcategories for a category"""
    subcategories = data_manager.get_subcategories(transaction_type, category)
    return {"categories": subcategories}


# =============================================================================
# DASHBOARD DATA
# =============================================================================

@app.get("/api/dashboard/summary", response_model=DashboardSummary)
def get_dashboard_summary(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
):
    """Get aggregated dashboard summary"""
    df = data_manager.get_transactions_df()

    # Apply date filters
    if not df.empty:
        if start_date:
            df = df[df['date'] >= str(start_date)]
        if end_date:
            df = df[df['date'] <= str(end_date)]

    # Calculate totals
    total_income = df[df['type'] == 'Income']['amount'].sum() if not df.empty else 0
    total_expenses = df[df['type'] == 'Expense']['amount'].sum() if not df.empty else 0

    # Get asset totals
    total_savings = data_manager.get_total_savings_balance()
    total_investments = data_manager.get_total_investments_value() or 0

    # Calculate total debt from loans
    loans_df = data_manager.get_loans_df()
    total_debt = 0.0
    if not loans_df.empty:
        for _, loan in loans_df.iterrows():
            remaining = data_manager.get_loan_remaining_balance(loan['id'])
            if remaining is not None:
                total_debt += remaining

    # Net worth calculation
    net_worth = total_savings + total_investments - total_debt

    return {
        "total_income": total_income,
        "total_expenses": total_expenses,
        "net_savings": total_income - total_expenses,
        "net_worth": net_worth,
        "total_savings": total_savings,
        "total_investments": total_investments,
        "total_debt": total_debt
    }


@app.get("/api/dashboard/net-worth-history", response_model=List[NetWorthDataPoint])
def get_net_worth_history(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
):
    """Get net worth over time for charting"""
    df = data_manager.get_transactions_df()
    if df.empty:
        return []

    # Convert date column
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date')

    # Apply filters
    if start_date:
        df = df[df['date'] >= pd.to_datetime(start_date)]
    if end_date:
        df = df[df['date'] <= pd.to_datetime(end_date)]

    if df.empty:
        return []

    # Calculate cumulative net worth by date
    df['signed_amount'] = df.apply(
        lambda r: r['amount'] if r['type'] == 'Income' else -r['amount'] if r['type'] == 'Expense' else 0,
        axis=1
    )

    # Group by date and sum
    daily = df.groupby(df['date'].dt.date)['signed_amount'].sum().cumsum()

    # Add current asset values to final point
    total_savings = data_manager.get_total_savings_balance()
    total_investments = data_manager.get_total_investments_value() or 0

    # Calculate total debt from loans
    loans_df = data_manager.get_loans_df()
    total_debt = 0.0
    if not loans_df.empty:
        for _, loan in loans_df.iterrows():
            remaining = data_manager.get_loan_remaining_balance(loan['id'])
            if remaining is not None:
                total_debt += remaining
    asset_adjustment = total_savings + total_investments - total_debt

    result = []
    for d, value in daily.items():
        result.append({
            "date": str(d),
            "value": value + asset_adjustment
        })

    return result


@app.get("/api/dashboard/spending-by-category", response_model=List[SpendingByCategory])
def get_spending_by_category(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
):
    """Get spending breakdown by category"""
    df = data_manager.get_transactions_df()
    if df.empty:
        return []

    # Filter to expenses only
    df = df[df['type'] == 'Expense']

    if start_date:
        df = df[df['date'] >= str(start_date)]
    if end_date:
        df = df[df['date'] <= str(end_date)]

    if df.empty:
        return []

    # Group by category
    by_category = df.groupby('category')['amount'].sum().sort_values(ascending=False)

    return [{"category": cat, "amount": amt} for cat, amt in by_category.items()]


# =============================================================================
# PROFILE
# =============================================================================

@app.get("/api/profile", response_model=ProfileData)
def get_profile():
    """Get user profile"""
    profile = data_manager.get_user_profile()
    return profile if profile else {}


@app.put("/api/profile")
def update_profile(profile: ProfileData):
    """Update user profile"""
    success = data_manager.save_user_profile(profile.model_dump())
    if not success:
        raise HTTPException(status_code=400, detail="Failed to save profile")
    return {"status": "saved"}


# =============================================================================
# TAXES
# =============================================================================

@app.get("/api/tax/years")
def list_tax_years():
    """List every year that has tax settings saved"""
    return {"years": data_manager.list_tax_years()}


@app.get("/api/tax/years/{year}")
def get_tax_year(year: int):
    """Get a tax year's settings, jobs, and computed combined + per-job breakdown"""
    year_settings = data_manager.get_tax_year(year) or {}
    jobs = data_manager.list_jobs_for_year(year)

    year_data = {
        'year': year,
        'filing_status': year_settings.get('filing_status', 'Single'),
        'dependents': year_settings.get('dependents', 0),
        'deduction_type': year_settings.get('deduction_type', 'standard'),
        'other_credits': year_settings.get('other_credits', 0),
    }
    calculation = tax_calculator.calculate_combined_year_taxes(year_data, jobs)
    federal_brackets = tax_calculator.get_federal_brackets_formatted(year, year_data['filing_status'])

    return {
        "settings": year_data,
        "jobs": jobs,
        "calculation": calculation,
        "federal_brackets": federal_brackets,
    }


@app.put("/api/tax/years/{year}")
def save_tax_year_settings(year: int, settings: TaxYearSettings):
    """Create or update a tax year's year-level settings"""
    data_manager.save_tax_year(year, settings.model_dump())
    return {"status": "saved"}


@app.delete("/api/tax/years/{year}")
def delete_tax_year(year: int):
    """Delete a tax year and all of its jobs"""
    success = data_manager.delete_tax_year(year)
    if not success:
        raise HTTPException(status_code=404, detail="Tax year not found")
    return {"status": "deleted"}


@app.post("/api/tax/years/{year}/jobs", response_model=TaxJobResponse)
def create_tax_job(year: int, job: TaxJobCreate):
    """Add a job to a tax year"""
    job_id = data_manager.save_tax_job(year, None, job.model_dump(mode='json'))
    return {**job.model_dump(), "id": job_id}


@app.put("/api/tax/years/{year}/jobs/{job_id}", response_model=TaxJobResponse)
def update_tax_job(year: int, job_id: int, job: TaxJobCreate):
    """Update a job within a tax year"""
    data_manager.save_tax_job(year, job_id, job.model_dump(mode='json'))
    return {**job.model_dump(), "id": job_id}


@app.delete("/api/tax/years/{year}/jobs/{job_id}")
def delete_tax_job(year: int, job_id: int):
    """Remove a job from a tax year"""
    success = data_manager.delete_tax_job(job_id)
    if not success:
        raise HTTPException(status_code=404, detail="Tax job not found")
    return {"status": "deleted"}


# =============================================================================
# IMPORT/EXPORT
# =============================================================================

@app.get("/api/import-sources", response_model=List[ImportSourceResponse])
def list_import_sources():
    """List labeled import sources (e.g. 'Capital One')"""
    return data_manager.list_import_sources()


@app.post("/api/import-sources", response_model=ImportSourceResponse)
def create_import_source(source: ImportSourceCreate):
    """Create a new import source (or return the existing one if the name is taken)"""
    source_id = data_manager.create_import_source(source.name, source.source_type)
    return {"id": source_id, "name": source.name, "source_type": source.source_type, "created_at": None}


@app.get("/api/import-sources/{source_id}/history", response_model=List[ImportHistoryResponse])
def get_import_source_history(source_id: int):
    """Import history for a source, oldest first"""
    return data_manager.list_import_history(source_id)


@app.get("/api/import-sources/{source_id}/gaps")
def get_import_source_gaps(source_id: int):
    """Date-coverage gaps (>1 day) between consecutive imports for a source"""
    return {"gaps": data_manager.get_import_gaps(source_id)}


@app.post("/api/import/csv")
async def import_csv_preview(file: UploadFile = File(...), source_id: Optional[int] = Form(None)):
    """Parse CSV and return preview with duplicate detection, a content hash for
    re-import detection, the file's derived date range, and (if a source is
    given) a warning if that range doesn't line up with the source's last import."""
    contents = await file.read()
    decoded = contents.decode('utf-8')
    file_hash = hashlib.sha256(contents).hexdigest()

    reader = csv.DictReader(io.StringIO(decoded))
    transactions = []

    existing_df = data_manager.get_transactions_df()

    for row in reader:
        # Basic parsing - adjust based on your CSV format
        tx = {
            "date": row.get('date', row.get('Date', '')),
            "amount": float(row.get('amount', row.get('Amount', 0))),
            "description": row.get('description', row.get('Description', '')),
            "type": row.get('type', row.get('Type', 'Expense')),
            "category": row.get('category', row.get('Category', '')),
            "subcategory": row.get('subcategory', row.get('Subcategory', '')),
        }

        # Check for duplicates
        is_duplicate = False
        if not existing_df.empty:
            matches = existing_df[
                (existing_df['date'] == tx['date']) &
                (existing_df['amount'] == tx['amount']) &
                (existing_df['description'] == tx['description'])
            ]
            is_duplicate = not matches.empty

        tx['is_duplicate'] = is_duplicate
        transactions.append(tx)

    dates = sorted(tx['date'] for tx in transactions if tx['date'])
    date_range_start = dates[0] if dates else None
    date_range_end = dates[-1] if dates else None

    duplicate_import = data_manager.find_import_by_hash(file_hash)

    gap_warning = None
    if source_id and date_range_start:
        last_import = data_manager.get_last_import_for_source(source_id)
        if last_import and last_import['date_range_end']:
            prev_end = datetime.fromisoformat(last_import['date_range_end']).date()
            this_start = datetime.fromisoformat(date_range_start).date()
            if (this_start - prev_end).days > 1:
                gap_warning = {
                    "previous_import_end": last_import['date_range_end'],
                    "this_import_start": date_range_start,
                }

    return {
        "transactions": transactions,
        "total": len(transactions),
        "file_hash": file_hash,
        "date_range_start": date_range_start,
        "date_range_end": date_range_end,
        "duplicate_import": duplicate_import,
        "gap_warning": gap_warning,
    }


@app.post("/api/import/csv/confirm")
def confirm_csv_import(request: ImportConfirmRequest):
    """Import transactions from CSV, and record the import in history if a source was given"""
    imported = 0
    for tx in request.transactions:
        success = data_manager.add_transaction(
            date=str(tx.date),
            amount=tx.amount,
            description=tx.description,
            type=tx.type,
            category=tx.category,
            subcategory=tx.subcategory
        )
        if success:
            imported += 1

    if request.source_id and request.transactions:
        dates = sorted(str(tx.date) for tx in request.transactions)
        data_manager.record_import(
            source_id=request.source_id,
            filename=request.filename or "",
            file_hash=request.file_hash or "",
            row_count=imported,
            date_range_start=dates[0],
            date_range_end=dates[-1],
        )

    return {"imported": imported, "total": len(request.transactions)}


@app.get("/api/export/csv")
def export_to_csv():
    """Export all transactions to CSV"""
    df = data_manager.get_transactions_df()
    if df.empty:
        raise HTTPException(status_code=404, detail="No transactions to export")

    output = io.StringIO()
    df.to_csv(output, index=False)
    output.seek(0)

    return StreamingResponse(
        io.BytesIO(output.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=transactions.csv"}
    )


# =============================================================================
# STOCK DATA (Yahoo Finance wrapper)
# =============================================================================

@app.get("/api/stocks/{symbol}/quote")
def get_stock_quote(symbol: str):
    """Get current stock price and fundamentals"""
    try:
        from stock_cache import rate_limited_ticker
        ticker = rate_limited_ticker(symbol)
        info = ticker.info
        return {
            "symbol": symbol,
            "price": info.get('currentPrice') or info.get('regularMarketPrice'),
            "name": info.get('shortName') or info.get('longName'),
            "change": info.get('regularMarketChange'),
            "changePercent": info.get('regularMarketChangePercent'),
            "marketCap": info.get('marketCap'),
            "pe": info.get('trailingPE') or info.get('forwardPE'),
            "pb": info.get('priceToBook'),
            "dividendYield": info.get('dividendYield'),
            "fiftyTwoWeekHigh": info.get('fiftyTwoWeekHigh'),
            "fiftyTwoWeekLow": info.get('fiftyTwoWeekLow'),
            "volume": info.get('volume'),
            "avgVolume": info.get('averageVolume'),
            "sector": info.get('sector'),
            "industry": info.get('industry'),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/stocks/{symbol}/history")
def get_stock_history(symbol: str, period: str = "1y"):
    """Get historical prices from cached database"""
    try:
        from datetime import datetime, timedelta

        history_all = data_manager.get_stock_price_history(symbol)
        if not history_all:
            return {"data": [], "stale": True, "message": "No data - please refresh"}

        # Use current date as end_date
        end_date = datetime.now()

        # Check if data is stale (more than 5 days old for market data)
        dates = sorted(history_all.keys())
        latest_data_date = datetime.strptime(dates[-1], '%Y-%m-%d')
        days_old = (end_date - latest_data_date).days
        is_stale = days_old > 5  # Data older than 5 days is considered stale

        # Calculate start date based on period
        if period == '1d':
            start_date = end_date - timedelta(days=1)
        elif period == '5d' or period == '1w':
            start_date = end_date - timedelta(days=7)
        elif period == '1mo':
            start_date = end_date - timedelta(days=30)
        elif period == '3mo':
            start_date = end_date - timedelta(days=90)
        elif period == '6mo':
            start_date = end_date - timedelta(days=180)
        elif period == '1y':
            start_date = end_date - timedelta(days=365)
        elif period == '2y':
            start_date = end_date - timedelta(days=730)
        elif period == '5y':
            start_date = end_date - timedelta(days=1825)
        else:
            start_date = end_date - timedelta(days=365)

        start_str = start_date.strftime('%Y-%m-%d')

        # Filter to the period
        filtered = {d: p for d, p in history_all.items() if d >= start_str}

        data = [
            {"date": date, "close": price}
            for date, price in sorted(filtered.items())
        ]

        if not data:
            return {"data": [], "stale": True, "message": "No data - please refresh"}

        return {
            "data": data,
            "stale": is_stale,
            "lastDate": dates[-1],
            "message": f"Data is {days_old} days old - please refresh" if is_stale else None
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/stocks/cached")
def get_cached_stocks():
    """Get all cached stock data from database including prices and market caps"""
    try:
        securities = data_manager.get_all_securities_with_data()

        return [{
            "symbol": s['symbol'],
            "name": s['name'],
            "sector": s['sector'],
            "type": s['security_type'],
            "is_sp500": s['is_sp500'],
            "price": s['price'],
            "change": s['change'],
            "changePercent": s['change_percent'],
            "marketCap": s['market_cap'],
            "pe": s['pe_ratio'],
            "lastUpdated": s['last_updated'],
        } for s in securities]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/stocks/period-changes")
def get_stock_period_changes(period: str = "1mo"):
    """Get percentage change over a time period for all stocks"""
    try:
        changes = data_manager.get_bulk_stock_period_changes([], period)
        return changes
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/stocks/batch-quote")
def batch_stock_quotes(symbols: List[str]):
    """Batch fetch stock quotes for multiple symbols"""
    try:
        from stock_cache import rate_limited_download, get_cache
        import yfinance as yf

        if not symbols:
            return []

        cache = get_cache()
        results = []

        # Batch download using yfinance
        data = yf.download(symbols, period='2d', group_by='ticker', progress=False, threads=True)

        if data.empty:
            return []

        for symbol in symbols:
            try:
                if len(symbols) == 1:
                    symbol_data = data
                else:
                    if symbol not in data.columns.get_level_values(0):
                        continue
                    symbol_data = data[symbol]

                if 'Close' not in symbol_data.columns or symbol_data['Close'].empty:
                    continue

                closes = symbol_data['Close'].dropna()
                if len(closes) < 1:
                    continue

                current_price = float(closes.iloc[-1])
                prev_price = float(closes.iloc[0]) if len(closes) >= 2 else current_price
                change = current_price - prev_price
                change_pct = ((current_price - prev_price) / prev_price * 100) if prev_price > 0 else 0

                # Get cached fundamentals for additional data
                fund = cache.get_any_fundamentals(symbol) or {}

                results.append({
                    "symbol": symbol,
                    "price": current_price,
                    "change": change,
                    "changePercent": change_pct,
                    "name": fund.get('longName') or fund.get('shortName'),
                    "marketCap": fund.get('marketCap'),
                    "pe": fund.get('pe_ratio') or fund.get('trailingPE'),
                    "sector": fund.get('sector'),
                })

                # Update cache
                cache.update_fundamentals_partial(symbol, {
                    'currentPrice': current_price,
                    'regularMarketChange': change,
                    'regularMarketChangePercent': change_pct,
                })

            except Exception:
                continue

        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/stocks/refresh")
def refresh_stocks(symbols: List[str]):
    """Full refresh of stock data including price history. Skips stocks already updated today."""
    try:
        from stock_cache import get_cache
        import yfinance as yf
        from datetime import datetime

        if not symbols:
            return {"refreshed": 0, "total": 0, "skipped": 0}

        cache = get_cache()
        refreshed_count = 0
        skipped_count = 0
        today_str = datetime.now().strftime('%Y-%m-%d')

        # Fetch historical data for symbols that need updating
        for symbol in symbols:
            try:
                # Check if this symbol was already refreshed today
                last_date = cache.get_price_history_last_date(symbol)
                if last_date == today_str:
                    skipped_count += 1
                    continue

                ticker = yf.Ticker(symbol)
                hist = ticker.history(period="5y")

                if hist.empty:
                    continue

                # Convert to price history format
                prices = {}
                for date, row in hist.iterrows():
                    date_str = date.strftime('%Y-%m-%d')
                    prices[date_str] = float(row['Close'])

                # Save to cache/database
                cache.save_price_history(symbol, prices)

                # Also update current price in fundamentals
                if len(prices) > 0:
                    latest_price = list(prices.values())[-1]
                    cache.update_fundamentals_partial(symbol, {
                        'currentPrice': latest_price,
                    })

                refreshed_count += 1
            except Exception as e:
                print(f"Error refreshing {symbol}: {e}")
                continue

        return {"refreshed": refreshed_count, "total": len(symbols), "skipped": skipped_count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/crypto/refresh")
def refresh_crypto_prices(coin_ids: List[str]):
    """Refresh historical price data for specified cryptos from CoinGecko"""
    try:
        import requests
        from datetime import datetime

        if not coin_ids:
            return {"refreshed": 0, "total": 0, "skipped": 0}

        refreshed_count = 0
        skipped_count = 0
        today_str = datetime.now().strftime('%Y-%m-%d')

        for coin_id in coin_ids:
            try:
                # Check if this coin was already refreshed today
                last_date = data_manager.get_crypto_price_history_last_date(coin_id)
                if last_date == today_str:
                    skipped_count += 1
                    continue

                # Fetch historical data from CoinGecko (max 365 days for free API)
                url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart?vs_currency=usd&days=365&interval=daily"
                response = requests.get(url, timeout=15)
                response.raise_for_status()
                data = response.json()

                if 'prices' not in data or not data['prices']:
                    continue

                # Convert to price history format
                prices = {}
                for timestamp, price in data['prices']:
                    date_str = datetime.fromtimestamp(timestamp / 1000).strftime('%Y-%m-%d')
                    prices[date_str] = float(price)

                # Save to database
                data_manager.save_crypto_prices_bulk(coin_id, prices)

                # Also save market caps if available
                if 'market_caps' in data and data['market_caps']:
                    for timestamp, market_cap in data['market_caps']:
                        date_str = datetime.fromtimestamp(timestamp / 1000).strftime('%Y-%m-%d')
                        data_manager.save_crypto_market_cap(coin_id, date_str, float(market_cap))

                refreshed_count += 1
            except Exception as e:
                print(f"Error refreshing crypto {coin_id}: {e}")
                continue

        return {"refreshed": refreshed_count, "total": len(coin_ids), "skipped": skipped_count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/crypto/batch-price")
def batch_crypto_prices(coin_ids: List[str]):
    """Batch fetch crypto prices for multiple coins"""
    try:
        import requests

        if not coin_ids:
            return []

        # CoinGecko simple price endpoint supports multiple IDs
        ids_str = ','.join(coin_ids)
        url = f"https://api.coingecko.com/api/v3/simple/price?ids={ids_str}&vs_currencies=usd&include_24hr_change=true&include_market_cap=true"

        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        results = []
        for coin_id in coin_ids:
            if coin_id in data:
                coin_data = data[coin_id]
                results.append({
                    "coinId": coin_id,
                    "usd": coin_data.get('usd'),
                    "usd_24h_change": coin_data.get('usd_24h_change'),
                    "usd_market_cap": coin_data.get('usd_market_cap'),
                })

        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# AUTHENTICATION
# =============================================================================

from auth import AuthManager
from models import UserRegister, UserLogin, MFAVerify, MFASetupConfirm, MFADisable, PasswordChange, PhoneUpdate
from fastapi import Header

auth_manager = AuthManager(db_file=db_path)


def get_current_user(authorization: str = Header(None)):
    """Validate auth header and return user"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")

    token = authorization.replace("Bearer ", "")
    result = auth_manager.validate_session(token)

    if not result.get("valid"):
        raise HTTPException(status_code=401, detail=result.get("error", "Invalid session"))

    return result["user"]


@app.post("/api/auth/register")
def register_user(user: UserRegister):
    """Register a new user account"""
    result = auth_manager.register_user(
        username=user.username,
        email=user.email,
        password=user.password,
        phone=user.phone
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@app.post("/api/auth/login")
def login_user(credentials: UserLogin):
    """Login and get session token"""
    result = auth_manager.login(
        username_or_email=credentials.username_or_email,
        password=credentials.password
    )
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["error"])
    return result


@app.post("/api/auth/mfa/verify")
def verify_mfa(data: MFAVerify):
    """Verify MFA code to complete login"""
    result = auth_manager.verify_mfa(data.mfa_token, data.otp_code)
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["error"])
    return result


@app.post("/api/auth/logout")
def logout_user(authorization: str = Header(None)):
    """Logout and invalidate session"""
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "")
        auth_manager.logout(token)
    return {"success": True, "message": "Logged out"}


@app.get("/api/auth/me")
def get_current_user_info(authorization: str = Header(None)):
    """Get current logged-in user info"""
    user = get_current_user(authorization)
    profile = auth_manager.get_user_profile(user["id"])
    return profile


@app.post("/api/auth/mfa/setup")
def setup_mfa(authorization: str = Header(None)):
    """Start MFA setup process"""
    user = get_current_user(authorization)
    result = auth_manager.enable_mfa(user["id"])
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@app.post("/api/auth/mfa/confirm")
def confirm_mfa(data: MFASetupConfirm, authorization: str = Header(None)):
    """Confirm MFA setup with first code"""
    user = get_current_user(authorization)
    result = auth_manager.confirm_mfa_setup(user["id"], data.otp_code)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@app.post("/api/auth/mfa/disable")
def disable_mfa(data: MFADisable, authorization: str = Header(None)):
    """Disable MFA"""
    user = get_current_user(authorization)
    result = auth_manager.disable_mfa(user["id"], data.password)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@app.put("/api/auth/password")
def change_password(data: PasswordChange, authorization: str = Header(None)):
    """Change password"""
    user = get_current_user(authorization)
    result = auth_manager.change_password(user["id"], data.current_password, data.new_password)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@app.put("/api/auth/phone")
def update_phone(data: PhoneUpdate, authorization: str = Header(None)):
    """Update phone number"""
    user = get_current_user(authorization)
    result = auth_manager.update_phone(user["id"], data.phone)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
