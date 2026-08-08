"""
Utilities
Helper functions and classes used throughout the application.
"""

from datetime import datetime
from typing import Optional, Callable
import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
import re
from constants import *


def auto_format_date(date_str: str) -> str:
    """
    Auto-format various date input formats to YYYY-MM-DD.
    Accepts: MMDDYYYY, MMDDYY, MM/DD/YYYY, MM-DD-YYYY, YYYY-MM-DD, DDMMYYYY, etc.
    Returns the formatted date or original string if parsing fails.
    """
    date_str = date_str.strip()
    if not date_str:
        return date_str

    # Already in correct format
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str

    # Try various formats with separators
    formats_to_try = [
        '%m/%d/%Y',      # 07/22/2024
        '%m-%d-%Y',      # 07-22-2024
        '%m/%d/%y',      # 07/22/24
        '%m-%d-%y',      # 07-22-24
        '%Y/%m/%d',      # 2024/07/22
        '%d/%m/%Y',      # 22/07/2024 (European)
        '%d-%m-%Y',      # 22-07-2024 (European)
        '%d/%m/%y',      # 22/07/24 (European)
        '%d-%m-%y',      # 22-07-24 (European)
    ]

    for fmt in formats_to_try:
        try:
            dt = datetime.strptime(date_str, fmt)
            return dt.strftime('%Y-%m-%d')
        except ValueError:
            continue

    # Try numeric-only formats (no separators)
    digits_only = re.sub(r'\D', '', date_str)

    if len(digits_only) == 8:
        # Try MMDDYYYY first (US format)
        try:
            dt = datetime.strptime(digits_only, '%m%d%Y')
            if 1 <= dt.month <= 12 and 1 <= dt.day <= 31:
                return dt.strftime('%Y-%m-%d')
        except ValueError:
            pass
        # Try YYYYMMDD
        try:
            dt = datetime.strptime(digits_only, '%Y%m%d')
            return dt.strftime('%Y-%m-%d')
        except ValueError:
            pass
        # Try DDMMYYYY (European)
        try:
            dt = datetime.strptime(digits_only, '%d%m%Y')
            if 1 <= dt.month <= 12 and 1 <= dt.day <= 31:
                return dt.strftime('%Y-%m-%d')
        except ValueError:
            pass

    elif len(digits_only) == 6:
        # Try MMDDYY first (US format)
        try:
            dt = datetime.strptime(digits_only, '%m%d%y')
            if 1 <= dt.month <= 12 and 1 <= dt.day <= 31:
                return dt.strftime('%Y-%m-%d')
        except ValueError:
            pass
        # Try DDMMYY (European)
        try:
            dt = datetime.strptime(digits_only, '%d%m%y')
            if 1 <= dt.month <= 12 and 1 <= dt.day <= 31:
                return dt.strftime('%Y-%m-%d')
        except ValueError:
            pass

    # Return original if nothing worked
    return date_str


def bind_date_autoformat(entry_widget, string_var=None):
    """
    Bind auto-formatting to a date entry widget.
    Call this on any Entry or DateEntry widget that accepts date input.

    Args:
        entry_widget: The Entry widget to bind
        string_var: Optional StringVar to update (if using Entry with textvariable)
    """
    def on_focus_out(event):
        if string_var:
            current = string_var.get()
            formatted = auto_format_date(current)
            if formatted != current:
                string_var.set(formatted)
        elif hasattr(entry_widget, 'get') and hasattr(entry_widget, 'delete') and hasattr(entry_widget, 'insert'):
            current = entry_widget.get()
            formatted = auto_format_date(current)
            if formatted != current:
                entry_widget.delete(0, tk.END)
                entry_widget.insert(0, formatted)

    entry_widget.bind('<FocusOut>', on_focus_out, add='+')
    return entry_widget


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


