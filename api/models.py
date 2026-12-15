"""
Pydantic models for API request/response validation
"""

from pydantic import BaseModel
from typing import Optional, List, Dict
from datetime import date
# Aliased for use in annotations on fields literally named `date` (e.g.
# TransactionUpdate.date) - `field: Optional[date] = None` with a field also
# named `date` makes CPython's class-body evaluation order resolve the
# annotation's `date` reference to the just-assigned default (None) instead
# of this import, silently collapsing the type to NoneType.
from datetime import date as _date
from enum import Enum


class TransactionType(str, Enum):
    income = "Income"
    expense = "Expense"
    contribution = "Contribution"


# =============================================================================
# TRANSACTIONS
# =============================================================================

class TransactionCreate(BaseModel):
    date: date
    amount: float
    description: str
    type: str
    category: str
    subcategory: Optional[str] = None
    import_source_id: Optional[int] = None


class TransactionUpdate(BaseModel):
    date: Optional[_date] = None
    amount: Optional[float] = None
    description: Optional[str] = None
    type: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    import_source_id: Optional[int] = None


class CategoryPrediction(BaseModel):
    description: str
    type: str
    category: str
    subcategory: Optional[str] = None
    # 'exact' (same description seen before) | 'normalized' (same merchant,
    # different store number/POS prefix, or a substring match) | 'fuzzy'
    # (similarity-scored guess, lowest confidence) - see
    # IMPORT_CATEGORIZATION_PLAN.html §9 for how the frontend should render
    # each tier differently.
    confidence: Optional[str] = None


class PredictBatchRequest(BaseModel):
    descriptions: List[str]


class TransactionBulkUpdateRequest(BaseModel):
    """Applies the same type/category/subcategory to many transactions at
    once. Any field left as None is not touched on any of them - matches
    the single-transaction update's "omit to leave unchanged" convention."""
    transaction_ids: List[int]
    type: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None


class ApplyToSimilarRequest(BaseModel):
    """"Apply to All Similar" from the edit-transaction form - every
    transaction with this exact description is set to the same
    type/category/subcategory/source given here (unlike the bulk-update
    request above, there's no "leave unchanged" per-field - this always
    applies all four, since it's copying one row's current values onto
    every sibling with the same description)."""
    description: str
    type: str
    category: str
    subcategory: Optional[str] = None
    import_source_id: Optional[int] = None


class TransactionBulkDeleteRequest(BaseModel):
    transaction_ids: List[int]


class TransactionResponse(BaseModel):
    id: int
    date: str
    amount: float
    description: Optional[str] = None
    type: str
    category: str
    subcategory: Optional[str] = None
    import_source_id: Optional[int] = None
    source: Optional[str] = None
    # amount stays the original/gross charge (credit card points/cash back are
    # earned on this); reimbursed_total/net_amount reflect anything logged
    # against it in reimbursements - see get_transactions_df.
    reimbursed_total: float = 0
    net_amount: float = 0

    class Config:
        from_attributes = True


# =============================================================================
# REIMBURSEMENTS
# =============================================================================

class ReimbursementCreate(BaseModel):
    date: date
    amount: float
    notes: Optional[str] = None


class ReimbursementResponse(BaseModel):
    id: int
    transaction_id: int
    date: str
    amount: float
    notes: Optional[str] = None

    class Config:
        from_attributes = True


# =============================================================================
# SAVINGS ACCOUNTS
# =============================================================================

class SavingsAccountCreate(BaseModel):
    name: str
    bank: Optional[str] = None
    balance: float = 0
    interest_rate: float = 0
    account_type: Optional[str] = None
    opened_date: Optional[date] = None
    notes: Optional[str] = None
    show_on_home: bool = False
    goal_amount: Optional[float] = None


class SavingsAccountUpdate(BaseModel):
    name: Optional[str] = None
    bank: Optional[str] = None
    balance: Optional[float] = None
    interest_rate: Optional[float] = None
    account_type: Optional[str] = None
    opened_date: Optional[date] = None
    notes: Optional[str] = None
    show_on_home: Optional[bool] = None
    goal_amount: Optional[float] = None


