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
import re
import json
import hashlib

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

# Initialize logger before importing DataManager
from Logger import Logger
Logger.initialize()

from data_manager import DataManager
import tax_calculator
from constants import VALID_TRANSACTION_TYPES
from models import (
    TransactionCreate, TransactionUpdate, TransactionResponse,
    CategoryPrediction, PredictBatchRequest, TransactionBulkUpdateRequest, TransactionBulkDeleteRequest,
    ApplyToSimilarRequest, ReimbursementCreate, ReimbursementResponse,
    SavingsAccountCreate, SavingsAccountUpdate, SavingsAccountResponse, SavingsRatePoint,
    LoanCreate, LoanUpdate, LoanResponse,
    AssetCreate, AssetUpdate, AssetResponse,
    AccountTransactionCreate, AccountTransactionResponse, AccountTransactionUpdate,
    AssetValueEventCreate, AssetValueEventResponse, AssetValueEventUpdate, AssetExpenseCreate, AssetExpenseResponse,
    StockTransactionCreate, CryptoTransactionCreate, HistoryPoint, NetWorthHistoryPoint,
    RealizedGainsResponse, TaxLossHarvestingResponse,
    SubscriptionCreate, SubscriptionUpdate, SubscriptionResponse,
    SubscriptionSpendingPoint, SubscriptionPriceChange, RecurringChargeSuggestion,
    DismissSuggestionRequest,
    PortfolioCreate, PortfolioUpdate, PortfolioResponse, PortfolioValue,
    ForecastOverrideUpdate,
    StockHoldingCreate, StockHoldingResponse,
    CryptoHoldingCreate, CryptoHoldingResponse,
    BudgetCreate, BudgetResponse,
    DashboardSummary, SpendingByCategory,
    CategoryList, ProfileData,
    TaxYearSettings, TaxJobCreate, TaxJobResponse, TaxScenarioRequest, RetirementWithdrawalRequest,
    ImportSourceCreate, ImportSourceResponse, ImportHistoryResponse, ImportConfirmRequest,
    ColumnMappingRequest,
    CashbackRuleCreate, CashbackRuleResponse, CashbackEarnedResponse, CashbackMonthEarned,
    ImportSourceStats,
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
    import_source_id: Optional[int] = None,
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
    if import_source_id:
        df = df[df['import_source_id'] == import_source_id]

    # Sort by date descending
    df = df.sort_values('date', ascending=False)

    # Pagination
    df = df.iloc[offset:offset + limit]
    return clean_df_for_json(df)


@app.get("/api/transactions/predict", response_model=Optional[CategoryPrediction])
def predict_transaction_category(description: str, type: Optional[str] = None):
    """Guess type/category/subcategory for a new description by matching
    against previously-categorized transactions. Returns null if no match -
    not a 404, since "no prediction" is an expected, normal outcome."""
    return data_manager.predict_transaction_type(description, type)


@app.post("/api/transactions/predict-batch")
def predict_transaction_categories_batch(request: PredictBatchRequest):
    """Same prediction, for many descriptions at once - used by the CSV
    import preview, which may need a guess for dozens/hundreds of rows."""
    return data_manager.predict_transaction_types_batch(request.descriptions)


@app.post("/api/transactions/bulk-update")
def bulk_update_transactions(request: TransactionBulkUpdateRequest):
    """Reassign type/category/subcategory on many selected transactions at
    once. Any field left null is not touched on any of them."""
    updated = data_manager.bulk_update_transactions(
        request.transaction_ids, type=request.type, category=request.category, subcategory=request.subcategory
    )
    return {"updated": updated}


@app.post("/api/transactions/apply-to-similar")
def apply_to_similar_transactions(request: ApplyToSimilarRequest):
    """Set type/category/subcategory/source on every transaction with this
    exact description - "Apply to All Similar" in the edit-transaction
    form, for propagating a correction across every repeat of the same
    merchant in one step instead of editing each one individually."""
    updated = data_manager.update_all_similar_transactions(
        request.description, request.type, request.category, request.subcategory,
        import_source_id=request.import_source_id,
    )
    return {"updated": updated}


@app.post("/api/transactions/bulk-delete")
def bulk_delete_transactions(request: TransactionBulkDeleteRequest):
    """Delete many selected transactions at once."""
    deleted = data_manager.bulk_delete_transactions(request.transaction_ids)
    return {"deleted": deleted}


@app.get("/api/transactions/{transaction_id}", response_model=TransactionResponse)
def get_transaction(transaction_id: int):
    """Get a single transaction"""
    df = data_manager.get_transactions_df()
    row = df[df['id'] == transaction_id]
    if row.empty:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return clean_df_for_json(row)[0]


@app.post("/api/transactions", response_model=TransactionResponse)
def create_transaction(transaction: TransactionCreate):
    """Create a new transaction"""
    new_id = data_manager.add_transaction(
        date=str(transaction.date),
        amount=transaction.amount,
        description=transaction.description,
        type=transaction.type,
        category=transaction.category,
        subcategory=transaction.subcategory,
        import_source_id=transaction.import_source_id,
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create transaction")

    return {
        "id": new_id,
        **{**transaction.model_dump(), "date": str(transaction.date)},
        "reimbursed_total": 0,
        "net_amount": transaction.amount,
    }


@app.put("/api/transactions/{transaction_id}")
def update_transaction(transaction_id: int, transaction: TransactionUpdate):
    """Update an existing transaction"""
    update_data = transaction.model_dump(exclude_unset=True)
    if 'date' in update_data:
        update_data['date'] = str(update_data['date'])
    # Distinguish "source not included in the request" (leave unchanged) from
    # "source explicitly sent as null" (clear it) - both come through as
    # import_source_id=None otherwise, since that's also the "not set" default.
    import_source_id_set = 'import_source_id' in update_data

    success = data_manager.update_transaction(
        transaction_id, _import_source_id_set=import_source_id_set, **update_data
    )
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
# REIMBURSEMENTS
# =============================================================================
# Money received back from someone else against a specific transaction - kept
# linked to (not merged into) the original transaction so its gross amount
# stays intact for credit card points/cash back, while dashboard/budget/
# spending totals read net_amount (see TransactionResponse / get_transactions_df).

@app.get("/api/transactions/{transaction_id}/reimbursements", response_model=List[ReimbursementResponse])
def get_reimbursements(transaction_id: int):
    """List reimbursements logged against a transaction"""
    return data_manager.get_reimbursements_for_transaction(transaction_id)


@app.post("/api/transactions/{transaction_id}/reimbursements", response_model=ReimbursementResponse)
def create_reimbursement(transaction_id: int, reimbursement: ReimbursementCreate):
    """Log a reimbursement against a transaction"""
    new_id = data_manager.add_reimbursement(
        transaction_id=transaction_id,
        date=str(reimbursement.date),
        amount=reimbursement.amount,
        notes=reimbursement.notes,
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create reimbursement")
    return {
        "id": new_id,
        "transaction_id": transaction_id,
        "date": str(reimbursement.date),
        "amount": reimbursement.amount,
        "notes": reimbursement.notes,
    }


@app.put("/api/reimbursements/{reimbursement_id}")
def update_reimbursement(reimbursement_id: int, reimbursement: ReimbursementCreate):
    """Update a logged reimbursement"""
    success = data_manager.update_reimbursement(
        reimbursement_id, date=str(reimbursement.date), amount=reimbursement.amount, notes=reimbursement.notes
    )
    if not success:
        raise HTTPException(status_code=404, detail="Reimbursement not found")
    return {"status": "updated", "id": reimbursement_id}


@app.delete("/api/reimbursements/{reimbursement_id}")
def delete_reimbursement(reimbursement_id: int):
    """Remove a logged reimbursement"""
    success = data_manager.delete_reimbursement(reimbursement_id)
    if not success:
        raise HTTPException(status_code=404, detail="Reimbursement not found")
    return {"status": "deleted", "id": reimbursement_id}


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


@app.get("/api/savings-accounts/rate-history", response_model=List[SavingsRatePoint])
def get_savings_rate_history():
    """Monthly savings rate (% of income saved) over time, derived from
    Income vs Contribution transactions - distinct from account balance
    history (which also reflects interest/market movement, not just
    saving behavior)."""
    return data_manager.get_savings_rate_history()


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
def get_loans(include_archived: bool = False):
    """Get all loans. Paid-off loans are archived (not deleted) and excluded
    by default - pass include_archived=true to see them too."""
    df = data_manager.get_loans_df(include_archived=include_archived)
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
        notes=loan.notes,
        home_value=loan.home_value,
        home_appreciation_rate=loan.home_appreciation_rate,
        property_tax_rate=loan.property_tax_rate,
        home_insurance_annual=loan.home_insurance_annual,
        home_insurance_rate=loan.home_insurance_rate,
        hoa_monthly=loan.hoa_monthly,
        upkeep_monthly=loan.upkeep_monthly,
        upkeep_rate=loan.upkeep_rate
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
        "notes": loan.notes,
        "home_value": loan.home_value,
        "home_appreciation_rate": loan.home_appreciation_rate,
        "property_tax_rate": loan.property_tax_rate,
        "home_insurance_annual": loan.home_insurance_annual,
        "home_insurance_rate": loan.home_insurance_rate,
        "hoa_monthly": loan.hoa_monthly,
        "upkeep_monthly": loan.upkeep_monthly,
        "upkeep_rate": loan.upkeep_rate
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
        notes=loan.notes,
        home_value=loan.home_value,
        home_appreciation_rate=loan.home_appreciation_rate,
        property_tax_rate=loan.property_tax_rate,
        home_insurance_annual=loan.home_insurance_annual,
        home_insurance_rate=loan.home_insurance_rate,
        hoa_monthly=loan.hoa_monthly,
        upkeep_monthly=loan.upkeep_monthly,
        upkeep_rate=loan.upkeep_rate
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
# ACCOUNT ACTIVITY (savings + loan contribution/withdrawal/payment ledger)
# =============================================================================

@app.get("/api/account-transactions", response_model=List[AccountTransactionResponse])
def get_account_transactions(account_type: Optional[str] = None, account_id: Optional[int] = None):
    """List logged account activity, optionally scoped to an account type or a single account"""
    return data_manager.get_account_transactions(account_type=account_type, account_id=account_id)


@app.post("/api/account-transactions", response_model=AccountTransactionResponse)
def create_account_transaction(entry: AccountTransactionCreate):
    """Log a contribution/withdrawal/interest/payment/adjustment against a savings account or loan"""
    if entry.account_type not in ('savings', 'loan'):
        raise HTTPException(status_code=400, detail="account_type must be 'savings' or 'loan'")
    new_id = data_manager.add_account_transaction(
        account_type=entry.account_type,
        account_id=entry.account_id,
        date=str(entry.date),
        event_type=entry.event_type,
        amount=entry.amount,
        notes=entry.notes,
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to log account activity")
    return {"id": new_id, **{**entry.model_dump(), "date": str(entry.date)}}


@app.put("/api/account-transactions/{transaction_id}")
def update_account_transaction(transaction_id: int, entry: AccountTransactionUpdate):
    """Edit a logged account activity entry in place, adjusting the account's
    balance by the difference between its old and new effect - fixes a
    data-entry mistake without losing the entry's identity."""
    update_data = entry.model_dump(exclude_unset=True)
    if 'date' in update_data:
        update_data['date'] = str(update_data['date'])
    success = data_manager.update_account_transaction(transaction_id, **update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Account activity entry not found")
    return {"status": "updated", "id": transaction_id}


@app.delete("/api/account-transactions/{transaction_id}")
def delete_account_transaction(transaction_id: int):
    """Delete a logged account activity entry and reverse its effect on the account's balance"""
    success = data_manager.delete_account_transaction(transaction_id)
    if not success:
        raise HTTPException(status_code=404, detail="Account activity entry not found")
    return {"status": "deleted", "id": transaction_id}


@app.get("/api/savings-accounts/{account_id}/history", response_model=List[HistoryPoint])
def get_savings_account_history(account_id: int):
    """Balance-over-time for one savings account, derived from its logged activity"""
    history = data_manager.get_account_balance_history('savings', account_id)
    return [{"date": h["date"], "value": h["balance"]} for h in history]


@app.get("/api/loans/{loan_id}/history", response_model=List[HistoryPoint])
def get_loan_history(loan_id: int):
    """Remaining-balance-over-time for one loan, derived from its logged payments"""
    history = data_manager.get_account_balance_history('loan', loan_id)
    return [{"date": h["date"], "value": h["balance"]} for h in history]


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


@app.get("/api/assets/{asset_id}/value-events", response_model=List[AssetValueEventResponse])
def get_asset_value_events(asset_id: int):
    """List value snapshots (appraisals, depreciation, etc) for one asset"""
    return data_manager.get_possession_value_events(asset_id)


@app.post("/api/assets/{asset_id}/value-events", response_model=AssetValueEventResponse)
def create_asset_value_event(asset_id: int, event: AssetValueEventCreate):
    """Log a value snapshot for an asset; updates current_value if this is the most recent one"""
    new_id = data_manager.add_possession_value_event(
        possession_id=asset_id, date=str(event.date), value=event.value, notes=event.notes
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to log value event")
    return {"id": new_id, "possession_id": asset_id, **{**event.model_dump(), "date": str(event.date)}}


@app.put("/api/assets/value-events/{event_id}")
def update_asset_value_event(event_id: int, event: AssetValueEventUpdate):
    """Edit a value snapshot in place and recompute current_value from
    whatever is now the most recent snapshot."""
    update_data = event.model_dump(exclude_unset=True)
    if 'date' in update_data:
        update_data['date'] = str(update_data['date'])
    success = data_manager.update_possession_value_event(event_id, **update_data)
    if not success:
        raise HTTPException(status_code=404, detail="Value event not found")
    return {"status": "updated", "id": event_id}


@app.delete("/api/assets/value-events/{event_id}")
def delete_asset_value_event(event_id: int):
    """Delete a value snapshot and recompute current_value from what remains"""
    success = data_manager.delete_possession_value_event(event_id)
    if not success:
        raise HTTPException(status_code=404, detail="Value event not found")
    return {"status": "deleted", "id": event_id}


@app.get("/api/assets/{asset_id}/expenses", response_model=List[AssetExpenseResponse])
def get_asset_expenses(asset_id: int):
    """List maintenance/repair/insurance/other costs logged for one asset"""
    return data_manager.get_asset_expenses(asset_id)


@app.post("/api/assets/{asset_id}/expenses", response_model=AssetExpenseResponse)
def create_asset_expense(asset_id: int, expense: AssetExpenseCreate):
    """Log an upkeep cost for an asset - never affects current_value, unlike a value event"""
    new_id = data_manager.add_asset_expense(
        possession_id=asset_id, date=str(expense.date), category=expense.category,
        amount=expense.amount, notes=expense.notes
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to log expense")
    return {"id": new_id, "possession_id": asset_id, **{**expense.model_dump(), "date": str(expense.date)}}


@app.delete("/api/assets/expenses/{expense_id}")
def delete_asset_expense(expense_id: int):
    """Delete a logged asset expense"""
    success = data_manager.delete_asset_expense(expense_id)
    if not success:
        raise HTTPException(status_code=404, detail="Expense not found")
    return {"status": "deleted", "id": expense_id}


@app.get("/api/assets/{asset_id}/history", response_model=List[HistoryPoint])
def get_asset_history(asset_id: int):
    """Value-over-time for one asset, derived from its logged value events"""
    events = data_manager.get_possession_value_events(asset_id)
    return [{"date": e["date"], "value": e["value"]} for e in sorted(events, key=lambda e: e["date"])]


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


@app.get("/api/subscriptions/spending-history", response_model=List[SubscriptionSpendingPoint])
def get_subscription_spending_history():
    """Total subscription spend per month, across all subscriptions"""
    return data_manager.get_subscription_spending_history()


@app.get("/api/subscriptions/price-changes", response_model=List[SubscriptionPriceChange])
def get_subscription_price_changes():
    """Detected amount changes between consecutive charges of the same subscription"""
    return data_manager.get_subscription_price_changes()


@app.get("/api/subscriptions/recurring-untracked", response_model=List[RecurringChargeSuggestion])
def get_recurring_untracked_charges():
    """Expense transactions that repeat monthly at a similar amount but aren't linked to a subscription"""
    return data_manager.detect_recurring_untracked_charges()


@app.post("/api/subscriptions/recurring-untracked/dismiss")
def dismiss_recurring_untracked_charge(request: DismissSuggestionRequest):
    """Hide a "Recurring Charges Found" suggestion so it stops reappearing"""
    data_manager.dismiss_subscription_suggestion(request.description)
    return {"status": "dismissed"}


# =============================================================================
# PORTFOLIOS & STOCK HOLDINGS
# =============================================================================

@app.get("/api/portfolios", response_model=List[PortfolioResponse])
def get_portfolios():
    """Get all portfolios"""
    return data_manager.get_portfolios()


@app.get("/api/portfolios/values", response_model=List[PortfolioValue])
def get_portfolio_values():
    """Per-portfolio market value - same price sources as /dashboard/summary's
    total_investments (get_all_securities_with_data/get_all_crypto_with_data
    cached prices, falling back to cost basis), just grouped by portfolio_id
    instead of summed globally, so these always sum to that same grand
    total. Includes an 'Unassigned' bucket (portfolio_id null in the
    response) for holdings with no portfolio assigned."""
    portfolios = data_manager.get_portfolios()
    stock_holdings_df = data_manager.get_stock_holdings_df()
    crypto_holdings_df = data_manager.get_crypto_holdings_df()
    stock_prices = {s['symbol']: s['price'] for s in data_manager.get_all_securities_with_data() if s.get('price')}
    crypto_prices = {c['coin_id']: c['price'] for c in data_manager.get_all_crypto_with_data() if c.get('price')}

    def stock_value_for(portfolio_id: Optional[int]) -> float:
        if stock_holdings_df.empty:
            return 0.0
        rows = stock_holdings_df[stock_holdings_df['portfolio_id'] == portfolio_id] if portfolio_id is not None \
            else stock_holdings_df[stock_holdings_df['portfolio_id'].isna()]
        return sum(
            h['shares'] * (stock_prices.get(h['symbol']) or h['purchase_price'] or 0)
            for _, h in rows.iterrows()
        )

    def crypto_value_for(portfolio_id: Optional[int]) -> float:
        if crypto_holdings_df.empty:
            return 0.0
        rows = crypto_holdings_df[crypto_holdings_df['portfolio_id'] == portfolio_id] if portfolio_id is not None \
            else crypto_holdings_df[crypto_holdings_df['portfolio_id'].isna()]
        return sum(
            h['amount'] * (crypto_prices.get(h['coin_id']) or h['purchase_price'] or 0)
            for _, h in rows.iterrows()
        )

    results = []
    for p in portfolios:
        stock_value = stock_value_for(p['id'])
        crypto_value = crypto_value_for(p['id'])
        cash_balance = p.get('cash_balance') or 0
        results.append({
            "portfolio_id": p['id'],
            "name": p['name'],
            "stock_value": stock_value,
            "crypto_value": crypto_value,
            "cash_balance": cash_balance,
            "total_value": stock_value + crypto_value + cash_balance,
        })

    unassigned_stock = stock_value_for(None)
    unassigned_crypto = crypto_value_for(None)
    if unassigned_stock or unassigned_crypto:
        results.append({
            "portfolio_id": None,
            "name": "Unassigned",
            "stock_value": unassigned_stock,
            "crypto_value": unassigned_crypto,
            "cash_balance": 0,
            "total_value": unassigned_stock + unassigned_crypto,
        })

    return results


@app.post("/api/portfolios")
def create_portfolio(portfolio: PortfolioCreate):
    """Create a new portfolio"""
    new_id = data_manager.create_portfolio(
        name=portfolio.name,
        description=portfolio.description,
        count_in_networth=portfolio.count_in_networth,
        cash_balance=portfolio.cash_balance
    )
    if not new_id:
        raise HTTPException(status_code=400, detail="Failed to create portfolio")
    return {"id": new_id, **portfolio.model_dump()}


@app.put("/api/portfolios/{portfolio_id}")
def update_portfolio(portfolio_id: int, portfolio: PortfolioUpdate):
    """Update a portfolio's name/description/count_in_networth/cash_balance"""
    success = data_manager.update_portfolio(
        portfolio_id,
        name=portfolio.name,
        description=portfolio.description,
        count_in_networth=portfolio.count_in_networth,
        cash_balance=portfolio.cash_balance,
    )
    if not success:
        raise HTTPException(status_code=404, detail="Portfolio not found or no changes provided")
    return {"status": "updated", "id": portfolio_id}


@app.delete("/api/portfolios/{portfolio_id}")
def delete_portfolio(portfolio_id: int, delete_holdings: bool = False):
    """Delete a portfolio"""
    success = data_manager.delete_portfolio(portfolio_id, delete_holdings=delete_holdings)
    if not success:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return {"status": "deleted", "id": portfolio_id}


# =============================================================================
# FORECAST OVERRIDES
# =============================================================================

@app.get("/api/forecast/overrides")
def get_forecast_overrides():
    """Every saved per-item rate/contribution override for the Forecast
    page, keyed by its `${type}-${id}` item key."""
    return data_manager.get_forecast_overrides()


@app.put("/api/forecast/overrides/{item_key}")
def save_forecast_override(item_key: str, override: ForecastOverrideUpdate):
    """Create or update one forecast item's override."""
    success = data_manager.save_forecast_override(
        item_key, rate=override.rate, contribution=override.contribution
    )
    if not success:
        raise HTTPException(status_code=400, detail="Failed to save forecast override")
    return {"status": "saved", "item_key": item_key}


@app.get("/api/stock-holdings", response_model=List[StockHoldingResponse])
def get_stock_holdings(portfolio_id: Optional[int] = None, include_archived: bool = False):
    """Get stock holdings, optionally filtered by portfolio. Fully-sold
    positions are archived (not deleted) and excluded by default - pass
    include_archived=true to see them too."""
    if portfolio_id is not None:
        df = data_manager.get_portfolio_holdings(portfolio_id if portfolio_id != -1 else None)
    else:
        df = data_manager.get_stock_holdings_df(include_archived=include_archived)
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


@app.post("/api/stock-holdings/{holding_id}/buy")
def buy_more_stock(holding_id: int, transaction: StockTransactionCreate):
    """Add shares to an existing holding"""
    success = data_manager.buy_more_stock(
        holding_id=holding_id, shares=transaction.shares, price_per_share=transaction.price_per_share,
        date=str(transaction.date), notes=transaction.notes
    )
    if not success:
        raise HTTPException(status_code=404, detail="Holding not found")
    return {"status": "updated", "id": holding_id}


@app.post("/api/stock-holdings/{holding_id}/sell")
def sell_stock(holding_id: int, transaction: StockTransactionCreate):
    """Sell shares from an existing holding"""
    success = data_manager.sell_stock_holding(
        holding_id=holding_id, shares_to_sell=transaction.shares, price_per_share=transaction.price_per_share,
        sell_date=str(transaction.date)
    )
    if not success:
        raise HTTPException(status_code=400, detail="Failed to sell - holding not found or insufficient shares")
    return {"status": "updated", "id": holding_id}


@app.get("/api/stock-holdings/{holding_id}/transactions")
def get_stock_holding_transactions(holding_id: int):
    """Buy/sell history for one stock holding"""
    holding = data_manager.get_stock_holding(holding_id)
    if not holding:
        raise HTTPException(status_code=404, detail="Holding not found")
    df = data_manager.get_stock_transactions(symbol=holding['symbol'])
    return clean_df_for_json(df)


@app.get("/api/stock-holdings/{holding_id}/history", response_model=List[HistoryPoint])
def get_stock_holding_history(holding_id: int):
    """Share-count-over-time for one stock holding's symbol"""
    holding = data_manager.get_stock_holding(holding_id)
    if not holding:
        raise HTTPException(status_code=404, detail="Holding not found")
    history = data_manager.get_stock_shares_history(holding['symbol'])
    return [{"date": h["date"], "value": h["shares"]} for h in history]


# =============================================================================
# CRYPTO HOLDINGS
# =============================================================================

@app.get("/api/crypto-holdings", response_model=List[CryptoHoldingResponse])
def get_crypto_holdings(portfolio_id: Optional[int] = None, include_archived: bool = False):
    """Get crypto holdings, optionally filtered by portfolio. Fully-sold
    positions are archived (not deleted) and excluded by default - pass
    include_archived=true to see them too."""
    df = data_manager.get_crypto_holdings_df(portfolio_id, include_archived=include_archived)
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


@app.post("/api/crypto-holdings/{holding_id}/buy")
def buy_more_crypto(holding_id: int, transaction: CryptoTransactionCreate):
    """Add to an existing crypto holding"""
    success = data_manager.buy_more_crypto(
        holding_id=holding_id, amount=transaction.amount, price_per_unit=transaction.price_per_unit,
        date=str(transaction.date), notes=transaction.notes
    )
    if not success:
        raise HTTPException(status_code=404, detail="Holding not found")
    return {"status": "updated", "id": holding_id}


@app.post("/api/crypto-holdings/{holding_id}/sell")
def sell_crypto(holding_id: int, transaction: CryptoTransactionCreate):
    """Sell from an existing crypto holding"""
    success = data_manager.sell_crypto_holding(
        holding_id=holding_id, amount_to_sell=transaction.amount, price_per_unit=transaction.price_per_unit,
        sell_date=str(transaction.date)
    )
    if not success:
        raise HTTPException(status_code=400, detail="Failed to sell - holding not found or insufficient amount")
    return {"status": "updated", "id": holding_id}


@app.get("/api/crypto-holdings/{holding_id}/transactions")
def get_crypto_holding_transactions(holding_id: int):
    """Buy/sell history for one crypto holding"""
    holding = data_manager.get_crypto_holding(holding_id)
    if not holding:
        raise HTTPException(status_code=404, detail="Holding not found")
    df = data_manager.get_crypto_transactions(coin_id=holding['coin_id'])
    return clean_df_for_json(df)


@app.get("/api/crypto-holdings/{holding_id}/history", response_model=List[HistoryPoint])
def get_crypto_holding_history(holding_id: int):
    """Amount-held-over-time for one crypto holding's coin"""
    holding = data_manager.get_crypto_holding(holding_id)
    if not holding:
        raise HTTPException(status_code=404, detail="Holding not found")
    history = data_manager.get_crypto_amount_history(holding['coin_id'])
    return [{"date": h["date"], "value": h["amount"]} for h in history]


@app.get("/api/investments/realized-gains", response_model=RealizedGainsResponse)
def get_realized_gains():
    """Every logged stock/crypto sale with its realized gain/loss, combined and sorted by date"""
    stock_gains = [
        {
            "id": g["id"], "asset_type": "stock", "symbol": g["symbol"],
            "quantity": g["shares"], "price": g["price_per_share"],
            "date": g["transaction_date"], "realized_gain": g["realized_gain"],
        }
        for g in data_manager.get_stock_realized_gains()
    ]
    crypto_gains = [
        {
            "id": g["id"], "asset_type": "crypto", "symbol": g["symbol"],
            "quantity": g["amount"], "price": g["price_per_unit"],
            "date": g["transaction_date"], "realized_gain": g["realized_gain"],
        }
        for g in data_manager.get_crypto_realized_gains()
    ]
    combined = sorted(stock_gains + crypto_gains, key=lambda g: g["date"], reverse=True)
    total = data_manager.get_total_stock_realized_gains() + data_manager.get_total_crypto_realized_gains()
    return {"total": total, "gains": combined}


@app.get("/api/investments/tax-loss-harvesting", response_model=TaxLossHarvestingResponse)
def get_tax_loss_harvesting():
    """Currently-held stock/crypto positions priced below their average cost
    basis - candidates to sell for a deductible capital loss, weighed against
    this year's realized gains so far. Doesn't account for wash-sale rules
    (selling and rebuying the same security within 30 days disallows the
    loss) - that's left for the user to check before acting on this."""
    stock_candidates = [
        {**c, "asset_type": "stock"} for c in data_manager.get_stock_tax_loss_candidates()
    ]
    crypto_candidates = [
        {**c, "asset_type": "crypto"} for c in data_manager.get_crypto_tax_loss_candidates()
    ]
    candidates = sorted(stock_candidates + crypto_candidates, key=lambda c: c["unrealized_loss"])
    total_losses = -sum(c["unrealized_loss"] for c in candidates)

    current_year = str(datetime.now().year)
    realized_this_year = sum(
        g["realized_gain"] for g in data_manager.get_stock_realized_gains()
        if g["transaction_date"] and str(g["transaction_date"]).startswith(current_year)
    ) + sum(
        g["realized_gain"] for g in data_manager.get_crypto_realized_gains()
        if g["transaction_date"] and str(g["transaction_date"]).startswith(current_year)
    )

    return {
        "candidates": candidates,
        "total_unrealized_losses": total_losses,
        "realized_gains_this_year": realized_this_year,
        "net_after_harvesting": realized_this_year - total_losses,
    }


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
    """Get current crypto price from the cached DB data (same source as
    /crypto/cached) - fast and reliable, no live CoinGecko call on every
    click. Previously called a CryptoCache.get_price() that doesn't exist
    and always 400'd."""
    try:
        cryptos = data_manager.get_all_crypto_with_data()
        match = next((c for c in cryptos if c['coin_id'] == coin_id), None)
        if not match or match.get('price') is None:
            raise HTTPException(status_code=404, detail="Crypto not found - try refreshing")
        return {
            "usd": match['price'],
            "usd_24h_change": match.get('change_percent'),
            "lastUpdated": match.get('last_updated'),
        }
    except HTTPException:
        raise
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

        # Check if data is stale, relative to the real current date
        dates = sorted(history_all.keys())
        latest_data_date = datetime.strptime(dates[-1], '%Y-%m-%d')
        days_old = (datetime.now() - latest_data_date).days
        is_stale = days_old > 5

        # Period windows are anchored to the latest date we actually have
        # cached, not to "now" - weekends/holidays (and any refresh lag)
        # mean the newest close is routinely a few days behind today, and
        # anchoring to "now" would make short periods (1mo, 1w) come back
        # empty even right after a successful refresh.
        end_date = latest_data_date

        # Calculate start date based on period - 'all' means from inception,
        # i.e. the earliest date actually cached, no filtering needed. Every
        # other period fetches one extra day beyond what was asked for, so
        # the plot always has one point *before* the requested window as a
        # baseline to compare against - without it, "1 Day" would often
        # render a single dangling point with nothing to show the move
        # against.
        if period == 'all':
            start_str = dates[0]
        else:
            if period == '1d':
                start_date = end_date - timedelta(days=2)
            elif period == '5d' or period == '1w':
                start_date = end_date - timedelta(days=8)
            elif period == '1mo':
                start_date = end_date - timedelta(days=31)
            elif period == '3mo':
                start_date = end_date - timedelta(days=91)
            elif period == '6mo':
                start_date = end_date - timedelta(days=181)
            elif period == '1y':
                start_date = end_date - timedelta(days=366)
            elif period == '2y':
                start_date = end_date - timedelta(days=731)
            elif period == '5y':
                start_date = end_date - timedelta(days=1826)
            else:
                start_date = end_date - timedelta(days=366)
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
def get_budgets(year: Optional[int] = None):
    """Get all budgets for a year (defaults to the current calendar year) -
    both monthly and yearly-period budgets, merged into one list (each item
    carries its own period_type so the caller can tell them apart)."""
    monthly = data_manager.get_budgets(period_type='monthly', year=year)
    yearly = data_manager.get_budgets(period_type='yearly', year=year)
    return (monthly or []) + (yearly or [])


@app.post("/api/budgets")
def save_budgets(budgets: List[BudgetCreate], year: Optional[int] = None):
    """Save budgets for a year (replaces existing budgets for that year).
    Each item carries its own period_type - split and saved per period_type,
    since save_budgets wholesale-replaces one period_type's rows at a time.
    Both 'monthly' and 'yearly' are always saved (as an empty dict if the
    request has none of that type), so removing every budget of one period
    actually clears it rather than leaving the old rows in place."""
    by_period: dict = {'monthly': {}, 'yearly': {}}
    for b in budgets:
        period = b.period_type if b.period_type in by_period else 'monthly'
        by_period[period][b.category] = b.amount

    success = all(
        data_manager.save_budgets(categories, period_type=period, year=year)
        for period, categories in by_period.items()
    )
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

    # Calculate totals - expenses are net of any logged reimbursements (the
    # money that actually stayed out of pocket), while amount itself (used
    # for cash back/points elsewhere) stays untouched.
    total_income = df[df['type'] == 'Income']['amount'].sum() if not df.empty else 0
    total_expenses = df[df['type'] == 'Expense']['net_amount'].sum() if not df.empty else 0

    # Net worth tracks actual current balances - savings, physical assets,
    # and investments, minus debt - not a running total of transactions
    # (which may be missing history and would misstate the real total).
    total_savings = data_manager.get_total_savings_balance()
    total_assets = data_manager.get_total_possessions_value() or 0

    # Real investment value from the live stock/crypto holdings (market
    # price if cached, else cost basis) - NOT the legacy `investments` table
    # (401k/IRA placeholders with no live UI, unrelated to actual holdings).
    stock_holdings_df = data_manager.get_stock_holdings_df()
    stock_prices = {s['symbol']: s['price'] for s in data_manager.get_all_securities_with_data() if s.get('price')}
    stock_value = sum(
        h['shares'] * (stock_prices.get(h['symbol']) or h['purchase_price'] or 0)
        for _, h in stock_holdings_df.iterrows()
    ) if not stock_holdings_df.empty else 0.0

    crypto_holdings_df = data_manager.get_crypto_holdings_df()
    crypto_prices = {c['coin_id']: c['price'] for c in data_manager.get_all_crypto_with_data() if c.get('price')}
    crypto_value = sum(
        h['amount'] * (crypto_prices.get(h['coin_id']) or h['purchase_price'] or 0)
        for _, h in crypto_holdings_df.iterrows()
    ) if not crypto_holdings_df.empty else 0.0

    total_investments = stock_value + crypto_value

    # Calculate total debt from loans
    loans_df = data_manager.get_loans_df()
    total_debt = 0.0
    if not loans_df.empty:
        for _, loan in loans_df.iterrows():
            remaining = data_manager.get_loan_remaining_balance(loan['id'])
            if remaining is not None:
                total_debt += remaining

    net_worth = total_savings + total_assets + total_investments - total_debt

    return {
        "total_income": total_income,
        "total_expenses": total_expenses,
        "net_savings": total_income - total_expenses,
        "net_worth": net_worth,
        "total_savings": total_savings,
        "total_assets": total_assets,
        "total_investments": total_investments,
        "total_debt": total_debt
    }


@app.get("/api/dashboard/net-worth-history", response_model=List[NetWorthHistoryPoint])
def get_net_worth_history(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
):
    """Net worth over time, combining each component's own real history
    (savings/loan activity, asset value events, investment buy/sell ledger)
    rather than deriving it from day-to-day transactions. Each point also
    carries the per-category breakdown for the composition chart."""
    return data_manager.get_net_worth_history(
        start_date=str(start_date) if start_date else None,
        end_date=str(end_date) if end_date else None,
    )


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

    # Group by category - blank/missing categories (uncategorized imports)
    # collapse into one labeled bucket instead of an unlabeled chart slice
    df = df.copy()
    df['category'] = df['category'].replace('', 'Uncategorized').fillna('Uncategorized')
    by_category = df.groupby('category')['net_amount'].sum().sort_values(ascending=False)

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
    retirement_deferral_limit = tax_calculator.get_retirement_deferral_limit(year)

    return {
        "settings": year_data,
        "jobs": jobs,
        "calculation": calculation,
        "federal_brackets": federal_brackets,
        "retirement_deferral_limit": retirement_deferral_limit,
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


@app.post("/api/tax/calculate")
def calculate_tax_scenario(request: TaxScenarioRequest):
    """Stateless tax calculation for one or more hypothetical jobs - never
    written to tax_jobs. Used by the Taxes tab's "Compare Jobs" tool (one job
    per scenario) and "Roth vs Traditional" tool (the real year's full jobs
    list, with contribution percents redistributed) without persisting a
    scratch entry into real tax history."""
    year_data = {
        'year': request.year,
        'filing_status': request.settings.filing_status,
        'dependents': request.settings.dependents,
        'deduction_type': request.settings.deduction_type,
        'other_credits': request.settings.other_credits,
    }
    job_dicts = [job.model_dump(mode='json') for job in request.jobs]
    calculation = tax_calculator.calculate_combined_year_taxes(year_data, job_dicts)
    # Scoped to this scenario's own filing status, which can differ from the
    # real selected year's settings - can't just reuse the year's already-
    # fetched federal_brackets like the main calculator does.
    federal_brackets = tax_calculator.get_federal_brackets_formatted(request.year, request.settings.filing_status)
    return {"calculation": calculation, "federal_brackets": federal_brackets}


@app.post("/api/tax/retirement-withdrawal")
def calculate_retirement_withdrawal(request: RetirementWithdrawalRequest):
    """Projects the tax on an expected annual retirement withdrawal, comparing
    a fully-traditional withdrawal (taxed as ordinary income then, no FICA)
    against a fully-Roth withdrawal (tax-free). Inflates federal/state
    brackets and the withdrawal amount forward by years_until_retirement at
    the given inflation_rate so the comparison uses future-dollar numbers."""
    return tax_calculator.calculate_retirement_withdrawal_tax(
        request.annual_withdrawal,
        request.years_until_retirement,
        request.inflation_rate,
        request.filing_status,
        request.state,
    )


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


@app.get("/api/import-sources/{source_id}/stats", response_model=ImportSourceStats)
def get_import_source_stats(source_id: int):
    """Actual transaction-level coverage for a source (count + date span),
    including transactions associated via duplicate-matching on a re-import."""
    return data_manager.get_source_transaction_stats(source_id)


@app.get("/api/import-sources/{source_id}/cashback-rules", response_model=List[CashbackRuleResponse])
def get_cashback_rules(source_id: int):
    """List a credit card's cash-back rate rules (category-specific + the catch-all 'everything else' rate)"""
    return data_manager.get_cashback_rules(source_id)


@app.post("/api/import-sources/{source_id}/cashback-rules", response_model=CashbackRuleResponse)
def save_cashback_rule(source_id: int, rule: CashbackRuleCreate):
    """Create or update this source's rule for a category (at most one rule per category)"""
    rule_id = data_manager.save_cashback_rule(source_id, rule.category, rule.rate)
    if not rule_id:
        raise HTTPException(status_code=400, detail="Failed to save cash-back rule")
    return {"id": rule_id, "import_source_id": source_id, **rule.model_dump()}


@app.delete("/api/import-sources/cashback-rules/{rule_id}")
def delete_cashback_rule(rule_id: int):
    """Delete a cash-back rule"""
    success = data_manager.delete_cashback_rule(rule_id)
    if not success:
        raise HTTPException(status_code=404, detail="Cash-back rule not found")
    return {"status": "deleted", "id": rule_id}


@app.get("/api/import-sources/{source_id}/cashback-earned", response_model=CashbackEarnedResponse)
def get_cashback_earned(source_id: int):
    """Total cash back earned on this card, matching its Expense transactions against its rules"""
    return data_manager.calculate_cashback_earned(source_id)


@app.get("/api/import-sources/{source_id}/cashback-earned-by-month", response_model=List[CashbackMonthEarned])
def get_cashback_earned_by_month(source_id: int):
    """Cash back earned on this card, bucketed by month - same rule-matching
    as /cashback-earned, split out over time instead of a single lifetime total"""
    return data_manager.calculate_cashback_earned_by_month(source_id)


# Semantic role -> ordered list of header aliases (case-insensitive,
# checked in priority order). Replaces per-field nested .get() fallback
# chains with one explicit, extensible table - see
# IMPORT_CATEGORIZATION_PLAN.html §6. transaction_date and posted_date are
# deliberately separate roles (not one shared alias list) so a CSV with
# both can never have "settlement date" silently win over "when the
# purchase actually happened" - date resolution below always checks
# transaction_date first.
COLUMN_ALIASES = {
    'transaction_date': ['date', 'transaction date', 'trans date', 'purchase date'],
    'posted_date': ['posted date', 'post date', 'posting date'],
    'description': ['description', 'memo', 'payee'],
    'amount': ['amount'],
    'debit': ['debit'],
    'credit': ['credit'],
    'category': ['category'],
    'subcategory': ['subcategory'],
    # The CSV's OWN type tag (Chase: Sale/Payment/Return; this app's own
    # export: Expense/Income/Contribution) - not necessarily this app's
    # semantic type, see normalized_type below.
    'raw_type': ['type'],
    'source': ['source'],
}

# Tried in order against a raw date string until one parses - covers this
# app's own ISO export plus the US-style and spelled-out formats seen in
# real bank/card exports this session.
_DATE_FORMATS = ['%Y-%m-%d', '%m/%d/%Y', '%m/%d/%y', '%d/%m/%Y', '%B %d, %Y', '%b %d, %Y']


def _normalize_date(raw: str) -> str:
    """Best-effort conversion to ISO YYYY-MM-DD. Downstream code (gap
    detection, date-range sorting, the frontend's date picker) all assume
    ISO - silently leaving a date unparsed would previously have broken
    date.fromisoformat() the moment a source_id was selected, and corrupted
    sort order (lexicographic sort of "MM/DD/YYYY" strings is not
    chronological). Returns the original string if nothing matches, rather
    than dropping the row - an unparsed date is still visible and editable
    in the preview, which is better than silently losing the row."""
    raw = (raw or '').strip()
    if not raw:
        return ''
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).strftime('%Y-%m-%d')
        except ValueError:
            continue
    return raw


def _detect_column_mapping(headers: List[str]) -> dict:
    """Auto-detect which actual CSV header (if any) fills each semantic
    role, by walking each role's alias list in priority order against the
    file's real headers (case-insensitive). Returns the ORIGINAL header
    string (preserving its real casing) so it can be shown back to the
    user and round-tripped as an override."""
    lower_to_original = {h.lower(): h for h in headers}
    mapping: dict = {}
    for role, aliases in COLUMN_ALIASES.items():
        mapping[role] = None
        for alias in aliases:
            if alias in lower_to_original:
                mapping[role] = lower_to_original[alias]
                break
    return mapping


def _parse_csv_amount(row: dict, mapping: dict) -> Optional[float]:
    """Amount for a CSV row, or None if the row should be skipped entirely.

    Some credit card exports (e.g. Capital One) use separate Debit/Credit
    columns instead of one signed Amount column: Debit holds purchases
    (real expenses), Credit holds payments/refunds (e.g. your own payment
    back to the card issuer) - those aren't expenses, so rows with a Credit
    value and no Debit value are skipped rather than imported.
    """
    debit_header = mapping.get('debit')
    credit_header = mapping.get('credit')
    if debit_header or credit_header:
        debit = (row.get(debit_header, '') or '').strip() if debit_header else ''
        if not debit:
            return None
        try:
            return float(debit.replace(',', ''))
        except ValueError:
            return None

    amount_header = mapping.get('amount')
    raw = row.get(amount_header, 0) if amount_header else 0
    try:
        return float(str(raw).replace(',', '') or 0)
    except ValueError:
        return None


@app.post("/api/import/csv")
async def import_csv_preview(
    file: UploadFile = File(...),
    source_id: Optional[int] = Form(None),
    column_mapping: Optional[str] = Form(None),
):
    """Parse CSV and return preview with duplicate detection, a content hash for
    re-import detection, the file's derived date range, and (if a source is
    given) a warning if that range doesn't line up with the source's last import.

    column_mapping (JSON object, role -> header string or null) lets the
    caller override auto-detection for specific roles - used when the user
    corrects a wrong guess in the preview UI. Precedence, highest first:
    this per-call override > the source's previously-saved mapping (if
    source_id is given and has one) > fresh auto-detection.
    """
    contents = await file.read()
    decoded = contents.decode('utf-8')
    file_hash = hashlib.sha256(contents).hexdigest()

    reader = csv.DictReader(io.StringIO(decoded))
    headers = reader.fieldnames or []
    detected_mapping = _detect_column_mapping(headers)

    effective_mapping = dict(detected_mapping)
    if source_id:
        saved_mapping = data_manager.get_import_source_column_mapping(source_id)
        if saved_mapping:
            for role, header in saved_mapping.items():
                if role not in effective_mapping:
                    continue
                # A saved null means "deliberately cleared" - always apply
                # that. A saved header string is only trusted if this file
                # actually has it - a saved mapping from a prior,
                # differently-shaped export shouldn't point at a column
                # that doesn't exist here.
                if header is None or header in headers:
                    effective_mapping[role] = header
    if column_mapping:
        try:
            overrides = json.loads(column_mapping)
            for role, header in overrides.items():
                if role in effective_mapping:
                    effective_mapping[role] = header or None
        except (json.JSONDecodeError, TypeError, AttributeError):
            pass

    transactions = []

    existing_df = data_manager.get_transactions_df()

    for row in reader:
        amount = _parse_csv_amount(row, effective_mapping)
        if amount is None:
            continue

        # A card issuer's own "Type" column (Chase: Sale/Payment/Return/
        # Adjustment, etc.) is NOT this app's Income/Expense/Contribution
        # type - only trust it as the app type if it already is one of
        # those three (e.g. this app's own CSV export round-tripping).
        # Otherwise default to Expense (true for virtually every row of a
        # card statement) and keep the untouched raw tag separately so the
        # frontend's payment-detection heuristic can still see "Payment".
        raw_type_header = effective_mapping.get('raw_type')
        raw_type = row.get(raw_type_header, '') if raw_type_header else ''
        normalized_type = raw_type if raw_type in VALID_TRANSACTION_TYPES else 'Expense'

        date_header = effective_mapping.get('transaction_date') or effective_mapping.get('posted_date')
        desc_header = effective_mapping.get('description')
        category_header = effective_mapping.get('category')
        subcategory_header = effective_mapping.get('subcategory')
        source_header = effective_mapping.get('source')

        tx = {
            "date": _normalize_date(row.get(date_header, '')) if date_header else '',
            # Card/bank exports commonly sign a single Amount column
            # (Chase: negative = purchase, positive = payment/credit) - this
            # app's model stores amount as an unsigned magnitude with
            # direction carried entirely by `type` instead (transactions.amount
            # has a DB-level amount >= 0 check, enforced again in
            # add_transaction). Un-signing here, not in _parse_csv_amount,
            # keeps the Debit/Credit branch (already unsigned) untouched.
            "amount": abs(amount),
            "description": row.get(desc_header, '') if desc_header else '',
            "type": normalized_type,
            "raw_type": raw_type,
            "category": row.get(category_header, '') if category_header else '',
            "subcategory": row.get(subcategory_header, '') if subcategory_header else '',
            # Carried through so confirm can fall back to it when the user
            # doesn't pick a source from the dropdown (e.g. re-importing a
            # file this app exported, which already has a source column).
            "source_name": (row.get(source_header) or '').strip() or None if source_header else None,
        }

        # Check for duplicates. is_duplicate (exact date+amount+description)
        # is the strict signal already relied on elsewhere (auto-unchecked,
        # associated with the source on confirm instead of re-inserted).
        # possible_duplicate (amount+description only, any date) is a
        # softer, additional signal for e.g. the same statement line
        # reported under a slightly different date - it's surfaced but
        # deliberately doesn't drive confirm's insert/associate logic,
        # since a recurring charge (same amount+description every month)
        # would otherwise look identical to a true duplicate.
        is_duplicate = False
        possible_duplicate = False
        if not existing_df.empty:
            exact_matches = existing_df[
                (existing_df['date'] == tx['date']) &
                (existing_df['amount'] == tx['amount']) &
                (existing_df['description'] == tx['description'])
            ]
            is_duplicate = not exact_matches.empty
            if not is_duplicate:
                loose_matches = existing_df[
                    (existing_df['amount'] == tx['amount']) &
                    (existing_df['description'] == tx['description'])
                ]
                possible_duplicate = not loose_matches.empty

        tx['is_duplicate'] = is_duplicate
        tx['possible_duplicate'] = possible_duplicate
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
        "available_columns": headers,
        "detected_mapping": effective_mapping,
    }


@app.get("/api/import-sources/{source_id}/column-mapping")
def get_import_source_column_mapping(source_id: int):
    """The role -> CSV header mapping previously saved for this source (via
    PUT below), or null if the user has never corrected one."""
    return {"mapping": data_manager.get_import_source_column_mapping(source_id)}


@app.put("/api/import-sources/{source_id}/column-mapping")
def save_import_source_column_mapping(source_id: int, request: ColumnMappingRequest):
    """Save a corrected role -> CSV header mapping for this source, so
    future imports from it auto-apply the correction instead of re-asking."""
    success = data_manager.save_import_source_column_mapping(source_id, request.mapping)
    if not success:
        raise HTTPException(status_code=404, detail="Import source not found")
    return {"status": "saved"}


@app.post("/api/import/csv/confirm")
def confirm_csv_import(request: ImportConfirmRequest):
    """Import transactions from CSV, and record the import in history if a source was given.

    Rows the user left checked (selected=True) are inserted as new transactions,
    tagged with the chosen source. Rows recognized as duplicates and left
    unchecked (selected=False, is_duplicate=True) are NOT re-inserted, but the
    already-existing transaction they matched is still associated with the
    chosen source - re-importing a statement under "Capital One" should make
    its coverage reflect those transactions even though they already existed.

    If no source was picked from the dropdown (source_id is None), each row's
    own "source" column (if the CSV has one - e.g. a file this app exported)
    is used instead, resolved per row rather than forcing one source for the
    whole file, so a consolidated multi-source export can round-trip correctly.
    """
    resolved_source_cache: dict = {}

    def resolve_source_id(source_name: Optional[str]) -> Optional[int]:
        if request.source_id:
            return request.source_id
        if not source_name:
            return None
        if source_name not in resolved_source_cache:
            resolved_source_cache[source_name] = data_manager.create_import_source(source_name, 'other')
        return resolved_source_cache[source_name]

    imported = 0
    associated = 0
    # Indices (into request.transactions, i.e. 1:1 with the frontend's
    # preview array) of rows that were selected for import but failed -
    # returned so the frontend can keep exactly these rows in the preview
    # instead of wiping the user's classification work on a partial
    # failure (this is what silently dropped a whole batch to "Imported 0"
    # with no recovery before - see IMPORT_CATEGORIZATION_PLAN.html).
    failed_indices: List[int] = []
    for i, tx in enumerate(request.transactions):
        effective_source_id = resolve_source_id(tx.source_name)
        if tx.selected:
            success = data_manager.add_transaction(
                date=str(tx.date),
                amount=tx.amount,
                description=tx.description,
                type=tx.type,
                category=tx.category,
                subcategory=tx.subcategory,
                import_source_id=effective_source_id,
            )
            if success:
                imported += 1
            else:
                failed_indices.append(i)
        elif tx.is_duplicate and effective_source_id:
            updated = data_manager.associate_transaction_with_source(
                date=str(tx.date),
                amount=tx.amount,
                description=tx.description,
                import_source_id=effective_source_id,
            )
            associated += updated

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

    return {
        "imported": imported,
        "associated": associated,
        "total": len(request.transactions),
        "failed_indices": failed_indices,
    }


@app.get("/api/export/csv")
def export_to_csv(import_source_id: Optional[int] = None):
    """Export transactions to CSV - all of them, or just one import source
    (e.g. one credit card) when import_source_id is given"""
    df = data_manager.get_transactions_df()
    if df.empty:
        raise HTTPException(status_code=404, detail="No transactions to export")

    filename = "transactions.csv"
    if import_source_id:
        df = df[df['import_source_id'] == import_source_id]
        if df.empty:
            raise HTTPException(status_code=404, detail="No transactions to export for this source")
        source_name = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(df['source'].iloc[0])).strip('_').lower()
        filename = f"transactions_{source_name or import_source_id}.csv"

    output = io.StringIO()
    df.to_csv(output, index=False)
    output.seek(0)

    return StreamingResponse(
        io.BytesIO(output.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# =============================================================================
# STOCK DATA (Yahoo Finance wrapper)
# =============================================================================

@app.get("/api/stocks/{symbol}/quote")
def get_stock_quote(symbol: str):
    """Get current stock price and fundamentals - cached DB data first (fast,
    reliable, same source as /stocks/cached), falling back to a live Yahoo
    Finance call only when this symbol has never been cached (e.g. a
    first-time discovery search). The live call is what previously made
    every click slow and occasionally fail outright (yfinance rate limiting/
    API flakiness), blocking the whole detail panel including its
    already-fast, already-cached history chart."""
    securities = data_manager.get_all_securities_with_data()
    cached = next((s for s in securities if s['symbol'] == symbol), None)
    if cached and cached.get('price') is not None:
        return {
            "symbol": symbol,
            "price": cached['price'],
            "name": cached.get('name'),
            "change": cached.get('change'),
            "changePercent": cached.get('change_percent'),
            "marketCap": cached.get('market_cap'),
            "pe": cached.get('pe_ratio'),
            "pb": None,
            "dividendYield": None,
            "fiftyTwoWeekHigh": None,
            "fiftyTwoWeekLow": None,
            "volume": None,
            "avgVolume": None,
            "sector": cached.get('sector'),
            "industry": None,
            "lastUpdated": cached.get('last_updated'),
        }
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
            "lastUpdated": None,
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

        # Check if data is stale (more than 5 days old for market data),
        # relative to the real current date
        dates = sorted(history_all.keys())
        latest_data_date = datetime.strptime(dates[-1], '%Y-%m-%d')
        days_old = (datetime.now() - latest_data_date).days
        is_stale = days_old > 5  # Data older than 5 days is considered stale

        # Period windows are anchored to the latest date we actually have
        # cached, not to "now" - weekends/holidays (and any refresh lag)
        # mean the newest close is routinely a few days behind today, and
        # anchoring to "now" would make short periods (1mo, 1w) come back
        # empty even right after a successful refresh.
        end_date = latest_data_date

        # Calculate start date based on period - 'all' means from inception,
        # i.e. the earliest date actually cached, no filtering needed. Every
        # other period fetches one extra day beyond what was asked for, so
        # the plot always has one point *before* the requested window as a
        # baseline to compare against - without it, "1 Day" would often
        # render a single dangling point with nothing to show the move
        # against.
        if period == 'all':
            start_str = dates[0]
        else:
            if period == '1d':
                start_date = end_date - timedelta(days=2)
            elif period == '5d' or period == '1w':
                start_date = end_date - timedelta(days=8)
            elif period == '1mo':
                start_date = end_date - timedelta(days=31)
            elif period == '3mo':
                start_date = end_date - timedelta(days=91)
            elif period == '6mo':
                start_date = end_date - timedelta(days=181)
            elif period == '1y':
                start_date = end_date - timedelta(days=366)
            elif period == '2y':
                start_date = end_date - timedelta(days=731)
            elif period == '5y':
                start_date = end_date - timedelta(days=1826)
            else:
                start_date = end_date - timedelta(days=366)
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
                hist = ticker.history(period="max")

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
