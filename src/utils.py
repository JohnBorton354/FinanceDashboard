"""
Utilities
Helper functions and classes used throughout the application.
"""

from datetime import datetime
from typing import Optional
import tkinter as tk


def center_dialog(dialog: tk.Toplevel, parent: tk.Widget = None):
    """
    Center a dialog window on its parent window or screen.

    Args:
        dialog: The Toplevel dialog to center.
        parent: The parent widget to center on. If None, centers on screen.
    """
    dialog.update_idletasks()

    dialog_width = dialog.winfo_width()
    dialog_height = dialog.winfo_height()

    if parent:
        # Get the root window from the parent widget
        root = parent.winfo_toplevel()
        parent_x = root.winfo_x()
        parent_y = root.winfo_y()
        parent_width = root.winfo_width()
        parent_height = root.winfo_height()

        # Calculate position to center on parent
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2
    else:
        # Center on screen
        screen_width = dialog.winfo_screenwidth()
        screen_height = dialog.winfo_screenheight()
        x = (screen_width - dialog_width) // 2
        y = (screen_height - dialog_height) // 2

    # Ensure dialog is not off-screen
    x = max(0, x)
    y = max(0, y)

    dialog.geometry(f"+{x}+{y}")

class DateParser:
    """Handles parsing of dates in multiple formats"""
    
    def __init__(self):
        self.date_formats = [
            '%Y-%m-%d',      # 2024-01-15
            '%m/%d/%Y',      # 01/15/2024
            '%m/%d/%y',      # 01/15/24
            '%Y/%m/%d',      # 2024/01/15
            '%d/%m/%Y',      # 15/01/2024 (European format)
            '%d-%m-%Y',      # 15-01-2024
            '%m-%d-%Y'       # 01-15-2024
        ]
    
    def parse_date(self, date_str: str) -> str:
        """Parse date string in multiple formats and return YYYY-MM-DD format"""
        date_str = date_str.strip()
        
        for date_format in self.date_formats:
            try:
                parsed_date = datetime.strptime(date_str, date_format)
                return parsed_date.strftime('%Y-%m-%d')
            except ValueError:
                continue
        
        # If no format worked, raise an error
        raise ValueError(f"Unable to parse date '{date_str}'. Supported formats: YYYY-MM-DD, MM/DD/YYYY, MM/DD/YY, etc.")


def format_currency(amount: float, show_sign: bool = False) -> str:
    """Format amount as currency string"""
    formatted = f"${abs(amount):,.2f}"
    if show_sign and amount < 0:
        formatted = f"-{formatted}"
    return formatted


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safely divide two numbers, returning default if denominator is zero"""
    try:
        return numerator / denominator if denominator != 0 else default
    except (TypeError, ZeroDivisionError):
        return default


def truncate_text(text: str, max_length: int = 50) -> str:
    """Truncate text to specified length with ellipsis"""
    if len(text) <= max_length:
        return text
    return text[:max_length-3] + "..."


def validate_transaction_data(transaction: dict) -> tuple[bool, Optional[str]]:
    """Validate transaction data and return (is_valid, error_message)"""
    required_fields = ['date', 'type', 'category', 'amount']
    
    # Check required fields
    for field in required_fields:
        if field not in transaction or not str(transaction[field]).strip():
            return False, f"Missing required field: {field}"
    
    # Validate transaction type
    if transaction['type'] not in ['Income', 'Expense']:
        return False, f"Invalid transaction type: {transaction['type']}"
    
    # Validate amount
    try:
        amount = float(transaction['amount'])
        if amount <= 0:
            return False, "Amount must be positive"
    except (ValueError, TypeError):
        return False, "Invalid amount format"
    
    # Validate date format
    try:
        datetime.strptime(transaction['date'], '%Y-%m-%d')
    except ValueError:
        return False, "Invalid date format (expected YYYY-MM-DD)"
    
    return True, None