class SavingsAccountResponse(BaseModel):
    id: int
    name: str
    bank: Optional[str] = None
    balance: float
    interest_rate: Optional[float] = None
    account_type: Optional[str] = None
    opened_date: Optional[str] = None
    notes: Optional[str] = None
    show_on_home: Optional[int] = 0
    goal_amount: Optional[float] = None

    class Config:
        from_attributes = True


class SavingsRatePoint(BaseModel):
    month: str  # 'YYYY-MM'
    income: float
    contributions: float
    savings_rate: float  # contributions / income * 100


# =============================================================================
# LOANS
# =============================================================================

class LoanCreate(BaseModel):
    name: str
    type: str
    original_amount: float
    remaining_balance: float
    interest_rate: float = 0
    monthly_payment: float = 0
    origination_date: Optional[date] = None
    notes: Optional[str] = None
    # Mortgage-only cost-of-ownership fields, left at 0 for every other loan
    # type - home_value is the current value, grown/shrunk forward for the
    # equity chart by home_appreciation_rate (percent per year, can be
    # negative for depreciation; 0 means flat); property_tax_rate/
    # home_insurance_rate/upkeep_rate are each a percent of home_value per
    # year (the annual dollar figure is computed on the fly, not stored).
    # home_insurance_annual/upkeep_monthly are the flat-dollar alternative
    # for insurance/upkeep - whichever one the form's mode toggle was set
    # to; the other is sent as 0, so "rate > 0 takes precedence over the
    # dollar figure" is how the active mode is determined on read, with no
    # separate mode column needed. HOA is dollar-only (fees aren't tied to
    # home value).
    home_value: float = 0
    home_appreciation_rate: float = 0
    property_tax_rate: float = 0
    home_insurance_annual: float = 0
    home_insurance_rate: float = 0
    hoa_monthly: float = 0
    upkeep_monthly: float = 0
    upkeep_rate: float = 0


class LoanUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    original_amount: Optional[float] = None
    remaining_balance: Optional[float] = None
    interest_rate: Optional[float] = None
    monthly_payment: Optional[float] = None
    origination_date: Optional[date] = None
    notes: Optional[str] = None
    home_value: Optional[float] = None
    home_appreciation_rate: Optional[float] = None
    property_tax_rate: Optional[float] = None
    home_insurance_annual: Optional[float] = None
    home_insurance_rate: Optional[float] = None
    hoa_monthly: Optional[float] = None
    upkeep_monthly: Optional[float] = None
    upkeep_rate: Optional[float] = None


class LoanResponse(BaseModel):
    id: int
    name: str
    type: str
    original_amount: float
    remaining_balance: float
    interest_rate: Optional[float] = None
    monthly_payment: Optional[float] = None
    origination_date: Optional[str] = None
    notes: Optional[str] = None
    archived: Optional[int] = 0
    home_value: Optional[float] = 0
    home_appreciation_rate: Optional[float] = 0
    property_tax_rate: Optional[float] = 0
    home_insurance_annual: Optional[float] = 0
    home_insurance_rate: Optional[float] = 0
    hoa_monthly: Optional[float] = 0
    upkeep_monthly: Optional[float] = 0
    upkeep_rate: Optional[float] = 0

    class Config:
        from_attributes = True


# =============================================================================
# NET WORTH HISTORY (account activity ledger, asset value events, investment
# buy/sell, combined net-worth-over-time)
# =============================================================================

class AccountTransactionCreate(BaseModel):
    account_type: str  # 'savings' | 'loan'
    account_id: int
    date: date
    event_type: str  # 'contribution' | 'withdrawal' | 'interest' | 'payment' | 'adjustment'
    amount: float
    notes: Optional[str] = None


class AccountTransactionResponse(BaseModel):
    id: int
    account_type: str
    account_id: int
    date: str
    event_type: str
    amount: float
    notes: Optional[str] = None
    created_at: Optional[str] = None


class AccountTransactionUpdate(BaseModel):
    date: Optional[date] = None
    event_type: Optional[str] = None
    amount: Optional[float] = None
    notes: Optional[str] = None


