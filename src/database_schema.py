"""
Database Schema Definitions
Centralized schema constants for all database tables, columns, types, and constraints.
This file is used by DataManager to create and manage database tables.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum


class ColumnType(Enum):
    """SQLite column types"""
    INTEGER = "INTEGER"
    REAL = "REAL"
    TEXT = "TEXT"
    DATE = "DATE"
    TIMESTAMP = "TIMESTAMP"


@dataclass
class Column:
    """Defines a database column"""
    name: str
    type: ColumnType
    nullable: bool = True
    default: Any = None
    primary_key: bool = False
    autoincrement: bool = False
    unique: bool = False
    check: Optional[str] = None  # CHECK constraint expression

    def to_sql(self) -> str:
        """Generate SQL column definition"""
        parts = [self.name, self.type.value]

        if self.primary_key:
            parts.append("PRIMARY KEY")
            if self.autoincrement:
                parts.append("AUTOINCREMENT")
        else:
            if not self.nullable:
                parts.append("NOT NULL")
            if self.unique:
                parts.append("UNIQUE")

        if self.default is not None:
            if isinstance(self.default, str):
                if self.default.upper() in ('CURRENT_TIMESTAMP',):
                    parts.append(f"DEFAULT {self.default}")
                else:
                    parts.append(f"DEFAULT '{self.default}'")
            else:
                parts.append(f"DEFAULT {self.default}")

        if self.check:
            parts.append(f"CHECK({self.check})")

        return " ".join(parts)


@dataclass
class ForeignKey:
    """Defines a foreign key constraint"""
    column: str
    references_table: str
    references_column: str = "id"
    on_delete: Optional[str] = None  # CASCADE, RESTRICT, SET NULL, etc.

    def to_sql(self) -> str:
        sql = f"FOREIGN KEY ({self.column}) REFERENCES {self.references_table}({self.references_column})"
        if self.on_delete:
            sql += f" ON DELETE {self.on_delete}"
        return sql


@dataclass
class Index:
    """Defines a database index"""
    name: str
    table: str
    columns: List[str]
    unique: bool = False

    def to_sql(self) -> str:
        unique_str = "UNIQUE " if self.unique else ""
        cols = ", ".join(self.columns)
        return f"CREATE {unique_str}INDEX IF NOT EXISTS {self.name} ON {self.table}({cols})"


@dataclass
class UniqueConstraint:
    """Defines a unique constraint on multiple columns"""
    columns: List[str]

    def to_sql(self) -> str:
        return f"UNIQUE({', '.join(self.columns)})"


@dataclass
class Table:
    """Defines a database table"""
    name: str
    columns: List[Column]
    foreign_keys: List[ForeignKey] = field(default_factory=list)
    unique_constraints: List[UniqueConstraint] = field(default_factory=list)

    def to_sql(self) -> str:
        """Generate CREATE TABLE SQL statement"""
        parts = [f"CREATE TABLE IF NOT EXISTS {self.name} ("]

        # Column definitions
        col_defs = [col.to_sql() for col in self.columns]

        # Foreign key constraints
        fk_defs = [fk.to_sql() for fk in self.foreign_keys]

        # Unique constraints
        unique_defs = [uc.to_sql() for uc in self.unique_constraints]

        all_defs = col_defs + fk_defs + unique_defs
        parts.append(",\n    ".join(all_defs))
        parts.append(")")

        return "\n    ".join(parts)


# =============================================================================
# COMMON COLUMN DEFINITIONS (reusable)
# =============================================================================

def id_column() -> Column:
    """Standard auto-increment primary key"""
    return Column("id", ColumnType.INTEGER, primary_key=True, autoincrement=True)


def created_at_column() -> Column:
    """Standard created_at timestamp"""
    return Column("created_at", ColumnType.TIMESTAMP, default="CURRENT_TIMESTAMP")


def updated_at_column() -> Column:
    """Standard updated_at timestamp"""
    return Column("updated_at", ColumnType.TIMESTAMP, default="CURRENT_TIMESTAMP")


def notes_column() -> Column:
    """Standard notes text field"""
    return Column("notes", ColumnType.TEXT)


# =============================================================================
# TABLE DEFINITIONS
# =============================================================================

# Transaction type check constraint
TRANSACTION_TYPE_CHECK = "type IN ('Income', 'Expense', 'Contribution')"
FREQUENCY_CHECK = "frequency IN ('weekly', 'biweekly', 'monthly', 'bimonthly', 'quarterly', 'semiannual', 'annual')"

TABLES: Dict[str, Table] = {}

# -----------------------------------------------------------------------------
# TRANSACTION MANAGEMENT TABLES
# -----------------------------------------------------------------------------

TABLES["transaction_types"] = Table(
    name="transaction_types",
    columns=[
        id_column(),
        Column("description", ColumnType.TEXT, nullable=False, unique=True),
        Column("type", ColumnType.TEXT, nullable=False, check=TRANSACTION_TYPE_CHECK),
        Column("category", ColumnType.TEXT, nullable=False),
        Column("subcategory", ColumnType.TEXT),
        # Noise-stripped merchant key (POS prefixes/store numbers/punctuation
        # removed - see normalize_merchant() in repositories/transactions.py)
        # so two visits to the same merchant match even when the raw
        # description differs (different store number, POS processor tag).
        Column("normalized_key", ColumnType.TEXT),
        created_at_column(),
        updated_at_column(),
    ]
)

TABLES["transactions"] = Table(
    name="transactions",
    columns=[
        id_column(),
        Column("date", ColumnType.DATE, nullable=False),
        Column("amount", ColumnType.REAL, nullable=False, check="amount >= 0"),
        Column("transaction_type_id", ColumnType.INTEGER, nullable=False),
        notes_column(),
        Column("subscription_id", ColumnType.INTEGER),
        Column("import_source_id", ColumnType.INTEGER),
        created_at_column(),
    ],
    foreign_keys=[
        ForeignKey("transaction_type_id", "transaction_types", on_delete="RESTRICT"),
        ForeignKey("subscription_id", "subscriptions"),
        ForeignKey("import_source_id", "import_sources", on_delete="SET NULL"),
    ]
)

# Money received from someone else against a specific expense (e.g. a friend
# Venmos back their share of a dinner) - linked to the original transaction so
# it stays intact (unchanged amount, still counted for credit card points/
# cash back) while the reimbursed amount offsets what actually counts as
# "spent" elsewhere (dashboard/budgets/spending). One transaction can have
# multiple reimbursements (partial paybacks over time).
TABLES["reimbursements"] = Table(
    name="reimbursements",
    columns=[
        id_column(),
        Column("transaction_id", ColumnType.INTEGER, nullable=False),
        Column("date", ColumnType.DATE, nullable=False),
        Column("amount", ColumnType.REAL, nullable=False, check="amount > 0"),
        notes_column(),
        created_at_column(),
    ],
    foreign_keys=[
        ForeignKey("transaction_id", "transactions", on_delete="CASCADE"),
    ]
)

# -----------------------------------------------------------------------------
# ASSET MANAGEMENT TABLES
# -----------------------------------------------------------------------------

TABLES["possessions"] = Table(
    name="possessions",
    columns=[
        id_column(),
        Column("name", ColumnType.TEXT, nullable=False),
        Column("category", ColumnType.TEXT, nullable=False),
        Column("purchase_date", ColumnType.DATE),
        Column("purchase_price", ColumnType.REAL, default=0),
        Column("current_value", ColumnType.REAL, default=0),
        notes_column(),
        created_at_column(),
        updated_at_column(),
    ]
)

TABLES["investments"] = Table(
    name="investments",
    columns=[
        id_column(),
        Column("name", ColumnType.TEXT, nullable=False),
        Column("type", ColumnType.TEXT, nullable=False),
        Column("initial_investment", ColumnType.REAL, default=0),
        Column("current_value", ColumnType.REAL, default=0),
        Column("return_rate", ColumnType.REAL, default=0),
        notes_column(),
        created_at_column(),
        updated_at_column(),
    ]
)

TABLES["savings_accounts"] = Table(
    name="savings_accounts",
    columns=[
        id_column(),
        Column("name", ColumnType.TEXT, nullable=False),
        Column("bank", ColumnType.TEXT),
        Column("balance", ColumnType.REAL, default=0),
        Column("interest_rate", ColumnType.REAL, default=0),
        Column("account_type", ColumnType.TEXT),
        Column("show_on_home", ColumnType.INTEGER, default=0),
        Column("goal_amount", ColumnType.REAL),
        notes_column(),
        created_at_column(),
        updated_at_column(),
    ]
)

TABLES["loans"] = Table(
    name="loans",
    columns=[
        id_column(),
        Column("name", ColumnType.TEXT, nullable=False),
        Column("type", ColumnType.TEXT, nullable=False),
        Column("original_amount", ColumnType.REAL, default=0),
        Column("remaining_balance", ColumnType.REAL, default=0),
        Column("interest_rate", ColumnType.REAL, default=0),
        Column("monthly_payment", ColumnType.REAL, default=0),
        # Mortgage-only cost-of-ownership fields (left at 0/unused for every
        # other loan type) - home_value is the current value, grown/shrunk
        # forward for the equity chart by home_appreciation_rate (percent per
        # year, can be negative for depreciation - 0 means flat); property
        # tax/insurance are annual (how the bills actually arrive), HOA/upkeep
        # are monthly (already naturally recurring).
        Column("home_value", ColumnType.REAL, default=0),
        Column("home_appreciation_rate", ColumnType.REAL, default=0),
        # Percent of home_value per year (e.g. 1.25), not a dollar amount -
        # the annual dollar figure is computed on the fly from this rate so
        # it stays correct whenever home_value is updated.
        Column("property_tax_rate", ColumnType.REAL, default=0),
        # Insurance/upkeep can each be entered as a flat dollar figure OR as
        # a percent of home_value per year (same idea as property_tax_rate) -
        # whichever one the form's mode toggle was set to; the other is sent
        # as 0, and 0 or the rate taking precedence over the dollar figure is
        # how "which mode is active" is determined on read, with no separate
        # mode column needed.
        Column("home_insurance_annual", ColumnType.REAL, default=0),
        Column("home_insurance_rate", ColumnType.REAL, default=0),
        Column("hoa_monthly", ColumnType.REAL, default=0),
        Column("upkeep_monthly", ColumnType.REAL, default=0),
        Column("upkeep_rate", ColumnType.REAL, default=0),
        notes_column(),
        created_at_column(),
        updated_at_column(),
        # Auto-set whenever remaining_balance reaches 0 via a logged payment
        # (and cleared if it moves back above 0) - paid-off loans drop out of
        # the active list but keep their full history, rather than being
        # deleted (which would erase their contribution to net worth history).
        Column("archived", ColumnType.INTEGER, default=0),
    ]
)

# -----------------------------------------------------------------------------
# PORTFOLIO / STOCK HOLDINGS TABLES
# -----------------------------------------------------------------------------

TABLES["portfolios"] = Table(
    name="portfolios",
    columns=[
        id_column(),
        Column("name", ColumnType.TEXT, nullable=False, unique=True),
        Column("description", ColumnType.TEXT),
        Column("count_in_networth", ColumnType.INTEGER, default=1),
        Column("cash_balance", ColumnType.REAL, default=0),
        created_at_column(),
        updated_at_column(),
    ]
)

TABLES["forecast_overrides"] = Table(
    name="forecast_overrides",
    columns=[
        id_column(),
        # e.g. "loan-5", "investment-unassigned" - matches the Forecast
        # page's own `${type}-${id}` item key, not a FK to any one table
        # since a single override row can point at a loan, savings
        # account, portfolio investment, or home-equity item.
        Column("item_key", ColumnType.TEXT, nullable=False, unique=True),
        Column("rate", ColumnType.REAL),
        Column("contribution", ColumnType.REAL),
        created_at_column(),
        updated_at_column(),
    ]
)

TABLES["stock_holdings"] = Table(
    name="stock_holdings",
    columns=[
        id_column(),
        Column("symbol", ColumnType.TEXT, nullable=False),
        Column("shares", ColumnType.REAL, nullable=False, default=0),
        Column("purchase_price", ColumnType.REAL, default=0),
        Column("purchase_date", ColumnType.DATE),
        notes_column(),
        Column("portfolio_id", ColumnType.INTEGER),
        created_at_column(),
        updated_at_column(),
        # Auto-set when a full sell brings shares to 0 (replacing the old
        # behavior of deleting the row outright, which silently dropped the
        # position's history from net worth too, since the row carried the
        # cost-basis fallback used before cached price history exists).
        Column("archived", ColumnType.INTEGER, default=0),
    ],
    foreign_keys=[
        ForeignKey("portfolio_id", "portfolios"),
    ]
)

TABLES["stock_transactions"] = Table(
    name="stock_transactions",
    columns=[
        id_column(),
        Column("holding_id", ColumnType.INTEGER),
        Column("symbol", ColumnType.TEXT, nullable=False),
        Column("transaction_type", ColumnType.TEXT, nullable=False),
        Column("shares", ColumnType.REAL, nullable=False),
        Column("price_per_share", ColumnType.REAL, default=0),
        Column("transaction_date", ColumnType.DATE),
        Column("portfolio_id", ColumnType.INTEGER),
        # Only set on 'sell' rows: (price_per_share - cost basis at the time
        # of sale) * shares sold. NULL on 'buy' rows.
        Column("realized_gain", ColumnType.REAL),
        notes_column(),
        created_at_column(),
    ],
    foreign_keys=[
        ForeignKey("portfolio_id", "portfolios"),
    ]
)

TABLES["crypto_holdings"] = Table(
    name="crypto_holdings",
    columns=[
        id_column(),
        Column("coin_id", ColumnType.TEXT, nullable=False),
        Column("symbol", ColumnType.TEXT, nullable=False),
        Column("amount", ColumnType.REAL, nullable=False, default=0),
        Column("purchase_price", ColumnType.REAL, default=0),
        Column("purchase_date", ColumnType.DATE),
        notes_column(),
        Column("portfolio_id", ColumnType.INTEGER),
        created_at_column(),
        updated_at_column(),
        # See stock_holdings.archived - same reasoning, mirrored for crypto.
        Column("archived", ColumnType.INTEGER, default=0),
    ],
    foreign_keys=[
        ForeignKey("portfolio_id", "portfolios"),
    ]
)

TABLES["crypto_transactions"] = Table(
    name="crypto_transactions",
    columns=[
        id_column(),
        Column("crypto_holding_id", ColumnType.INTEGER),
        Column("coin_id", ColumnType.TEXT, nullable=False),
        Column("symbol", ColumnType.TEXT, nullable=False),
        Column("transaction_type", ColumnType.TEXT, nullable=False, check="transaction_type IN ('buy', 'sell')"),
        Column("amount", ColumnType.REAL, nullable=False),
        Column("price_per_unit", ColumnType.REAL, default=0),
        Column("transaction_date", ColumnType.DATE),
        Column("portfolio_id", ColumnType.INTEGER),
        # Only set on 'sell' rows: (price_per_unit - cost basis at the time
        # of sale) * amount sold. NULL on 'buy' rows.
        Column("realized_gain", ColumnType.REAL),
        notes_column(),
        created_at_column(),
    ],
    foreign_keys=[
        ForeignKey("crypto_holding_id", "crypto_holdings", on_delete="CASCADE"),
        ForeignKey("portfolio_id", "portfolios"),
    ]
)

# -----------------------------------------------------------------------------
# NET WORTH HISTORY TABLES (per-account/asset event ledgers - savings, loans,
# and possessions have no other transactional record of balance/value changes
# over time, unlike investments which have stock_transactions/crypto_transactions)
# -----------------------------------------------------------------------------

# Unified ledger for the two dollar-denominated "account with a balance"
# domains (savings, loans) - surfaced in its own "Account Activity" tab,
# formatted like the Transactions table (date/account/amount), rather than
# folded into the general income/expense transactions table. account_id is a
# polymorphic reference (resolved against savings_accounts or loans depending
# on account_type) so it intentionally has no DB-level foreign key - same
# pattern already used by the legacy NetWorthMixin's asset_type/asset_id.
TABLES["account_transactions"] = Table(
    name="account_transactions",
    columns=[
        id_column(),
        Column("account_type", ColumnType.TEXT, nullable=False,
               check="account_type IN ('savings', 'loan')"),
        Column("account_id", ColumnType.INTEGER, nullable=False),
        Column("date", ColumnType.DATE, nullable=False),
        Column("event_type", ColumnType.TEXT, nullable=False,
               check="event_type IN ('contribution', 'withdrawal', 'interest', 'payment', 'adjustment')"),
        # Positive magnitude for every event_type except 'adjustment' (a signed
        # correction) - which direction it moves the account's tracked balance
        # is derived from (account_type, event_type), not stored redundantly.
        Column("amount", ColumnType.REAL, nullable=False),
        notes_column(),
        created_at_column(),
    ]
)

TABLES["asset_value_events"] = Table(
    name="asset_value_events",
    columns=[
        id_column(),
        Column("possession_id", ColumnType.INTEGER, nullable=False),
        Column("date", ColumnType.DATE, nullable=False),
        Column("value", ColumnType.REAL, nullable=False),  # absolute snapshot, not a delta
        notes_column(),
        created_at_column(),
    ],
    foreign_keys=[
        ForeignKey("possession_id", "possessions", on_delete="CASCADE"),
    ]
)

TABLES["asset_expenses"] = Table(
    name="asset_expenses",
    columns=[
        id_column(),
        Column("possession_id", ColumnType.INTEGER, nullable=False),
        Column("date", ColumnType.DATE, nullable=False),
        Column("category", ColumnType.TEXT, nullable=False),  # Maintenance/Repair/Insurance/Other
        Column("amount", ColumnType.REAL, nullable=False),
        notes_column(),
        created_at_column(),
    ],
    foreign_keys=[
        ForeignKey("possession_id", "possessions", on_delete="CASCADE"),
    ]
)

# -----------------------------------------------------------------------------
# USER PROFILE AND SETTINGS TABLES
# -----------------------------------------------------------------------------

TABLES["user_profile"] = Table(
    name="user_profile",
    columns=[
        id_column(),
        Column("key", ColumnType.TEXT, nullable=False, unique=True),
        Column("value", ColumnType.TEXT),
        created_at_column(),
        updated_at_column(),
    ]
)

TABLES["custom_categories"] = Table(
    name="custom_categories",
    columns=[
        id_column(),
        Column("transaction_type", ColumnType.TEXT, nullable=False, check=TRANSACTION_TYPE_CHECK),
        Column("category", ColumnType.TEXT, nullable=False),
        Column("subcategory", ColumnType.TEXT),
        Column("budget_period", ColumnType.TEXT, default="monthly", check="budget_period IN ('monthly', 'annual')"),
        created_at_column(),
    ],
    unique_constraints=[
        UniqueConstraint(["transaction_type", "category", "subcategory"]),
    ]
)

TABLES["hidden_categories"] = Table(
    name="hidden_categories",
    columns=[
        id_column(),
        Column("transaction_type", ColumnType.TEXT, nullable=False, check=TRANSACTION_TYPE_CHECK),
        Column("category", ColumnType.TEXT, nullable=False),
        Column("subcategory", ColumnType.TEXT),
        created_at_column(),
    ],
    unique_constraints=[
        UniqueConstraint(["transaction_type", "category", "subcategory"]),
    ]
)

# Deprecated: superseded by tax_years/tax_jobs below (which support more than one
# job per year). Left in place, unused, as the source for a one-time migration of
# any previously-entered data - see TaxMixin._migrate_legacy_tax_data.
TABLES["tax_data"] = Table(
    name="tax_data",
    columns=[
        id_column(),
        Column("year", ColumnType.INTEGER, nullable=False, unique=True),
        Column("salary", ColumnType.REAL, default=0),
        Column("bonus", ColumnType.REAL, default=0),
        Column("other_income", ColumnType.REAL, default=0),
        Column("filing_status", ColumnType.TEXT, default="Single"),
        Column("state", ColumnType.TEXT, default=""),
        Column("city", ColumnType.TEXT, default=""),
        Column("dependents", ColumnType.INTEGER, default=0),
        Column("retirement_contrib", ColumnType.REAL, default=0),
        Column("hsa_contrib", ColumnType.REAL, default=0),
        Column("ira_contrib", ColumnType.REAL, default=0),
        Column("other_pretax", ColumnType.REAL, default=0),
        Column("deduction_type", ColumnType.TEXT, default="standard"),
        Column("mortgage_interest", ColumnType.REAL, default=0),
        Column("salt", ColumnType.REAL, default=0),
        Column("charitable", ColumnType.REAL, default=0),
        Column("medical", ColumnType.REAL, default=0),
        Column("other_itemized", ColumnType.REAL, default=0),
        Column("other_credits", ColumnType.REAL, default=0),
        created_at_column(),
        updated_at_column(),
    ]
)

# Year-level tax settings: filing status, dependents, and the standard/itemized
# choice apply once per return, not per job. The itemized dollar amounts and IRA
# contribution used to live here too but moved to tax_jobs (see below) so they can
# be entered per job and summed - mortgage_interest/salt/charitable/medical/
# other_itemized/ira_contrib/other_pretax below are kept only so a fresh install's
# CREATE TABLE matches the existing DB's columns; nothing reads/writes them anymore.
TABLES["tax_years"] = Table(
    name="tax_years",
    columns=[
        id_column(),
        Column("year", ColumnType.INTEGER, nullable=False, unique=True),
        Column("filing_status", ColumnType.TEXT, default="Single"),
        Column("dependents", ColumnType.INTEGER, default=0),
        Column("deduction_type", ColumnType.TEXT, default="standard"),
        Column("mortgage_interest", ColumnType.REAL, default=0),
        Column("salt", ColumnType.REAL, default=0),
        Column("charitable", ColumnType.REAL, default=0),
        Column("medical", ColumnType.REAL, default=0),
        Column("other_itemized", ColumnType.REAL, default=0),
        Column("ira_contrib", ColumnType.REAL, default=0),
        Column("other_pretax", ColumnType.REAL, default=0),
        Column("other_credits", ColumnType.REAL, default=0),
        created_at_column(),
        updated_at_column(),
    ]
)

# One row per job held during a tax year (e.g. a mid-year move to a new state).
# No unique constraint on year_id - that's what allows more than one per year.
# IRA contribution and itemized-deduction amounts are entered here, per job, and
# summed across all of a year's jobs in tax_calculator.calculate_combined_year_taxes
# - the $10k SALT cap and 7.5%-of-AGI medical threshold apply to that combined sum,
# not per job, matching how they actually work on a real return.
TABLES["tax_jobs"] = Table(
    name="tax_jobs",
    columns=[
        id_column(),
        Column("year_id", ColumnType.INTEGER, nullable=False),
        Column("label", ColumnType.TEXT, default=""),
        Column("state", ColumnType.TEXT, default=""),
        Column("city", ColumnType.TEXT, default=""),
        Column("start_date", ColumnType.DATE),
        Column("end_date", ColumnType.DATE),
        Column("salary", ColumnType.REAL, default=0),
        Column("bonus", ColumnType.REAL, default=0),
        Column("other_income", ColumnType.REAL, default=0),
        # Deprecated dollar-amount fields, superseded by the percent-of-salary
        # columns below (retirement_pct_traditional/roth, employer_match_pct) -
        # left in place, unused, purely as the source for a one-time migration
        # (TaxMixin.migrate_job_contributions_to_percent) of whatever was
        # previously entered. Same pattern as the deprecated tax_data table.
        Column("retirement_contrib", ColumnType.REAL, default=0),
        Column("retirement_type", ColumnType.TEXT, default="traditional"),
        Column("employer_match", ColumnType.REAL, default=0),
        # My 401(k)/403(b) contribution, as a percent of this job's salary -
        # traditional (pretax, reduces AGI) and roth (taxed as ordinary income
        # now, no AGI reduction) can both be nonzero at once (split contribution).
        # Dollar amounts are computed in tax_calculator.py as salary * pct/100.
        Column("retirement_pct_traditional", ColumnType.REAL, default=0),
        Column("retirement_pct_roth", ColumnType.REAL, default=0),
        Column("hsa_contrib", ColumnType.REAL, default=0),
        Column("ira_contrib", ColumnType.REAL, default=0),
        Column("other_pretax", ColumnType.REAL, default=0),
        Column("mortgage_interest", ColumnType.REAL, default=0),
        Column("salt", ColumnType.REAL, default=0),
        Column("charitable", ColumnType.REAL, default=0),
        Column("medical", ColumnType.REAL, default=0),
        Column("other_itemized", ColumnType.REAL, default=0),
        # Actual tax withheld per this job's paystubs/W2 - optional, entered
        # by the user, compared against the app's own federal/state estimate
        # rather than derived from it.
        Column("federal_withholding", ColumnType.REAL, default=0),
        Column("state_withholding", ColumnType.REAL, default=0),
        # Employer 401(k)/403(b) match, as a percent of this job's salary -
        # never part of the employee's gross pay, so tax_calculator.py must
        # never fold this into pretax_deductions/AGI. Tracked only to show a
        # combined "money added to retirement" stat.
        Column("employer_match_pct", ColumnType.REAL, default=0),
        # Employer HSA contribution - same reasoning as employer_match: never
        # part of gross pay, tracked only for the combined HSA stat.
        Column("hsa_employer_contrib", ColumnType.REAL, default=0),
        created_at_column(),
        updated_at_column(),
    ],
    foreign_keys=[
        ForeignKey("year_id", "tax_years", on_delete="CASCADE"),
    ]
)

# -----------------------------------------------------------------------------
# IMPORT SOURCE TRACKING TABLES
# -----------------------------------------------------------------------------

TABLES["import_sources"] = Table(
    name="import_sources",
    columns=[
        id_column(),
        Column("name", ColumnType.TEXT, nullable=False, unique=True),
        Column("source_type", ColumnType.TEXT, default="other"),  # 'credit_card' | 'income_statement' | 'other'
        # JSON object: role -> actual CSV header name (e.g. {"transaction_date":
        # "Transaction Date", "amount": "Amount", ...}) - a user correction to
        # auto-detection, saved once and auto-applied on every later import
        # from this same source. NULL until the user corrects a mapping.
        Column("column_mapping", ColumnType.TEXT),
        created_at_column(),
    ]
)

TABLES["import_history"] = Table(
    name="import_history",
    columns=[
        id_column(),
        Column("import_source_id", ColumnType.INTEGER, nullable=False),
        Column("filename", ColumnType.TEXT, nullable=False),
        Column("file_hash", ColumnType.TEXT, nullable=False),
        Column("row_count", ColumnType.INTEGER, default=0),
        Column("date_range_start", ColumnType.DATE),
        Column("date_range_end", ColumnType.DATE),
        created_at_column(),
    ],
    foreign_keys=[
        ForeignKey("import_source_id", "import_sources", on_delete="CASCADE"),
    ]
)

TABLES["cashback_rules"] = Table(
    name="cashback_rules",
    columns=[
        id_column(),
        Column("import_source_id", ColumnType.INTEGER, nullable=False),
        Column("category", ColumnType.TEXT),  # NULL = catch-all "everything else" rate
        Column("rate", ColumnType.REAL, nullable=False),  # percent, e.g. 2.0 for 2%
        created_at_column(),
    ],
    foreign_keys=[
        ForeignKey("import_source_id", "import_sources", on_delete="CASCADE"),
    ]
)

# -----------------------------------------------------------------------------
# SUBSCRIPTIONS / RECURRING BILLS TABLE
# -----------------------------------------------------------------------------

TABLES["subscriptions"] = Table(
    name="subscriptions",
    columns=[
        id_column(),
        Column("description", ColumnType.TEXT, nullable=False),
        Column("amount", ColumnType.REAL, nullable=False, check="amount >= 0"),
        Column("type", ColumnType.TEXT, nullable=False, check=TRANSACTION_TYPE_CHECK),
        Column("category", ColumnType.TEXT, nullable=False),
        Column("subcategory", ColumnType.TEXT),
        Column("frequency", ColumnType.TEXT, nullable=False, check=FREQUENCY_CHECK),
        Column("start_date", ColumnType.DATE, nullable=False),
        Column("end_date", ColumnType.DATE),
        Column("is_active", ColumnType.INTEGER, default=1),
        Column("last_generated_date", ColumnType.DATE),
        notes_column(),
        created_at_column(),
        updated_at_column(),
    ]
)

# Descriptions the user has dismissed from the "Recurring Charges Found"
# suggestion list (src/repositories/subscriptions.py:detect_recurring_untracked_charges)
# so they stop reappearing on every visit once rejected (e.g. a coincidental
# monthly-ish pattern that isn't actually a subscription).
TABLES["dismissed_subscription_suggestions"] = Table(
    name="dismissed_subscription_suggestions",
    columns=[
        id_column(),
        Column("description", ColumnType.TEXT, nullable=False, unique=True),
        created_at_column(),
    ]
)

# -----------------------------------------------------------------------------
# STOCK CACHE TABLES
# -----------------------------------------------------------------------------

TABLES["stock_cache"] = Table(
    name="stock_cache",
    columns=[
        id_column(),
        Column("symbol", ColumnType.TEXT, nullable=False, unique=True),
        Column("name", ColumnType.TEXT),
        Column("sector", ColumnType.TEXT),
        Column("industry", ColumnType.TEXT),
        created_at_column(),
        Column("closed_at", ColumnType.TIMESTAMP),
    ]
)

TABLES["stock_price_history"] = Table(
    name="stock_price_history",
    columns=[
        id_column(),
        Column("stock_id", ColumnType.INTEGER, nullable=False),
        Column("date", ColumnType.DATE, nullable=False),
        Column("close_price", ColumnType.REAL, nullable=False),
        Column("open_price", ColumnType.REAL),
        Column("high_price", ColumnType.REAL),
        Column("low_price", ColumnType.REAL),
        Column("volume", ColumnType.INTEGER),
    ],
    foreign_keys=[
        ForeignKey("stock_id", "stock_cache"),
    ],
    unique_constraints=[
        UniqueConstraint(["stock_id", "date"]),
    ]
)

TABLES["stock_market_cap_history"] = Table(
    name="stock_market_cap_history",
    columns=[
        id_column(),
        Column("stock_id", ColumnType.INTEGER, nullable=False),
        Column("date", ColumnType.DATE, nullable=False),
        Column("market_cap", ColumnType.REAL, nullable=False),
    ],
    foreign_keys=[
        ForeignKey("stock_id", "stock_cache"),
    ],
    unique_constraints=[
        UniqueConstraint(["stock_id", "date"]),
    ]
)

TABLES["stock_daily_metrics"] = Table(
    name="stock_daily_metrics",
    columns=[
        id_column(),
        Column("stock_id", ColumnType.INTEGER, nullable=False),
        Column("date", ColumnType.DATE, nullable=False),
        Column("pe_ratio", ColumnType.REAL),
        Column("pb_ratio", ColumnType.REAL),
        Column("peg_ratio", ColumnType.REAL),
        Column("forward_pe", ColumnType.REAL),
        Column("dividend_yield", ColumnType.REAL),
        Column("profit_margin", ColumnType.REAL),
        Column("fifty_two_week_high", ColumnType.REAL),
        Column("fifty_two_week_low", ColumnType.REAL),
        Column("current_price", ColumnType.REAL),
        Column("sma_50", ColumnType.REAL),
        Column("sma_200", ColumnType.REAL),
        Column("rsi_14", ColumnType.REAL),
        Column("volume", ColumnType.INTEGER),
        Column("avg_volume_10d", ColumnType.INTEGER),
        Column("beta", ColumnType.REAL),
    ],
    foreign_keys=[
        ForeignKey("stock_id", "stock_cache"),
    ],
    unique_constraints=[
        UniqueConstraint(["stock_id", "date"]),
    ]
)

TABLES["stock_securities"] = Table(
    name="stock_securities",
    columns=[
        id_column(),
        Column("symbol", ColumnType.TEXT, nullable=False),
        Column("name", ColumnType.TEXT),
        Column("sector", ColumnType.TEXT),
        Column("security_type", ColumnType.TEXT, default="Stock"),
        Column("is_sp500", ColumnType.INTEGER, default=0),
        Column("list_name", ColumnType.TEXT, nullable=False),
        created_at_column(),
        updated_at_column(),
    ],
    unique_constraints=[
        UniqueConstraint(["symbol", "list_name"]),
    ]
)

# -----------------------------------------------------------------------------
# CRYPTO CACHE TABLES
# -----------------------------------------------------------------------------

TABLES["crypto_cache"] = Table(
    name="crypto_cache",
    columns=[
        id_column(),
        Column("coin_id", ColumnType.TEXT, nullable=False, unique=True),
        Column("symbol", ColumnType.TEXT, nullable=False),
        Column("name", ColumnType.TEXT),
        created_at_column(),
        Column("closed_at", ColumnType.TIMESTAMP),
    ]
)

TABLES["crypto_price_history"] = Table(
    name="crypto_price_history",
    columns=[
        id_column(),
        Column("crypto_id", ColumnType.INTEGER, nullable=False),
        Column("date", ColumnType.DATE, nullable=False),
        Column("close_price", ColumnType.REAL, nullable=False),
        Column("volume", ColumnType.REAL),
    ],
    foreign_keys=[
        ForeignKey("crypto_id", "crypto_cache"),
    ],
    unique_constraints=[
        UniqueConstraint(["crypto_id", "date"]),
    ]
)

TABLES["crypto_market_cap_history"] = Table(
    name="crypto_market_cap_history",
    columns=[
        id_column(),
        Column("crypto_id", ColumnType.INTEGER, nullable=False),
        Column("date", ColumnType.DATE, nullable=False),
        Column("market_cap", ColumnType.REAL, nullable=False),
    ],
    foreign_keys=[
        ForeignKey("crypto_id", "crypto_cache"),
    ],
    unique_constraints=[
        UniqueConstraint(["crypto_id", "date"]),
    ]
)

TABLES["crypto_daily_metrics"] = Table(
    name="crypto_daily_metrics",
    columns=[
        id_column(),
        Column("crypto_id", ColumnType.INTEGER, nullable=False),
        Column("date", ColumnType.DATE, nullable=False),
        Column("circulating_supply", ColumnType.REAL),
        Column("total_supply", ColumnType.REAL),
        Column("max_supply", ColumnType.REAL),
        Column("market_cap_rank", ColumnType.INTEGER),
        Column("fully_diluted_valuation", ColumnType.REAL),
        Column("ath", ColumnType.REAL),
        Column("ath_change_percent", ColumnType.REAL),
        Column("atl", ColumnType.REAL),
        Column("atl_change_percent", ColumnType.REAL),
        Column("price_change_24h_pct", ColumnType.REAL),
        Column("price_change_7d_pct", ColumnType.REAL),
        Column("price_change_30d_pct", ColumnType.REAL),
        Column("sma_50", ColumnType.REAL),
        Column("sma_200", ColumnType.REAL),
        Column("rsi_14", ColumnType.REAL),
        Column("volume_24h", ColumnType.REAL),
    ],
    foreign_keys=[
        ForeignKey("crypto_id", "crypto_cache"),
    ],
    unique_constraints=[
        UniqueConstraint(["crypto_id", "date"]),
    ]
)

# =============================================================================
# INDEX DEFINITIONS
# =============================================================================

INDEXES: List[Index] = [
    # Transaction indexes
    Index("idx_transactions_date", "transactions", ["date"]),
    Index("idx_transactions_type_id", "transactions", ["transaction_type_id"]),
    Index("idx_transaction_types_description", "transaction_types", ["description"]),
    Index("idx_transaction_types_type_category", "transaction_types", ["type", "category"]),
    Index("idx_transaction_types_normalized_key", "transaction_types", ["normalized_key"]),

    # Stock cache indexes
    Index("idx_stock_price_history_stock_date", "stock_price_history", ["stock_id", "date"]),
    Index("idx_stock_daily_metrics_stock_date", "stock_daily_metrics", ["stock_id", "date"]),
    Index("idx_stock_market_cap_history_stock_date", "stock_market_cap_history", ["stock_id", "date"]),

    # Crypto cache indexes
    Index("idx_crypto_price_history_crypto_date", "crypto_price_history", ["crypto_id", "date"]),
    Index("idx_crypto_daily_metrics_crypto_date", "crypto_daily_metrics", ["crypto_id", "date"]),
    Index("idx_crypto_market_cap_history_crypto_date", "crypto_market_cap_history", ["crypto_id", "date"]),

    # Tax indexes
    Index("idx_tax_jobs_year_id", "tax_jobs", ["year_id"]),

    # Reimbursement indexes
    Index("idx_reimbursements_transaction_id", "reimbursements", ["transaction_id"]),

    # Import tracking indexes
    Index("idx_import_history_source_id", "import_history", ["import_source_id"]),
    Index("idx_import_history_file_hash", "import_history", ["file_hash"]),
    Index("idx_transactions_import_source_id", "transactions", ["import_source_id"]),

    # Net worth history indexes
    Index("idx_account_transactions_account", "account_transactions", ["account_type", "account_id", "date"]),
    Index("idx_asset_value_events_possession_date", "asset_value_events", ["possession_id", "date"]),
    Index("idx_asset_expenses_possession_date", "asset_expenses", ["possession_id", "date"]),
    Index("idx_cashback_rules_source_id", "cashback_rules", ["import_source_id"]),
    Index("idx_crypto_transactions_holding_date", "crypto_transactions", ["crypto_holding_id", "transaction_date"]),
]

# =============================================================================
# TABLE CREATION ORDER (respects foreign key dependencies)
# =============================================================================

# Tables must be created in this order to satisfy foreign key constraints
TABLE_CREATION_ORDER: List[str] = [
    # Independent tables (no foreign keys)
    "transaction_types",
    "possessions",
    "investments",
    "savings_accounts",
    "loans",
    "portfolios",
    "forecast_overrides",
    "user_profile",
    "custom_categories",
    "hidden_categories",
    "tax_data",
    "tax_years",
    "import_sources",
    "subscriptions",
    "dismissed_subscription_suggestions",
    "stock_cache",
    "crypto_cache",
    "stock_securities",

    # Dependent tables (have foreign keys)
    "transactions",
    "reimbursements",
    "tax_jobs",
    "import_history",
    "stock_holdings",
    "stock_transactions",
    "crypto_holdings",
    "crypto_transactions",
    "stock_price_history",
    "stock_market_cap_history",
    "stock_daily_metrics",
    "crypto_price_history",
    "crypto_market_cap_history",
    "crypto_daily_metrics",
    "account_transactions",
    "asset_value_events",
    "asset_expenses",
    "cashback_rules",
]

# =============================================================================
# MIGRATION DEFINITIONS
# =============================================================================

@dataclass
class Migration:
    """Defines a schema migration (adding columns to existing tables)"""
    table: str
    column: str
    column_type: ColumnType
    default: Any = None

    def to_sql(self) -> str:
        """Generate ALTER TABLE SQL statement"""
        sql = f"ALTER TABLE {self.table} ADD COLUMN {self.column} {self.column_type.value}"
        if self.default is not None:
            if isinstance(self.default, str) and self.default.upper() not in ('CURRENT_TIMESTAMP',):
                sql += f" DEFAULT '{self.default}'"
            else:
                sql += f" DEFAULT {self.default}"
        return sql


# Migrations for adding columns to existing tables
MIGRATIONS: List[Migration] = [
    Migration("portfolios", "count_in_networth", ColumnType.INTEGER, 1),
    Migration("portfolios", "cash_balance", ColumnType.REAL, 0),
    Migration("stock_holdings", "portfolio_id", ColumnType.INTEGER),
    Migration("transactions", "subscription_id", ColumnType.INTEGER),
    Migration("custom_categories", "budget_period", ColumnType.TEXT, "monthly"),
    Migration("tax_data", "bonus", ColumnType.REAL, 0),
    Migration("tax_data", "city", ColumnType.TEXT, ""),
    Migration("savings_accounts", "show_on_home", ColumnType.INTEGER, 0),
    Migration("savings_accounts", "goal_amount", ColumnType.REAL),
    Migration("tax_jobs", "ira_contrib", ColumnType.REAL, 0),
    Migration("tax_jobs", "other_pretax", ColumnType.REAL, 0),
    Migration("tax_jobs", "mortgage_interest", ColumnType.REAL, 0),
    Migration("tax_jobs", "salt", ColumnType.REAL, 0),
    Migration("tax_jobs", "charitable", ColumnType.REAL, 0),
    Migration("tax_jobs", "medical", ColumnType.REAL, 0),
    Migration("tax_jobs", "other_itemized", ColumnType.REAL, 0),
    Migration("transactions", "import_source_id", ColumnType.INTEGER),
    Migration("stock_transactions", "realized_gain", ColumnType.REAL),
    Migration("crypto_transactions", "realized_gain", ColumnType.REAL),
    Migration("tax_jobs", "federal_withholding", ColumnType.REAL, 0),
    Migration("tax_jobs", "state_withholding", ColumnType.REAL, 0),
    Migration("tax_jobs", "employer_match", ColumnType.REAL, 0),
    Migration("tax_jobs", "hsa_employer_contrib", ColumnType.REAL, 0),
    Migration("tax_jobs", "retirement_type", ColumnType.TEXT, "traditional"),
    Migration("tax_jobs", "retirement_pct_traditional", ColumnType.REAL, 0),
    Migration("tax_jobs", "retirement_pct_roth", ColumnType.REAL, 0),
    Migration("tax_jobs", "employer_match_pct", ColumnType.REAL, 0),
    Migration("loans", "archived", ColumnType.INTEGER, 0),
    Migration("stock_holdings", "archived", ColumnType.INTEGER, 0),
    Migration("crypto_holdings", "archived", ColumnType.INTEGER, 0),
    Migration("transaction_types", "normalized_key", ColumnType.TEXT),
    Migration("import_sources", "column_mapping", ColumnType.TEXT),
    Migration("loans", "home_value", ColumnType.REAL, 0),
    Migration("loans", "property_tax_rate", ColumnType.REAL, 0),
    Migration("loans", "home_insurance_rate", ColumnType.REAL, 0),
    Migration("loans", "upkeep_rate", ColumnType.REAL, 0),
    Migration("loans", "home_appreciation_rate", ColumnType.REAL, 0),
    Migration("loans", "home_insurance_annual", ColumnType.REAL, 0),
    Migration("loans", "hoa_monthly", ColumnType.REAL, 0),
    Migration("loans", "upkeep_monthly", ColumnType.REAL, 0),
]


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_table(name: str) -> Optional[Table]:
    """Get a table definition by name"""
    return TABLES.get(name)


def get_all_tables() -> Dict[str, Table]:
    """Get all table definitions"""
    return TABLES


def get_table_columns(name: str) -> List[str]:
    """Get column names for a table"""
    table = TABLES.get(name)
    if table:
        return [col.name for col in table.columns]
    return []


def get_create_table_sql(name: str) -> Optional[str]:
    """Get CREATE TABLE SQL for a table"""
    table = TABLES.get(name)
    if table:
        return table.to_sql()
    return None


def get_all_create_table_sql() -> List[str]:
    """Get all CREATE TABLE SQL statements in correct order"""
    return [TABLES[name].to_sql() for name in TABLE_CREATION_ORDER if name in TABLES]


def get_all_create_index_sql() -> List[str]:
    """Get all CREATE INDEX SQL statements"""
    return [idx.to_sql() for idx in INDEXES]
