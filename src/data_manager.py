"""
Data Manager - SQLite Version
Handles all financial data operations using SQLite database with multiple tables:

Transaction Management:
- transaction_types: Stores unique transaction type definitions (category mappings)
- transactions: Stores individual transaction records with foreign key to transaction_types

Asset Management:
- possessions: Tracks physical assets (vehicles, electronics, etc.)
- investments: Tracks investment accounts (401k, IRA, stocks, etc.)
- savings_accounts: Tracks savings/checking accounts
- loans: Tracks debts and loans (mortgages, auto loans, etc.)

DataManager itself holds only schema bootstrap (__init__, get_connection,
init_database and its migration helpers). All domain methods are implemented
in src/repositories/ and composed in via multiple inheritance below - see
CLAUDE.md "Known Architecture Issues in data_manager.py" for the reasoning.
"""

import sqlite3
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from contextlib import contextmanager
from Logger import *

from constants import *
from database_schema import (
    TABLES, INDEXES, MIGRATIONS, TABLE_CREATION_ORDER,
    get_all_create_table_sql, get_all_create_index_sql
)

from repositories.transactions import TransactionsMixin
from repositories.categories import CategoriesMixin
from repositories.possessions import PossessionsMixin
from repositories.legacy_investments import LegacyInvestmentsMixin
from repositories.stock_holdings import StockHoldingsMixin
from repositories.crypto_holdings import CryptoHoldingsMixin
from repositories.portfolios import PortfoliosMixin
from repositories.savings import SavingsMixin
from repositories.loans import LoansMixin
from repositories.subscriptions import SubscriptionsMixin
from repositories.net_worth import NetWorthMixin
from repositories.net_worth_history import NetWorthHistoryMixin
from repositories.account_transactions import AccountTransactionsMixin
from repositories.budgets import BudgetsMixin
from repositories.profile import ProfileMixin
from repositories.tax import TaxMixin
from repositories.stock_price_cache import StockPriceCacheMixin
import technical_indicators
from repositories.crypto_price_cache import CryptoPriceCacheMixin
from repositories.import_history import ImportHistoryMixin
from repositories.cashback import CashbackMixin
from repositories.reimbursements import ReimbursementsMixin
from repositories.forecast import ForecastMixin

# Valid date range options