class AssetValueEventCreate(BaseModel):
    date: date
    value: float
    notes: Optional[str] = None


class AssetValueEventUpdate(BaseModel):
    date: Optional[date] = None
    value: Optional[float] = None
    notes: Optional[str] = None


class AssetValueEventResponse(BaseModel):
    id: int
    possession_id: int
    date: str
    value: float
    notes: Optional[str] = None
    created_at: Optional[str] = None


class AssetExpenseCreate(BaseModel):
    date: date
    category: str  # Maintenance | Repair | Insurance | Other
    amount: float
    notes: Optional[str] = None


class AssetExpenseResponse(BaseModel):
    id: int
    possession_id: int
    date: str
    category: str
    amount: float
    notes: Optional[str] = None
    created_at: Optional[str] = None


class StockTransactionCreate(BaseModel):
    shares: float
    price_per_share: float
    date: date
    notes: Optional[str] = None


class CryptoTransactionCreate(BaseModel):
    amount: float
    price_per_unit: float
    date: date
    notes: Optional[str] = None


class HistoryPoint(BaseModel):
    date: str
    value: float


class NetWorthHistoryPoint(BaseModel):
    date: str
    value: float
    savings: float
    assets: float
    investments: float
    debt: float


class RealizedGain(BaseModel):
    id: int
    asset_type: str  # 'stock' | 'crypto'
    symbol: str
    quantity: float
    price: float
    date: str
    realized_gain: float


class RealizedGainsResponse(BaseModel):
    total: float
    gains: List[RealizedGain]


class TaxLossCandidate(BaseModel):
    id: int
    asset_type: str  # 'stock' | 'crypto'
    symbol: str
    quantity: float
    cost_basis: float  # per-share/unit average cost
    current_price: float
    unrealized_loss: float  # negative
    unrealized_loss_pct: float  # negative


class TaxLossHarvestingResponse(BaseModel):
    candidates: List[TaxLossCandidate]
    total_unrealized_losses: float  # positive - sum of harvestable losses
    realized_gains_this_year: float
    net_after_harvesting: float  # realized_gains_this_year - total_unrealized_losses


# =============================================================================
# SUBSCRIPTIONS
# =============================================================================

class SubscriptionCreate(BaseModel):
    description: str
    amount: float
    type: str
    category: str
    subcategory: Optional[str] = None
    frequency: str
    start_date: date
    end_date: Optional[date] = None
    is_active: bool = True
    notes: Optional[str] = None


class SubscriptionUpdate(BaseModel):
    description: Optional[str] = None
    amount: Optional[float] = None
    type: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    frequency: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class SubscriptionResponse(BaseModel):
    id: int
    description: str
    amount: float
    type: str
    category: str
    subcategory: Optional[str] = None
    frequency: str
    start_date: str
    end_date: Optional[str] = None
    is_active: int
    notes: Optional[str] = None
    last_generated_date: Optional[str] = None

    class Config:
        from_attributes = True


class SubscriptionSpendingPoint(BaseModel):
    month: str
    total: float


class SubscriptionPriceChange(BaseModel):
    subscription_id: int
    description: str
    date: str
    old_amount: float
    new_amount: float


class RecurringChargeSuggestion(BaseModel):
    description: str
    category: str
    subcategory: Optional[str] = None
    avg_amount: float
    occurrences: int
    last_date: str


class DismissSuggestionRequest(BaseModel):
    description: str


# =============================================================================
# PORTFOLIOS & HOLDINGS
# =============================================================================

class PortfolioCreate(BaseModel):
    name: str
    description: Optional[str] = None
    count_in_networth: bool = True
    cash_balance: float = 0


class PortfolioUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    count_in_networth: Optional[bool] = None
    cash_balance: Optional[float] = None


class PortfolioResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    count_in_networth: Optional[int] = 1
    cash_balance: Optional[float] = 0

    class Config:
        from_attributes = True


class PortfolioValue(BaseModel):
    """Per-portfolio market value (stock + crypto holdings at current cached
    price, plus cash_balance) - portfolio_id is None for the 'Unassigned'
    bucket (holdings with no portfolio assigned)."""
    portfolio_id: Optional[int]
    name: str
    stock_value: float
    crypto_value: float
    cash_balance: float
    total_value: float


