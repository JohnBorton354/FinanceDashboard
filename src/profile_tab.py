"""
Profile Tab
Manages user profile settings including:
- Personal information (name, birthday, age)
- Retirement goals (retirement age, withdrawal targets)
- Custom categories and subcategories
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, date
from typing import Callable, Optional, Dict, List
from ttkbootstrap.constants import *
import ttkbootstrap as ttkb

from Logger import Logger
from constants import (
    INCOME_CATEGORIES, EXPENSE_CATEGORIES, CONTRIBUTION_CATEGORIES,
    INCOME_SUBCATEGORIES, EXPENSE_SUBCATEGORIES, CONTRIBUTION_SUBCATEGORIES,
    VALID_TRANSACTION_TYPES
)


class ProfileTab:
    """Tab for managing user profile and preferences"""

    def __init__(self, notebook: ttk.Notebook, data_manager, refresh_callback: Callable):
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Your Profile")

        # Variables for user info
        self.name_var = tk.StringVar()
        self.birthday_var = tk.StringVar()
        self.age_var = tk.StringVar(value="--")
        self.state_var = tk.StringVar(value="")
        self.retirement_age_var = tk.StringVar(value="65")
        self.monthly_withdrawal_var = tk.StringVar(value="4000")
        self.annual_withdrawal_var = tk.StringVar(value="48000")

        # US States list
        self.us_states = [
            "", "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado",
            "Connecticut", "Delaware", "Florida", "Georgia", "Hawaii", "Idaho",
            "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana",
            "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota",
            "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
            "New Hampshire", "New Jersey", "New Mexico", "New York",
            "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon",
            "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota",
            "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
            "West Virginia", "Wisconsin", "Wyoming", "District of Columbia"
        ]

        # Category management variables
        self.selected_type_var = tk.StringVar(value="Expense")
        self.selected_category_var = tk.StringVar()
        self.new_category_var = tk.StringVar()
        self.new_subcategory_var = tk.StringVar()

        # Create the layout
        self._create_layout()

        # Load existing profile data
        self.load_profile()

    def _create_layout(self):
        """Create the main layout with two columns"""
        # Create main container with two columns
        main_container = ttk.Frame(self.frame)
        main_container.pack(fill="both", expand=True, padx=10, pady=10)

        # Configure grid weights for two equal columns
        main_container.columnconfigure(0, weight=1)
        main_container.columnconfigure(1, weight=1)
        main_container.rowconfigure(0, weight=1)

        # Left column frame (with scrolling)
        left_frame = ttk.Frame(main_container)
        left_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5))

        # Create canvas with scrollbar for left column
        left_canvas = tk.Canvas(left_frame, highlightthickness=0)
        left_scrollbar = ttk.Scrollbar(left_frame, orient="vertical", command=left_canvas.yview)
        self.left_scrollable = ttk.Frame(left_canvas)

        self.left_scrollable.bind(
            "<Configure>",
            lambda e: left_canvas.configure(scrollregion=left_canvas.bbox("all"))
        )

        left_canvas.create_window((0, 0), window=self.left_scrollable, anchor="nw")
        left_canvas.configure(yscrollcommand=left_scrollbar.set)

        # Make left_scrollable expand to canvas width
        def _on_left_canvas_configure(event):
            left_canvas.itemconfig(left_canvas.find_all()[0], width=event.width)
        left_canvas.bind('<Configure>', _on_left_canvas_configure)

        left_canvas.pack(side="left", fill="both", expand=True)
        left_scrollbar.pack(side="right", fill="y")

        # Right column frame (with scrolling)
        right_frame = ttk.Frame(main_container)
        right_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0))

        # Create canvas with scrollbar for right column
        right_canvas = tk.Canvas(right_frame, highlightthickness=0)
        right_scrollbar = ttk.Scrollbar(right_frame, orient="vertical", command=right_canvas.yview)
        self.right_scrollable = ttk.Frame(right_canvas)

        self.right_scrollable.bind(
            "<Configure>",
            lambda e: right_canvas.configure(scrollregion=right_canvas.bbox("all"))
        )

        right_canvas.create_window((0, 0), window=self.right_scrollable, anchor="nw")
        right_canvas.configure(yscrollcommand=right_scrollbar.set)

        # Make right_scrollable expand to canvas width
        def _on_right_canvas_configure(event):
            right_canvas.itemconfig(right_canvas.find_all()[0], width=event.width)
        right_canvas.bind('<Configure>', _on_right_canvas_configure)

        right_canvas.pack(side="left", fill="both", expand=True)
        right_scrollbar.pack(side="right", fill="y")

        # Enable mousewheel scrolling for both columns
        def _on_mousewheel_left(event):
            left_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        def _on_mousewheel_right(event):
            right_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        # Bind mousewheel to the canvas that contains the mouse
        left_canvas.bind("<Enter>", lambda e: left_canvas.bind_all("<MouseWheel>", _on_mousewheel_left))
        right_canvas.bind("<Enter>", lambda e: right_canvas.bind_all("<MouseWheel>", _on_mousewheel_right))

        # Create sections in appropriate columns
        # Left column: Personal Info, Retirement Goals, Action Buttons
        self._create_user_info_section()
        self._create_retirement_section()
        self._create_action_buttons()

        # Right column: Category Management
        self._create_category_section()

    def _create_user_info_section(self):
        """Create the user information section"""
        frame = ttk.LabelFrame(self.left_scrollable, text="Personal Information", padding=15)
        frame.pack(fill="x", padx=5, pady=5)

        # Name
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Name:", width=12).pack(side="left")
        ttk.Entry(row, textvariable=self.name_var, width=25).pack(side="left", padx=5, fill="x", expand=True)

        # Birthday
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Birthday:", width=12).pack(side="left")
        birthday_entry = ttk.Entry(row, textvariable=self.birthday_var, width=12)
        birthday_entry.pack(side="left", padx=5)
        ttk.Label(row, text="(YYYY-MM-DD)", foreground="gray", font=("TkDefaultFont", 8)).pack(side="left")

        # Bind birthday entry to calculate age
        self.birthday_var.trace_add("write", self._calculate_age)

        # Age (calculated, read-only)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Current Age:", width=12).pack(side="left")
        age_label = ttk.Label(row, textvariable=self.age_var, font=("TkDefaultFont", 10, "bold"))
        age_label.pack(side="left", padx=5)
        ttk.Label(row, text="years", foreground="gray").pack(side="left")

        # State
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="State:", width=12).pack(side="left")
        state_combo = ttk.Combobox(
            row,
            textvariable=self.state_var,
            values=self.us_states,
            state="readonly",
            width=20
        )
        state_combo.pack(side="left", padx=5)
        ttk.Label(row, text="(for tax calculations)", foreground="gray", font=("TkDefaultFont", 8)).pack(side="left")

    def _create_retirement_section(self):
        """Create the retirement goals section"""
        frame = ttk.LabelFrame(self.left_scrollable, text="Retirement Goals", padding=15)
        frame.pack(fill="x", padx=5, pady=5)

        # Retirement Age
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Target Retirement Age:", width=22).pack(side="left")
        retirement_spin = ttk.Spinbox(
            row,
            textvariable=self.retirement_age_var,
            from_=50, to=80,
            width=8
        )
        retirement_spin.pack(side="left", padx=5)

        # Years until retirement (calculated) - on its own row
        self.years_until_retirement_var = tk.StringVar(value="--")
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Years until retirement:", width=22).pack(side="left")
        ttk.Label(row, textvariable=self.years_until_retirement_var, font=("TkDefaultFont", 10, "bold")).pack(side="left")

        # Monthly Withdrawal Goal
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Monthly Withdrawal Goal:", width=22).pack(side="left")
        ttk.Entry(row, textvariable=self.monthly_withdrawal_var, width=10).pack(side="left", padx=5)
        ttk.Label(row, text="$", foreground="gray").pack(side="left")

        # Bind to calculate annual
        self.monthly_withdrawal_var.trace_add("write", self._calculate_annual_withdrawal)

        # Annual Withdrawal (calculated)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Annual Withdrawal:", width=22).pack(side="left")
        ttk.Label(row, textvariable=self.annual_withdrawal_var, font=("TkDefaultFont", 10, "bold")).pack(side="left", padx=5)

        # 4% Rule Calculator
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(10, 5))
        ttk.Label(row, text="Required Nest Egg (4% Rule):", width=22).pack(side="left")
        self.nest_egg_var = tk.StringVar(value="--")
        ttk.Label(row, textvariable=self.nest_egg_var, font=("TkDefaultFont", 10, "bold"), foreground="#2E8B57").pack(side="left", padx=5)

        # Bind retirement age to update years until retirement
        self.retirement_age_var.trace_add("write", self._update_retirement_calculations)

    def _create_category_section(self):
        """Create the category management section"""
        frame = ttk.LabelFrame(self.right_scrollable, text="Category Management", padding=15)
        frame.pack(fill="both", expand=True, padx=5, pady=5)

        # Type selector
        type_frame = ttk.Frame(frame)
        type_frame.pack(fill="x", pady=5)
        ttk.Label(type_frame, text="Transaction Type:").pack(side="left")
        type_combo = ttk.Combobox(
            type_frame,
            textvariable=self.selected_type_var,
            values=VALID_TRANSACTION_TYPES,
            state="readonly",
            width=12
        )
        type_combo.pack(side="left", padx=5)
        type_combo.bind("<<ComboboxSelected>>", self._on_type_selected)

        # Create paned window for categories and subcategories
        paned = ttk.PanedWindow(frame, orient="horizontal")
        paned.pack(fill="both", expand=True, pady=10)

        # Categories list
        cat_frame = ttk.LabelFrame(paned, text="Categories", padding=10)
        paned.add(cat_frame, weight=1)

        self.category_listbox = tk.Listbox(cat_frame, height=10, exportselection=False)
        self.category_listbox.pack(fill="both", expand=True)
        self.category_listbox.bind("<<ListboxSelect>>", self._on_category_selected)

        # Add category controls
        cat_add_frame = ttk.Frame(cat_frame)
        cat_add_frame.pack(fill="x", pady=(10, 0))
        self.new_category_entry = ttk.Entry(cat_add_frame, textvariable=self.new_category_var, width=15)
        self.new_category_entry.pack(side="left", padx=(0, 5))

        # Budget period selector (only shown for Expense type)
        self.budget_period_var = tk.StringVar(value="monthly")
        self.budget_period_frame = ttk.Frame(cat_add_frame)
        self.budget_period_frame.pack(side="left", padx=(0, 5))
        ttk.Label(self.budget_period_frame, text="Budget:").pack(side="left")
        self.budget_period_combo = ttk.Combobox(
            self.budget_period_frame,
            textvariable=self.budget_period_var,
            values=["monthly", "annual"],
            state="readonly",
            width=8
        )
        self.budget_period_combo.pack(side="left", padx=2)

        ttk.Button(cat_add_frame, text="Add Category", command=self._add_category, bootstyle="success-outline").pack(side="left")

        # Subcategories list
        subcat_frame = ttk.LabelFrame(paned, text="Subcategories", padding=10)
        paned.add(subcat_frame, weight=1)

        self.subcategory_listbox = tk.Listbox(subcat_frame, height=10, exportselection=False)
        self.subcategory_listbox.pack(fill="both", expand=True)

        # Add subcategory controls
        subcat_add_frame = ttk.Frame(subcat_frame)
        subcat_add_frame.pack(fill="x", pady=(10, 0))
        self.new_subcategory_entry = ttk.Entry(subcat_add_frame, textvariable=self.new_subcategory_var, width=20)
        self.new_subcategory_entry.pack(side="left", padx=(0, 5))
        ttk.Button(subcat_add_frame, text="Add Subcategory", command=self._add_subcategory, bootstyle="success-outline").pack(side="left")

        # Delete buttons
        delete_frame = ttk.Frame(frame)
        delete_frame.pack(fill="x", pady=(10, 0))
        ttk.Button(delete_frame, text="Delete Selected Category", command=self._delete_category, bootstyle="danger-outline").pack(side="left", padx=5)
        ttk.Button(delete_frame, text="Delete Selected Subcategory", command=self._delete_subcategory, bootstyle="danger-outline").pack(side="left", padx=5)

        # Info label
        info_label = ttk.Label(
            frame,
            text="Note: Default categories cannot be deleted. Custom categories marked with * | (M)=Monthly budget, (A)=Annual budget",
            foreground="gray",
            font=("TkDefaultFont", 9)
        )
        info_label.pack(pady=(10, 0))

        # Load initial categories
        self._load_categories()

    def _create_action_buttons(self):
        """Create save/reset buttons"""
        button_frame = ttk.Frame(self.left_scrollable)
        button_frame.pack(fill="x", padx=5, pady=15)

        ttk.Button(
            button_frame,
            text="Save Profile",
            command=self._save_profile,
            bootstyle="success",
            width=15
        ).pack(side="left", padx=5)

        ttk.Button(
            button_frame,
            text="Reset to Defaults",
            command=self._reset_categories,
            bootstyle="warning-outline",
            width=15
        ).pack(side="left", padx=5)

    def _calculate_age(self, *args):
        """Calculate age from birthday in years, months, and days"""
        try:
            birthday_str = self.birthday_var.get()
            if len(birthday_str) == 10:  # YYYY-MM-DD format
                birthday = datetime.strptime(birthday_str, "%Y-%m-%d").date()
                today = date.today()

                # Calculate years, months, days
                years = today.year - birthday.year
                months = today.month - birthday.month
                days = today.day - birthday.day

                # Adjust for negative days
                if days < 0:
                    months -= 1
                    # Get days in previous month
                    prev_month = today.month - 1 if today.month > 1 else 12
                    prev_year = today.year if today.month > 1 else today.year - 1
                    days_in_prev_month = (date(prev_year, prev_month + 1, 1) - date(prev_year, prev_month, 1)).days if prev_month < 12 else 31
                    days += days_in_prev_month

                # Adjust for negative months
                if months < 0:
                    years -= 1
                    months += 12

                # Store just years for calculations
                self._current_age_years = years
                self._birthday = birthday

                # Format display string
                parts = []
                if years > 0:
                    parts.append(f"{years} yr{'s' if years != 1 else ''}")
                if months > 0:
                    parts.append(f"{months} mo")
                if days > 0 or (years == 0 and months == 0):
                    parts.append(f"{days} day{'s' if days != 1 else ''}")

                self.age_var.set(", ".join(parts))
                self._update_retirement_calculations()
        except ValueError:
            self.age_var.set("--")
            self._current_age_years = None
            self._birthday = None

    def _calculate_annual_withdrawal(self, *args):
        """Calculate annual withdrawal from monthly"""
        try:
            monthly = float(self.monthly_withdrawal_var.get().replace(",", ""))
            annual = monthly * 12
            self.annual_withdrawal_var.set(f"${annual:,.0f}")
            self._update_nest_egg()
        except ValueError:
            self.annual_withdrawal_var.set("--")

    def _update_nest_egg(self):
        """Calculate required nest egg using 4% rule"""
        try:
            monthly = float(self.monthly_withdrawal_var.get().replace(",", ""))
            annual = monthly * 12
            nest_egg = annual / 0.04  # 4% rule
            self.nest_egg_var.set(f"${nest_egg:,.0f}")
        except ValueError:
            self.nest_egg_var.set("--")

    def _update_retirement_calculations(self, *args):
        """Update time until retirement in years, months, and days"""
        try:
            retirement_age = int(self.retirement_age_var.get())

            # Use stored birthday to calculate exact retirement date
            if hasattr(self, '_birthday') and self._birthday:
                birthday = self._birthday
                today = date.today()

                # Calculate retirement date (birthday + retirement_age years)
                retirement_date = date(birthday.year + retirement_age, birthday.month, birthday.day)

                if retirement_date <= today:
                    self.years_until_retirement_var.set("Already retired!")
                    return

                # Calculate difference
                years = retirement_date.year - today.year
                months = retirement_date.month - today.month
                days = retirement_date.day - today.day

                # Adjust for negative days
                if days < 0:
                    months -= 1
                    prev_month = today.month - 1 if today.month > 1 else 12
                    prev_year = today.year if today.month > 1 else today.year - 1
                    days_in_prev_month = (date(prev_year, prev_month + 1, 1) - date(prev_year, prev_month, 1)).days if prev_month < 12 else 31
                    days += days_in_prev_month

                # Adjust for negative months
                if months < 0:
                    years -= 1
                    months += 12

                # Format display string
                parts = []
                if years > 0:
                    parts.append(f"{years} yr{'s' if years != 1 else ''}")
                if months > 0:
                    parts.append(f"{months} mo")
                if days > 0 or (years == 0 and months == 0):
                    parts.append(f"{days} day{'s' if days != 1 else ''}")

                self.years_until_retirement_var.set(", ".join(parts))
            else:
                # Fallback to simple calculation if no birthday
                if hasattr(self, '_current_age_years') and self._current_age_years is not None:
                    years = retirement_age - self._current_age_years
                    if years > 0:
                        self.years_until_retirement_var.set(f"{years} years")
                    elif years == 0:
                        self.years_until_retirement_var.set("This year!")
                    else:
                        self.years_until_retirement_var.set("Already retired!")
                else:
                    self.years_until_retirement_var.set("--")
        except (ValueError, Exception):
            self.years_until_retirement_var.set("--")

    def _on_type_selected(self, event=None):
        """Handle transaction type selection"""
        trans_type = self.selected_type_var.get()
        # Show budget period selector only for Expense categories
        if trans_type == "Expense":
            self.budget_period_frame.pack(side="left", padx=(0, 5))
        else:
            self.budget_period_frame.pack_forget()
        self._load_categories()

    def _load_categories(self):
        """Load categories for selected type"""
        self.category_listbox.delete(0, tk.END)
        self.subcategory_listbox.delete(0, tk.END)

        trans_type = self.selected_type_var.get()

        # Get default categories
        if trans_type == "Income":
            default_categories = INCOME_CATEGORIES
        elif trans_type == "Expense":
            default_categories = EXPENSE_CATEGORIES
        else:
            default_categories = CONTRIBUTION_CATEGORIES

        # Get custom categories from database (with budget period for expenses)
        if trans_type == "Expense":
            custom_categories_info = self.data_manager.get_custom_categories_with_budget_period(trans_type)
        else:
            custom_categories_info = [{'category': c, 'budget_period': 'monthly'}
                                      for c in self.data_manager.get_custom_categories(trans_type)]

        # Add default categories
        for cat in default_categories:
            self.category_listbox.insert(tk.END, cat)

        # Add custom categories with marker (and budget period for expenses)
        for item in custom_categories_info:
            cat = item['category']
            if cat not in default_categories:
                if trans_type == "Expense":
                    period_label = "(A)" if item['budget_period'] == 'annual' else "(M)"
                    self.category_listbox.insert(tk.END, f"* {cat} {period_label}")
                else:
                    self.category_listbox.insert(tk.END, f"* {cat}")

    def _on_category_selected(self, event=None):
        """Handle category selection - load subcategories"""
        selection = self.category_listbox.curselection()
        if not selection:
            return

        category = self.category_listbox.get(selection[0])
        # Remove custom marker and budget period suffix if present
        if category.startswith("* "):
            category = category[2:]
        # Remove budget period suffix like " (M)" or " (A)"
        if category.endswith(" (M)") or category.endswith(" (A)"):
            category = category[:-4]

        self.selected_category_var.set(category)
        self._load_subcategories(category)

    def _load_subcategories(self, category: str):
        """Load subcategories for selected category"""
        self.subcategory_listbox.delete(0, tk.END)

        trans_type = self.selected_type_var.get()

        # Get default subcategories
        if trans_type == "Income":
            default_subcategories = INCOME_SUBCATEGORIES.get(category, [])
        elif trans_type == "Expense":
            default_subcategories = EXPENSE_SUBCATEGORIES.get(category, [])
        else:
            default_subcategories = CONTRIBUTION_SUBCATEGORIES.get(category, [])

        # Get custom subcategories from database
        custom_subcategories = self.data_manager.get_custom_subcategories(trans_type, category)

        # Add default subcategories
        for subcat in default_subcategories:
            self.subcategory_listbox.insert(tk.END, subcat)

        # Add custom subcategories with marker
        for subcat in custom_subcategories:
            if subcat not in default_subcategories:
                self.subcategory_listbox.insert(tk.END, f"* {subcat}")

    def _add_category(self):
        """Add a new custom category"""
        new_category = self.new_category_var.get().strip()
        if not new_category:
            messagebox.showwarning("Input Required", "Please enter a category name.")
            return

        trans_type = self.selected_type_var.get()

        # Check if already exists
        if trans_type == "Income":
            default_cats = INCOME_CATEGORIES
        elif trans_type == "Expense":
            default_cats = EXPENSE_CATEGORIES
        else:
            default_cats = CONTRIBUTION_CATEGORIES

        existing_custom = self.data_manager.get_custom_categories(trans_type)

        if new_category in default_cats or new_category in existing_custom:
            messagebox.showwarning("Duplicate", f"Category '{new_category}' already exists.")
            return

        # Get budget period (only applicable for Expense categories)
        budget_period = 'monthly'
        if trans_type == "Expense":
            budget_period = self.budget_period_var.get()

        # Add to database
        self.data_manager.add_custom_category(trans_type, new_category, budget_period)

        # Refresh list
        self._load_categories()
        self.new_category_var.set("")

        period_msg = f" (budgeted {budget_period})" if trans_type == "Expense" else ""
        messagebox.showinfo("Success", f"Category '{new_category}'{period_msg} added successfully.")

    def _add_subcategory(self):
        """Add a new custom subcategory"""
        category = self.selected_category_var.get()
        if not category:
            messagebox.showwarning("Selection Required", "Please select a category first.")
            return

        new_subcategory = self.new_subcategory_var.get().strip()
        if not new_subcategory:
            messagebox.showwarning("Input Required", "Please enter a subcategory name.")
            return

        trans_type = self.selected_type_var.get()

        # Check if already exists
        if trans_type == "Income":
            default_subcats = INCOME_SUBCATEGORIES.get(category, [])
        elif trans_type == "Expense":
            default_subcats = EXPENSE_SUBCATEGORIES.get(category, [])
        else:
            default_subcats = CONTRIBUTION_SUBCATEGORIES.get(category, [])

        existing_custom = self.data_manager.get_custom_subcategories(trans_type, category)

        if new_subcategory in default_subcats or new_subcategory in existing_custom:
            messagebox.showwarning("Duplicate", f"Subcategory '{new_subcategory}' already exists.")
            return

        # Add to database
        self.data_manager.add_custom_subcategory(trans_type, category, new_subcategory)

        # Refresh list
        self._load_subcategories(category)
        self.new_subcategory_var.set("")

        messagebox.showinfo("Success", f"Subcategory '{new_subcategory}' added successfully.")

    def _delete_category(self):
        """Delete a custom category"""
        selection = self.category_listbox.curselection()
        if not selection:
            messagebox.showwarning("Selection Required", "Please select a category to delete.")
            return

        category = self.category_listbox.get(selection[0])

        # Check if it's a custom category
        if not category.startswith("* "):
            messagebox.showwarning("Cannot Delete", "Default categories cannot be deleted.")
            return

        category = category[2:]  # Remove marker
        # Remove budget period suffix like " (M)" or " (A)"
        if category.endswith(" (M)") or category.endswith(" (A)"):
            category = category[:-4]
        trans_type = self.selected_type_var.get()

        if messagebox.askyesno("Confirm Delete", f"Delete category '{category}' and all its subcategories?"):
            self.data_manager.delete_custom_category(trans_type, category)
            self._load_categories()
            self.subcategory_listbox.delete(0, tk.END)
            messagebox.showinfo("Deleted", f"Category '{category}' deleted.")

    def _delete_subcategory(self):
        """Delete a custom subcategory"""
        selection = self.subcategory_listbox.curselection()
        if not selection:
            messagebox.showwarning("Selection Required", "Please select a subcategory to delete.")
            return

        subcategory = self.subcategory_listbox.get(selection[0])

        # Check if it's a custom subcategory
        if not subcategory.startswith("* "):
            messagebox.showwarning("Cannot Delete", "Default subcategories cannot be deleted.")
            return

        subcategory = subcategory[2:]  # Remove marker
        category = self.selected_category_var.get()
        trans_type = self.selected_type_var.get()

        if messagebox.askyesno("Confirm Delete", f"Delete subcategory '{subcategory}'?"):
            self.data_manager.delete_custom_subcategory(trans_type, category, subcategory)
            self._load_subcategories(category)
            messagebox.showinfo("Deleted", f"Subcategory '{subcategory}' deleted.")

    def _reset_categories(self):
        """Reset categories to defaults (remove all custom)"""
        if messagebox.askyesno(
            "Confirm Reset",
            "This will remove all custom categories and subcategories. Continue?"
        ):
            self.data_manager.reset_custom_categories()
            self._load_categories()
            self.subcategory_listbox.delete(0, tk.END)
            messagebox.showinfo("Reset", "Categories reset to defaults.")

    def _save_profile(self):
        """Save profile data to database"""
        try:
            profile_data = {
                'name': self.name_var.get(),
                'birthday': self.birthday_var.get(),
                'state': self.state_var.get(),
                'retirement_age': self.retirement_age_var.get(),
                'monthly_withdrawal': self.monthly_withdrawal_var.get()
            }

            self.data_manager.save_user_profile(profile_data)
            messagebox.showinfo("Saved", "Profile saved successfully.")

            # Refresh other tabs if needed
            self.refresh_callback()

        except Exception as e:
            self.logger.error(f"Error saving profile: {e}")
            messagebox.showerror("Error", f"Failed to save profile: {e}")

    def load_profile(self):
        """Load profile data from database"""
        try:
            profile = self.data_manager.get_user_profile()

            if profile:
                self.name_var.set(profile.get('name', ''))
                self.birthday_var.set(profile.get('birthday', ''))
                self.state_var.set(profile.get('state', ''))
                self.retirement_age_var.set(profile.get('retirement_age', '65'))
                self.monthly_withdrawal_var.set(profile.get('monthly_withdrawal', '4000'))

            # Trigger calculations
            self._calculate_age()
            self._calculate_annual_withdrawal()

        except Exception as e:
            self.logger.error(f"Error loading profile: {e}")

    def update_display(self):
        """Refresh the display (called by dashboard refresh)"""
        self.load_profile()
        self._load_categories()