class CenteredMessageDialog:
    """
    Custom message dialog that centers on its parent window with improved styling.
    Replaces standard tkinter messageboxes.
    """

    # Color schemes for different dialog types
    DIALOG_STYLES = {
        "info": {
            "icon": "ℹ",
            "icon_bg": "#0d6efd",
            "icon_fg": "white",
            "bootstyle": "info",
            "accent": "#0d6efd"
        },
        "warning": {
            "icon": "⚠",
            "icon_bg": "#ffc107",
            "icon_fg": "#212529",
            "bootstyle": "warning",
            "accent": "#ffc107"
        },
        "error": {
            "icon": "✕",
            "icon_bg": "#dc3545",
            "icon_fg": "white",
            "bootstyle": "danger",
            "accent": "#dc3545"
        },
        "question": {
            "icon": "?",
            "icon_bg": "#6f42c1",
            "icon_fg": "white",
            "bootstyle": "primary",
            "accent": "#6f42c1"
        },
        "success": {
            "icon": "✓",
            "icon_bg": "#198754",
            "icon_fg": "white",
            "bootstyle": "success",
            "accent": "#198754"
        }
    }

    def __init__(self, parent: tk.Widget, title: str, message: str,
                 dialog_type: str = "info", buttons: list = None):
        """
        Create a centered message dialog.

        Args:
            parent: Parent widget to center on
            title: Dialog title
            message: Message to display
            dialog_type: Type of dialog (info, warning, error, question, success)
            buttons: List of button labels. Default depends on dialog_type.
        """
        self.result = None
        self.parent = parent

        # Get the root window
        root = parent.winfo_toplevel()

        # Get style configuration
        style_config = self.DIALOG_STYLES.get(dialog_type, self.DIALOG_STYLES["info"])

        # Create dialog (hidden initially to prevent flicker)
        self.dialog = tb.Toplevel(root)
        self.dialog.withdraw()
        self.dialog.title(title)
        self.dialog.transient(root)
        self.dialog.resizable(False, False)

        # Main frame with padding
        main_frame = ttk.Frame(self.dialog, padding=25)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Content frame for icon and message
        content_frame = ttk.Frame(main_frame)
        content_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 20))

        # Icon with circular background
        # Note: ttk.Frame doesn't support 'background' option directly, so we use
        # the theme's background color from style lookup
        try:
            style = ttk.Style()
            bg_color = style.lookup('TFrame', 'background') or '#2b3e50'
        except Exception:
            bg_color = '#2b3e50'

        icon_container = tk.Canvas(
            content_frame,
            width=50,
            height=50,
            highlightthickness=0,
            bg=bg_color
        )
        icon_container.pack(side=tk.LEFT, padx=(0, 18))

        # Draw circular background
        icon_container.create_oval(2, 2, 48, 48, fill=style_config["icon_bg"], outline="")

        # Draw icon text
        icon_container.create_text(
            25, 25,
            text=style_config["icon"],
            font=("Segoe UI", 20, "bold"),
            fill=style_config["icon_fg"]
        )

        # Message frame for title and text
        msg_frame = ttk.Frame(content_frame)
        msg_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Title label (bold)
        title_label = ttk.Label(
            msg_frame,
            text=title,
            font=("Segoe UI", 11, "bold")
        )
        title_label.pack(anchor=tk.W)

        # Message label with word wrap
        msg_label = ttk.Label(
            msg_frame,
            text=message,
            wraplength=320,
            font=("Segoe UI", 10),
            justify=tk.LEFT
        )
        msg_label.pack(anchor=tk.W, pady=(5, 0))

        # Separator line
        separator = ttk.Separator(main_frame, orient='horizontal')
        separator.pack(fill=tk.X, pady=(0, 15))

        # Button frame
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X)

        # Default buttons based on type
        if buttons is None:
            if dialog_type == "question":
                buttons = [("Yes", True), ("No", False)]
            else:
                buttons = [("OK", True)]

        # Store first button for focus
        first_btn = None

        # Create buttons (right-aligned)
        for i, btn_info in enumerate(reversed(buttons)):
            if isinstance(btn_info, tuple):
                text, value = btn_info
            else:
                text, value = btn_info, btn_info

            # Primary button gets accent color, others are secondary
            btn_style = style_config["bootstyle"] if i == len(buttons) - 1 else "secondary-outline"
            btn = tb.Button(
                button_frame,
                text=text,
                command=lambda v=value: self._on_button(v),
                bootstyle=btn_style,
                width=12
            )
            btn.pack(side=tk.RIGHT, padx=(8, 0))

            if i == len(buttons) - 1:
                first_btn = btn

        # Handle window close
        self.dialog.protocol("WM_DELETE_WINDOW", lambda: self._on_button(None))

        # Set minimum size and update
        self.dialog.update_idletasks()
        min_width = max(380, self.dialog.winfo_reqwidth())
        min_height = self.dialog.winfo_reqheight()
        self.dialog.minsize(min_width, min_height)

        # Center on parent and show
        center_dialog(self.dialog, parent)
        self.dialog.deiconify()

        # Make modal
        self.dialog.grab_set()
        if first_btn:
            first_btn.focus_set()

        # Bind Enter key to first button
        self.dialog.bind('<Return>', lambda e: self._on_button(buttons[0][1] if isinstance(buttons[0], tuple) else buttons[0]))
        self.dialog.bind('<Escape>', lambda e: self._on_button(None if dialog_type != "question" else False))

    def _on_button(self, value):
        """Handle button click."""
        self.result = value
        self.dialog.destroy()

    def show(self):
        """Show dialog and wait for response."""
        self.dialog.wait_window()
        return self.result