class ForecastOverrideUpdate(BaseModel):
    rate: Optional[float] = None
    contribution: Optional[float] = None


class StockHoldingCreate(BaseModel):
    symbol: str
    shares: float
    purchase_price: float
    purchase_date: Optional[date] = None
    portfolio_id: Optional[int] = None
    notes: Optional[str] = None


class StockHoldingResponse(BaseModel):
    id: int
    symbol: str
    shares: float
    purchase_price: float
    purchase_date: Optional[str] = None
    portfolio_id: Optional[int] = None
    notes: Optional[str] = None
    archived: Optional[int] = 0

    class Config:
        from_attributes = True


# =============================================================================
# CRYPTO HOLDINGS
# =============================================================================

class CryptoHoldingCreate(BaseModel):
    coin_id: str
    symbol: str
    amount: float
    purchase_price: float
    purchase_date: Optional[date] = None
    portfolio_id: Optional[int] = None
    notes: Optional[str] = None


class CryptoHoldingResponse(BaseModel):
    id: int
    coin_id: str
    symbol: str
    amount: float
    purchase_price: float
    purchase_date: Optional[str] = None
    portfolio_id: Optional[int] = None
    notes: Optional[str] = None
    archived: Optional[int] = 0

    class Config:
        from_attributes = True


# =============================================================================
# ASSETS (POSSESSIONS)
# =============================================================================

class AssetCreate(BaseModel):
    name: str
    category: str
    purchase_date: Optional[date] = None
    purchase_price: float = 0
    current_value: float = 0
    notes: Optional[str] = None


class AssetUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    purchase_date: Optional[date] = None
    purchase_price: Optional[float] = None
    current_value: Optional[float] = None
    notes: Optional[str] = None


class AssetResponse(BaseModel):
    id: int
    name: str
    category: str
    purchase_date: Optional[str] = None
    purchase_price: float
    current_value: float
    notes: Optional[str] = None

    class Config:
        from_attributes = True


# =============================================================================
# BUDGETS
# =============================================================================

class BudgetCreate(BaseModel):
    category: str
    amount: float
    period_type: str = 'monthly'  # 'monthly' | 'yearly'


class BudgetResponse(BaseModel):
    category: str
    amount: float
    year: Optional[int] = None
    period_type: str = 'monthly'

    class Config:
        from_attributes = True


# =============================================================================
# DASHBOARD
# =============================================================================

class DashboardSummary(BaseModel):
    total_income: float
    total_expenses: float
    net_savings: float
    net_worth: float
    total_savings: float
    total_assets: float
    total_investments: float
    total_debt: float


class SpendingByCategory(BaseModel):
    category: str
    amount: float


# =============================================================================
# CATEGORIES
# =============================================================================

class CategoryList(BaseModel):
    categories: List[str]


# =============================================================================
# PROFILE
# =============================================================================