def get_app_base_path() -> str:
    """Get the base path for app data folders.

    For executables: directory containing the executable
    For development: current working directory
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.getcwd()

def get_logs_path(filename: str) -> str:
    """Get path for log files in the Logs subfolder.

    Creates the Logs folder if it doesn't exist.
    """
    base_path = get_app_base_path()
    logs_folder = os.path.join(base_path, "Logs")

    # Create Logs folder if it doesn't exist
    if not os.path.exists(logs_folder):
        os.makedirs(logs_folder)

    return os.path.join(logs_folder, filename)


def get_data_path(filename: str) -> str:
    """Get path for data files (database) in the Database subfolder.

    If filename is already an absolute path, returns it directly.
    Otherwise, creates the Database folder if it doesn't exist and returns path within it.
    """
    # If already an absolute path, use it directly
    if os.path.isabs(filename):
        return filename

    base_path = get_app_base_path()
    db_folder = os.path.join(base_path, "Database")

    # Create Database folder if it doesn't exist
    if not os.path.exists(db_folder):
        os.makedirs(db_folder)

    return os.path.join(db_folder, filename)

class DataManager(
    ProfileMixin, BudgetsMixin, TaxMixin,
    PossessionsMixin, LegacyInvestmentsMixin, SavingsMixin, LoansMixin,
    SubscriptionsMixin, StockHoldingsMixin, CryptoHoldingsMixin, PortfoliosMixin,
    CategoriesMixin, TransactionsMixin, NetWorthMixin,
    StockPriceCacheMixin, CryptoPriceCacheMixin, ImportHistoryMixin,
    AccountTransactionsMixin, NetWorthHistoryMixin, CashbackMixin,
    ReimbursementsMixin, ForecastMixin,
):
    """Manages transaction data using SQLite database"""

    # Valid transaction types

    def __init__(self, db_file: str = "finance_data.db"):
        self.db_file = db_file
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        self.init_database()

    @contextmanager
    def get_connection(self):
        """Context manager for database connections"""
        conn = sqlite3.connect(get_data_path(self.db_file))
        conn.row_factory = sqlite3.Row  # Enable column access by name
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()

    # Pass-throughs preserving the pre-split API (these used to be
    # @staticmethod on DataManager; the real implementations now live in
    # technical_indicators.py so they're usable without a DB connection).
    calculate_sma = staticmethod(technical_indicators.calculate_sma)
    calculate_rsi = staticmethod(technical_indicators.calculate_rsi)
    calculate_avg_volume = staticmethod(technical_indicators.calculate_avg_volume)

    def init_database(self):
        """Initialize database schema with all tables using centralized schema definitions"""
        self.logger.debug("Entered")
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Create all tables from schema definitions (in correct order for FK constraints)
            for sql in get_all_create_table_sql():
                try:
                    cursor.execute(sql)
                except sqlite3.OperationalError as e:
                    self.logger.debug(f"Table creation note: {e}")

            # Create all indexes from schema definitions
            for sql in get_all_create_index_sql():
                try:
                    cursor.execute(sql)
                except sqlite3.OperationalError as e:
                    self.logger.debug(f"Index creation note: {e}")

            # Apply migrations for existing databases (add columns if missing)
            self._apply_schema_migrations(conn)

            # Add date columns to asset/liability tables if they don't exist
            self._add_date_columns_to_assets(conn)

            # Add monthly_contribution columns for forecast planning
            self._add_monthly_contribution_columns(conn)

        # One-time migration of legacy single-job-per-year tax data (no-ops
        # once tax_years already has rows)
        self.migrate_legacy_tax_data()

        # One-time migration of tax_jobs' old dollar-amount retirement/employer
        # match contributions into percent-of-salary (no-ops per-row once the
        # old dollar columns have been zeroed by a prior run)
        self.migrate_job_contributions_to_percent()

        # One-time seed of an initial history entry for every account/asset/
        # holding that predates the net-worth-history feature (no-ops per-row
        # once it already has at least one event/transaction)
        self.backfill_net_worth_events()

        # One-time: archive any loan/stock/crypto holding already at a zero
        # balance before the archived column existed (no-ops per-row once set)
        self.backfill_archived_status()

        # One-time: compute normalized_key for every transaction_types row
        # that predates it (no-ops once every row already has one)
        self.backfill_normalized_keys()

        # One-time: split the old "Bills & Utilities" category into
        # Housing/Utilities/Insurance, and reclassify a few known
        # Entertainment/Events rows into Sports & Recreation (no-ops once
        # no row still has the old category/subcategory combination)
        self.migrate_bills_utilities_breakdown()

        # One-time: rename the old Pet "Basic Needs & Toys" subcategory to
        # "Food & Litter" (no-ops once no row has the old name)
        self.migrate_pet_subcategories()

    def _apply_schema_migrations(self, conn):
        """Apply schema migrations to add missing columns to existing tables"""
        cursor = conn.cursor()

        for migration in MIGRATIONS:
            try:
                # Check if column already exists
                cursor.execute(f"PRAGMA table_info({migration.table})")
                columns = [col[1] for col in cursor.fetchall()]

                if migration.column not in columns:
                    cursor.execute(migration.to_sql())
                    self.logger.info(f"Migration: Added {migration.column} to {migration.table}")
            except sqlite3.OperationalError as e:
                # Column already exists or table doesn't exist yet
                self.logger.debug(f"Migration note for {migration.table}.{migration.column}: {e}")

    def _populate_default_transaction_types(self, conn):
        self.logger.debug("Entered")
        """Populate transaction_types table with all possible combinations"""
        cursor = conn.cursor()

        # Check if table already has data
        cursor.execute('SELECT COUNT(*) FROM transaction_types')
        count = cursor.fetchone()[0]

        # if count > 0:
        #     # Already populated, skip
        #     return

        # Income combinations
        for category in INCOME_CATEGORIES:
            subcategories = INCOME_SUBCATEGORIES.get(category, [])
            if subcategories:
                for subcategory in subcategories:
                    description = f"Income - {category} - {subcategory}"
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                            VALUES (?, ?, ?, ?)
                        ''', (description, 'Income', category, subcategory))
                    except Exception as e:
                        self.logger.error(f"Error inserting {description}: {e}")
            else:
                # Category with no subcategories
                description = f"Income - {category}"
                try:
                    cursor.execute('''
                        INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                        VALUES (?, ?, ?, ?)
                    ''', (description, 'Income', category, None))
                except Exception as e:
                    self.logger.error(f"Error inserting {description}: {e}")

        # Expense combinations
        for category in EXPENSE_CATEGORIES:
            subcategories = EXPENSE_SUBCATEGORIES.get(category, [])
            if subcategories:
                for subcategory in subcategories:
                    description = f"Expense - {category} - {subcategory}"
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                            VALUES (?, ?, ?, ?)
                        ''', (description, 'Expense', category, subcategory))
                    except Exception as e:
                        self.logger.error(f"Error inserting {description}: {e}")
            else:
                # Category with no subcategories
                description = f"Expense - {category}"
                try:
                    cursor.execute('''
                        INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                        VALUES (?, ?, ?, ?)
                    ''', (description, 'Expense', category, None))
                except Exception as e:
                    self.logger.error(f"Error inserting {description}: {e}")

        # Contribution combinations
        for category in CONTRIBUTION_CATEGORIES:
            subcategories = CONTRIBUTION_SUBCATEGORIES.get(category, [])
            if subcategories:
                for subcategory in subcategories:
                    description = f"Contribution - {category} - {subcategory}"
                    try:
                        cursor.execute('''
                            INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                            VALUES (?, ?, ?, ?)
                        ''', (description, 'Contribution', category, subcategory))
                    except Exception as e:
                        self.logger.error(f"Error inserting {description}: {e}")
            else:
                # Category with no subcategories
                description = f"Contribution - {category}"
                try:
                    cursor.execute('''
                        INSERT OR IGNORE INTO transaction_types (description, type, category, subcategory)
                        VALUES (?, ?, ?, ?)
                    ''', (description, 'Contribution', category, None))
                except Exception as e:
                    self.logger.error(f"Error inserting {description}: {e}")

        conn.commit()

        # Count how many were inserted
        cursor.execute('SELECT COUNT(*) FROM transaction_types')
        total = cursor.fetchone()[0]
        cursor.execute('SELECT * FROM transaction_types')
        res = cursor.fetchall()

    def _add_date_columns_to_assets(self, conn):
        self.logger.debug("Entered")
        """Add date columns to asset/liability tables if they don't exist"""
        cursor = conn.cursor()

        # Add acquisition_date to investments
        try:
            cursor.execute('ALTER TABLE investments ADD COLUMN acquisition_date DATE')
            self.logger.info("Added acquisition_date column to investments table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        # Add opened_date to savings_accounts
        try:
            cursor.execute('ALTER TABLE savings_accounts ADD COLUMN opened_date DATE')
            self.logger.info("Added opened_date column to savings_accounts table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        # Add origination_date to loans
        try:
            cursor.execute('ALTER TABLE loans ADD COLUMN origination_date DATE')
            self.logger.info("Added origination_date column to loans table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        conn.commit()

    def _add_monthly_contribution_columns(self, conn):
        """Add monthly_contribution columns for forecast planning"""
        self.logger.debug("Entered")
        cursor = conn.cursor()

        # Add monthly_contribution to investments
        try:
            cursor.execute('ALTER TABLE investments ADD COLUMN monthly_contribution REAL DEFAULT 0')
            self.logger.info("Added monthly_contribution column to investments table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        # Add monthly_contribution to savings_accounts
        try:
            cursor.execute('ALTER TABLE savings_accounts ADD COLUMN monthly_contribution REAL DEFAULT 0')
            self.logger.info("Added monthly_contribution column to savings_accounts table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        # Add monthly_contribution to loans
        try:
            cursor.execute('ALTER TABLE loans ADD COLUMN monthly_contribution REAL DEFAULT 0')
            self.logger.info("Added monthly_contribution column to loans table")
        except sqlite3.OperationalError:
            # Column already exists
            pass

        conn.commit()