def show_info(parent: tk.Widget, title: str, message: str) -> None:
    """Show an information message dialog centered on parent."""
    dialog = CenteredMessageDialog(parent, title, message, "info")
    dialog.show()


def show_warning(parent: tk.Widget, title: str, message: str) -> None:
    """Show a warning message dialog centered on parent."""
    dialog = CenteredMessageDialog(parent, title, message, "warning")
    dialog.show()


def show_error(parent: tk.Widget, title: str, message: str) -> None:
    """Show an error message dialog centered on parent."""
    dialog = CenteredMessageDialog(parent, title, message, "error")
    dialog.show()


def show_success(parent: tk.Widget, title: str, message: str) -> None:
    """Show a success message dialog centered on parent."""
    dialog = CenteredMessageDialog(parent, title, message, "success")
    dialog.show()


def ask_yes_no(parent: tk.Widget, title: str, message: str) -> bool:
    """Show a yes/no question dialog centered on parent. Returns True for Yes, False for No."""
    dialog = CenteredMessageDialog(parent, title, message, "question")
    result = dialog.show()
    return result == True


def ask_ok_cancel(parent: tk.Widget, title: str, message: str) -> bool:
    """Show an OK/Cancel dialog centered on parent. Returns True for OK, False for Cancel."""
    dialog = CenteredMessageDialog(
        parent, title, message, "question",
        buttons=[("OK", True), ("Cancel", False)]
    )
    result = dialog.show()
    return result == True

# Helper to get all subcategories for a type and category from constants
def get_all_subcategories_for_category(trans_type, category):
    if trans_type == 'Income':
        return INCOME_SUBCATEGORIES.get(category, [])
    elif trans_type == 'Expense':
        return EXPENSE_SUBCATEGORIES.get(category, [])
    elif trans_type == 'Contribution':
        return CONTRIBUTION_SUBCATEGORIES.get(category, [])
    return []

# Helper to get all categories for a type from constants
def get_all_categories_for_type(trans_type):
    if trans_type == 'Income':
        return INCOME_CATEGORIES
    elif trans_type == 'Expense':
        return EXPENSE_CATEGORIES
    elif trans_type == 'Contribution':
        return CONTRIBUTION_CATEGORIES
    return []
    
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

        # Remove time component if present (e.g., "2024-01-15 10:30:00" -> "2024-01-15")
        if ' ' in date_str:
            date_str = date_str.split(' ')[0]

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