class ProfileData(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    birthday: Optional[str] = None
    filing_status: Optional[str] = None
    state: Optional[str] = None
    retirement_age: Optional[int] = None
    current_age: Optional[int] = None
    emergency_fund_months: Optional[str] = None
    emergency_fund_account: Optional[str] = None

    class Config:
        extra = "allow"  # Allow extra fields


# =============================================================================
# TAXES
# =============================================================================

class TaxYearSettings(BaseModel):
    filing_status: str = "Single"
    dependents: int = 0
    deduction_type: str = "standard"
    other_credits: float = 0


class TaxJobCreate(BaseModel):
    label: str = ""
    state: str = ""
    city: str = ""
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    salary: float = 0
    bonus: float = 0
    other_income: float = 0
    # Percent of this job's salary - traditional and roth can both be nonzero
    # at once (split contribution between pretax and post-tax).
    retirement_pct_traditional: float = 0
    retirement_pct_roth: float = 0
    employer_match_pct: float = 0
    hsa_contrib: float = 0
    ira_contrib: float = 0
    other_pretax: float = 0
    mortgage_interest: float = 0
    salt: float = 0
    charitable: float = 0
    medical: float = 0
    other_itemized: float = 0
    federal_withholding: float = 0
    state_withholding: float = 0
    hsa_employer_contrib: float = 0


class TaxJobResponse(TaxJobCreate):
    id: int


class TaxScenarioRequest(BaseModel):
    """One or more hypothetical jobs, evaluated statelessly - never persisted
    to tax_jobs. Powers the Taxes tab's "Compare Jobs" and "Roth vs
    Traditional" tools (e.g. comparing two job offers, or a different
    contribution split on the real jobs) without polluting real tax history
    with scratch entries."""
    year: int
    settings: TaxYearSettings
    jobs: List[TaxJobCreate]


class RetirementWithdrawalRequest(BaseModel):
    """Projects the tax on a hypothetical retirement withdrawal, inflating
    both the withdrawal and the federal/state brackets forward by
    years_until_retirement at inflation_rate (e.g. 0.025 for 2.5%/year)."""
    annual_withdrawal: float
    years_until_retirement: int
    inflation_rate: float = 0.025
    filing_status: str = "Single"
    state: str = ""


# =============================================================================
# IMPORT SOURCE TRACKING
# =============================================================================

class ImportSourceCreate(BaseModel):
    name: str
    source_type: str = "other"


class ImportSourceResponse(BaseModel):
    id: int
    name: str
    source_type: str
    created_at: Optional[str] = None


class ImportHistoryResponse(BaseModel):
    id: int
    import_source_id: int
    filename: str
    file_hash: str
    row_count: int
    date_range_start: Optional[str] = None
    date_range_end: Optional[str] = None
    created_at: Optional[str] = None


class ImportSourceStats(BaseModel):
    count: int
    min_date: Optional[str] = None
    max_date: Optional[str] = None


class ColumnMappingRequest(BaseModel):
    mapping: Dict[str, Optional[str]]  # role -> CSV header (or null to clear)


class CashbackRuleCreate(BaseModel):
    category: Optional[str] = None  # None = catch-all "everything else" rate
    rate: float  # percent, e.g. 2.0 for 2%


class CashbackRuleResponse(BaseModel):
    id: int
    import_source_id: int
    category: Optional[str] = None
    rate: float
    created_at: Optional[str] = None


class CashbackCategoryEarned(BaseModel):
    category: str
    spent: float
    rate: float
    earned: float


class CashbackEarnedResponse(BaseModel):
    total_earned: float
    by_category: List[CashbackCategoryEarned]
    unmatched_spent: float  # Expense spending with no matching rule (no cash back tracked)


class CashbackMonthEarned(BaseModel):
    """Same shape as CashbackEarnedResponse, for one calendar month instead
    of a lifetime total - see calculate_cashback_earned_by_month."""
    month: str  # 'YYYY-MM'
    total_earned: float
    by_category: List[CashbackCategoryEarned]
    unmatched_spent: float


class ImportConfirmTransaction(TransactionCreate):
    # Full preview row, not just the ones the user left checked - duplicates
    # (selected=False, is_duplicate=True) still need to reach confirm so the
    # already-existing transaction can be associated with the chosen source.
    selected: bool = True
    is_duplicate: bool = False
    # From the row's own "source"/"Source" column, if any - used when the user
    # doesn't pick a source from the dropdown (source_id is None on the request).
    source_name: Optional[str] = None


class ImportConfirmRequest(BaseModel):
    transactions: List[ImportConfirmTransaction]
    source_id: Optional[int] = None
    filename: Optional[str] = None
    file_hash: Optional[str] = None


# =============================================================================
# AUTHENTICATION
# =============================================================================

class UserRegister(BaseModel):
    username: str
    email: str
    password: str
    phone: Optional[str] = None


class UserLogin(BaseModel):
    username_or_email: str
    password: str


class MFAVerify(BaseModel):
    mfa_token: str
    otp_code: str


class MFASetupConfirm(BaseModel):
    otp_code: str


class MFADisable(BaseModel):
    password: str


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class PhoneUpdate(BaseModel):
    phone: str
