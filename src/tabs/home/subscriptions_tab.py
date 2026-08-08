"""
Subscriptions Tab
Manages recurring bills and subscriptions with auto-generation of transactions.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from ttkbootstrap.widgets import DateEntry
import ttkbootstrap as tb
from typing import Callable
from datetime import datetime
from Logger import Logger
from constants import (
    VALID_TRANSACTION_TYPES,
    INCOME_CATEGORIES, EXPENSE_CATEGORIES, CONTRIBUTION_CATEGORIES,
    INCOME_SUBCATEGORIES, EXPENSE_SUBCATEGORIES, CONTRIBUTION_SUBCATEGORIES,
    SUBSCRIPTION_FREQUENCIES
)
from scaling import FontSizes, get_scaled_font
from utils import bind_date_autoformat


class SubscriptionsTab:
    """Tab for managing recurring bills and subscriptions"""

    def __init__(self, notebook: ttk.Notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Subscriptions")

        # Create layout
        self._create_layout()

        # Initial load
        self._load_subscriptions()
        self.initialized = True

    def _create_layout(self):
        """Create the main layout"""
        # Main container
        main_container = ttk.Frame(self.frame)
        main_container.pack(fill="both", expand=True, padx=10, pady=10)

        # Title and buttons row
        header_frame = ttk.Frame(main_container)
        header_frame.pack(fill="x", pady=(0, 10))

        ttk.Label(
            header_frame,
            text="Subscriptions & Recurring Bills",
            font=get_scaled_font("Segoe UI", FontSizes.TITLE, "bold")
        ).pack(side="left")

        # Action buttons on the right
        btn_frame = ttk.Frame(header_frame)
        btn_frame.pack(side="right")

        tb.Button(
            btn_frame,
            text="Generate Due",
            command=self._generate_due_transactions,
            bootstyle="info"
        ).pack(side="left", padx=5)

        tb.Button(
            btn_frame,
            text="Add",
            command=self._add_subscription,
            bootstyle="success"
        ).pack(side="left", padx=5)

        tb.Button(
            btn_frame,
            text="Edit",
            command=self._edit_subscription,
            bootstyle="warning-outline"
        ).pack(side="left", padx=5)

        tb.Button(
            btn_frame,
            text="Delete",
            command=self._delete_subscription,
            bootstyle="danger-outline"
        ).pack(side="left", padx=5)

        # Instructions
        ttk.Label(
            main_container,
            text="Manage your recurring bills and subscriptions. Transactions are automatically generated when due.",
            foreground="gray",
            font=get_scaled_font("TkDefaultFont", FontSizes.SMALL)
        ).pack(anchor="w", pady=(0, 10))

        # Summary section - Monthly and Annual costs
        summary_frame = ttk.Frame(main_container)
        summary_frame.pack(fill="x", pady=(0, 10))

        # Monthly cost
        monthly_frame = ttk.Frame(summary_frame)
        monthly_frame.pack(side="left", padx=(0, 30))
        ttk.Label(monthly_frame, text="Monthly Cost:", font=get_scaled_font("Segoe UI", FontSizes.NORMAL)).pack(side="left")
        self.monthly_cost_label = ttk.Label(monthly_frame, text="$0.00", font=get_scaled_font("Segoe UI", FontSizes.NORMAL, "bold"), foreground="#FF6B6B")
        self.monthly_cost_label.pack(side="left", padx=(5, 0))

        # Annual cost
        annual_frame = ttk.Frame(summary_frame)
        annual_frame.pack(side="left", padx=(0, 30))
        ttk.Label(annual_frame, text="Annual Cost:", font=get_scaled_font("Segoe UI", FontSizes.NORMAL)).pack(side="left")
        self.annual_cost_label = ttk.Label(annual_frame, text="$0.00", font=get_scaled_font("Segoe UI", FontSizes.NORMAL, "bold"), foreground="#FF6B6B")
        self.annual_cost_label.pack(side="left", padx=(5, 0))

        # Active count
        count_frame = ttk.Frame(summary_frame)
        count_frame.pack(side="left")
        ttk.Label(count_frame, text="Active:", font=get_scaled_font("Segoe UI", FontSizes.NORMAL)).pack(side="left")
        self.active_count_label = ttk.Label(count_frame, text="0", font=get_scaled_font("Segoe UI", FontSizes.NORMAL, "bold"), foreground="#6bcf7f")
        self.active_count_label.pack(side="left", padx=(5, 0))

        # Main content area
        content_frame = ttk.Frame(main_container)
        content_frame.pack(fill="both", expand=True)

        # Subscriptions list
        self._create_subscriptions_list(content_frame)

        # Details panel
        self._create_details_panel(content_frame)

    def _create_subscriptions_list(self, parent):
        """Create the subscriptions treeview"""
        list_frame = ttk.LabelFrame(parent, text="Active Subscriptions")
        list_frame.pack(fill="both", expand=True, pady=(0, 10))

        # Treeview with columns
        columns = ('description', 'amount', 'annual_cost', 'frequency', 'category', 'next_due', 'status')
        self.subscriptions_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=12)

        # Configure columns
        self.subscriptions_tree.heading('description', text='Description')
        self.subscriptions_tree.heading('amount', text='Amount')
        self.subscriptions_tree.heading('annual_cost', text='Annual Cost')
        self.subscriptions_tree.heading('frequency', text='Frequency')
        self.subscriptions_tree.heading('category', text='Category')
        self.subscriptions_tree.heading('next_due', text='Next Due')
        self.subscriptions_tree.heading('status', text='Status')

        self.subscriptions_tree.column('description', width=180)
        self.subscriptions_tree.column('amount', width=80, anchor='e')
        self.subscriptions_tree.column('annual_cost', width=90, anchor='e')
        self.subscriptions_tree.column('frequency', width=90, anchor='center')
        self.subscriptions_tree.column('category', width=100)
        self.subscriptions_tree.column('next_due', width=90, anchor='center')
        self.subscriptions_tree.column('status', width=70, anchor='center')

        # Scrollbar
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.subscriptions_tree.yview)
        self.subscriptions_tree.configure(yscrollcommand=scrollbar.set)

        self.subscriptions_tree.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        scrollbar.pack(side="right", fill="y", pady=5)

        # Bind selection event
        self.subscriptions_tree.bind("<<TreeviewSelect>>", self._on_subscription_selected)

        # Configure row tags for styling
        self.subscriptions_tree.tag_configure('active', foreground='#2E8B57')
        self.subscriptions_tree.tag_configure('paused', foreground='#888888')
        self.subscriptions_tree.tag_configure('due', foreground='#FF6B6B')

    def _create_details_panel(self, parent):
        """Create the details panel for selected subscription"""
        details_frame = ttk.LabelFrame(parent, text="Subscription Details")
        details_frame.pack(fill="x", pady=(0, 10))

        # Details grid
        inner_frame = ttk.Frame(details_frame)
        inner_frame.pack(fill="x", padx=10, pady=10)

        # Row 1: Description and Type
        row1 = ttk.Frame(inner_frame)
        row1.pack(fill="x", pady=2)

        ttk.Label(row1, text="Description:", width=12, anchor='e').pack(side='left')
        self.detail_description = ttk.Label(row1, text="-", font=get_scaled_font("Segoe UI", FontSizes.NORMAL, "bold"))
        self.detail_description.pack(side='left', padx=(5, 20))

        ttk.Label(row1, text="Type:", width=8, anchor='e').pack(side='left')
        self.detail_type = ttk.Label(row1, text="-")
        self.detail_type.pack(side='left', padx=5)

        # Row 2: Amount and Frequency
        row2 = ttk.Frame(inner_frame)
        row2.pack(fill="x", pady=2)

        ttk.Label(row2, text="Amount:", width=12, anchor='e').pack(side='left')
        self.detail_amount = ttk.Label(row2, text="-", foreground='#2E8B57')
        self.detail_amount.pack(side='left', padx=(5, 20))

        ttk.Label(row2, text="Frequency:", width=10, anchor='e').pack(side='left')
        self.detail_frequency = ttk.Label(row2, text="-")
        self.detail_frequency.pack(side='left', padx=5)

        # Row 3: Category and Subcategory
        row3 = ttk.Frame(inner_frame)
        row3.pack(fill="x", pady=2)

        ttk.Label(row3, text="Category:", width=12, anchor='e').pack(side='left')
        self.detail_category = ttk.Label(row3, text="-")
        self.detail_category.pack(side='left', padx=(5, 20))

        ttk.Label(row3, text="Subcategory:", width=10, anchor='e').pack(side='left')
        self.detail_subcategory = ttk.Label(row3, text="-")
        self.detail_subcategory.pack(side='left', padx=5)

        # Row 4: Start Date and Next Due
        row4 = ttk.Frame(inner_frame)
        row4.pack(fill="x", pady=2)

        ttk.Label(row4, text="Start Date:", width=12, anchor='e').pack(side='left')
        self.detail_start_date = ttk.Label(row4, text="-")
        self.detail_start_date.pack(side='left', padx=(5, 20))

        ttk.Label(row4, text="Next Due:", width=10, anchor='e').pack(side='left')
        self.detail_next_due = ttk.Label(row4, text="-", foreground='#FF6B6B')
        self.detail_next_due.pack(side='left', padx=5)

        # Row 5: Notes
        row5 = ttk.Frame(inner_frame)
        row5.pack(fill="x", pady=2)

        ttk.Label(row5, text="Notes:", width=12, anchor='e').pack(side='left')
        self.detail_notes = ttk.Label(row5, text="-", foreground='gray')
        self.detail_notes.pack(side='left', padx=5)

    def _calculate_subscription_costs(self, df):
        """Calculate monthly and annual subscription costs from active subscriptions"""
        # Frequency to monthly multiplier (how many times per month)
        freq_to_monthly = {
            'weekly': 52 / 12,      # ~4.33 times per month
            'biweekly': 26 / 12,    # ~2.17 times per month
            'monthly': 1,
            'bimonthly': 0.5,       # every 2 months
            'quarterly': 1 / 3,     # ~0.33 times per month
            'semiannual': 1 / 6,    # ~0.17 times per month
            'annual': 1 / 12        # ~0.083 times per month
        }

        monthly_total = 0.0
        active_count = 0

        for _, row in df.iterrows():
            # Only count active subscriptions
            if not row.get('is_active', 1):
                continue

            active_count += 1
            amount = float(row.get('amount', 0))
            frequency = row.get('frequency', 'monthly')
            multiplier = freq_to_monthly.get(frequency, 1)
            monthly_total += amount * multiplier

        annual_total = monthly_total * 12
        return monthly_total, annual_total, active_count

    def _update_cost_summary(self, df):
        """Update the cost summary labels"""
        monthly, annual, active = self._calculate_subscription_costs(df)
        self.monthly_cost_label.config(text=f"${monthly:,.2f}")
        self.annual_cost_label.config(text=f"${annual:,.2f}")
        self.active_count_label.config(text=str(active))

    def _load_subscriptions(self):
        """Load subscriptions into the treeview"""
        # Clear existing items
        for item in self.subscriptions_tree.get_children():
            self.subscriptions_tree.delete(item)

        # Get subscriptions (including inactive)
        df = self.data_manager.get_subscriptions_df(active_only=False)

        # Update cost summary
        if not df.empty:
            self._update_cost_summary(df)
        else:
            self.monthly_cost_label.config(text="$0.00")
            self.annual_cost_label.config(text="$0.00")
            self.active_count_label.config(text="0")
            return

        today = datetime.now().strftime('%Y-%m-%d')

        for _, row in df.iterrows():
            sub = row.to_dict()

            # Format display values
            amount_str = f"${sub['amount']:.2f}"

            # Calculate annual cost based on frequency
            frequency_multipliers = {
                'weekly': 52,
                'biweekly': 26,
                'monthly': 12,
                'bimonthly': 6,
                'quarterly': 4,
                'semiannual': 2,
                'annual': 1
            }
            multiplier = frequency_multipliers.get(sub['frequency'], 12)
            annual_cost = sub['amount'] * multiplier
            annual_cost_str = f"${annual_cost:,.2f}"

            # Get frequency display name
            freq_display = sub['frequency'].title()
            for display, value in SUBSCRIPTION_FREQUENCIES:
                if value == sub['frequency']:
                    freq_display = display
                    break

            # Calculate next due date
            next_due = self.data_manager.get_subscription_next_due_date(sub)
            next_due_str = next_due if next_due else "Ended"

            # Determine status
            if not sub['is_active']:
                status = "Paused"
                tag = 'paused'
            elif next_due and next_due <= today:
                status = "Due"
                tag = 'due'
            else:
                status = "Active"
                tag = 'active'

            # Insert into treeview
            self.subscriptions_tree.insert(
                '', 'end',
                iid=str(sub['id']),
                values=(
                    sub['description'],
                    amount_str,
                    annual_cost_str,
                    freq_display,
                    sub['category'],
                    next_due_str,
                    status
                ),
                tags=(tag,)
            )

    def _on_subscription_selected(self, event=None):
        """Handle subscription selection"""
        selection = self.subscriptions_tree.selection()
        if not selection:
            self._clear_details()
            return

        subscription_id = int(selection[0])
        sub = self.data_manager.get_subscription_by_id(subscription_id)

        if not sub:
            self._clear_details()
            return

        # Update details panel
        self.detail_description.config(text=sub['description'])
        self.detail_type.config(text=sub['type'])
        self.detail_amount.config(text=f"${sub['amount']:.2f}")

        # Get frequency display name
        freq_display = sub['frequency'].title()
        for display, value in SUBSCRIPTION_FREQUENCIES:
            if value == sub['frequency']:
                freq_display = display
                break
        self.detail_frequency.config(text=freq_display)

        self.detail_category.config(text=sub['category'])
        self.detail_subcategory.config(text=sub.get('subcategory') or "-")
        self.detail_start_date.config(text=sub['start_date'])

        next_due = self.data_manager.get_subscription_next_due_date(sub)
        self.detail_next_due.config(text=next_due if next_due else "Ended")

        self.detail_notes.config(text=sub.get('notes') or "-")

    def _clear_details(self):
        """Clear the details panel"""
        self.detail_description.config(text="-")
        self.detail_type.config(text="-")
        self.detail_amount.config(text="-")
        self.detail_frequency.config(text="-")
        self.detail_category.config(text="-")
        self.detail_subcategory.config(text="-")
        self.detail_start_date.config(text="-")
        self.detail_next_due.config(text="-")
        self.detail_notes.config(text="-")

    def _add_subscription(self):
        """Show dialog to add a new subscription"""
        self._show_subscription_dialog()

    def _edit_subscription(self):
        """Show dialog to edit selected subscription"""
        selection = self.subscriptions_tree.selection()
        if not selection:
            messagebox.showwarning("Selection Required", "Please select a subscription to edit.")
            return

        subscription_id = int(selection[0])
        sub = self.data_manager.get_subscription_by_id(subscription_id)
        if sub:
            self._show_subscription_dialog(subscription_data=sub)

    def _delete_subscription(self):
        """Delete selected subscription"""
        selection = self.subscriptions_tree.selection()
        if not selection:
            messagebox.showwarning("Selection Required", "Please select a subscription to delete.")
            return

        subscription_id = int(selection[0])
        sub = self.data_manager.get_subscription_by_id(subscription_id)

        if not sub:
            return

        if messagebox.askyesno(
            "Confirm Delete",
            f"Delete subscription '{sub['description']}'?\n\n"
            "Note: Previously generated transactions will NOT be deleted."
        ):
            if self.data_manager.delete_subscription(subscription_id):
                self._load_subscriptions()
                self._clear_details()
                self.refresh_callback()
                messagebox.showinfo("Deleted", "Subscription deleted successfully.")
            else:
                messagebox.showerror("Error", "Failed to delete subscription.")

    def _generate_due_transactions(self):
        """Generate all due transactions"""
        generated = self.data_manager.process_all_due_subscriptions()

        if generated:
            self._load_subscriptions()
            self.refresh_callback()
            messagebox.showinfo(
                "Transactions Generated",
                f"Generated {len(generated)} transaction(s) from due subscriptions."
            )
        else:
            messagebox.showinfo("No Due Transactions", "No subscriptions are currently due.")

    def _show_subscription_dialog(self, subscription_data=None):
        """Show dialog for adding/editing a subscription"""
        is_edit = subscription_data is not None

        dialog = tk.Toplevel(self.frame)
        dialog.title("Edit Subscription" if is_edit else "Add Subscription")
        dialog.transient(self.frame)
        dialog.grab_set()
        dialog.resizable(False, False)

        # Center dialog
        dialog.geometry("450x580")
        dialog.update_idletasks()
        x = self.frame.winfo_rootx() + (self.frame.winfo_width() - 450) // 2
        y = self.frame.winfo_rooty() + (self.frame.winfo_height() - 580) // 2
        dialog.geometry(f"+{x}+{y}")

        # Variables
        description_var = tk.StringVar(value=subscription_data.get('description', '') if is_edit else '')
        amount_var = tk.StringVar(value=str(subscription_data.get('amount', '')) if is_edit else '')
        type_var = tk.StringVar(value=subscription_data.get('type', 'Expense') if is_edit else 'Expense')
        category_var = tk.StringVar(value=subscription_data.get('category', '') if is_edit else '')
        subcategory_var = tk.StringVar(value=subscription_data.get('subcategory', '') if is_edit else '')
        frequency_var = tk.StringVar(value=subscription_data.get('frequency', 'monthly') if is_edit else 'monthly')
        is_active_var = tk.BooleanVar(value=bool(subscription_data.get('is_active', 1)) if is_edit else True)
        notes_var = tk.StringVar(value=subscription_data.get('notes', '') if is_edit else '')

        # Main container
        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill="both", expand=True)

        # Description
        row = ttk.Frame(main_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Description:", width=12, anchor='e').pack(side='left')
        ttk.Entry(row, textvariable=description_var, width=30).pack(side='left', padx=5)

        # Amount
        row = ttk.Frame(main_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Amount:", width=12, anchor='e').pack(side='left')
        ttk.Entry(row, textvariable=amount_var, width=15).pack(side='left', padx=5)

        # Type
        row = ttk.Frame(main_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Type:", width=12, anchor='e').pack(side='left')
        type_combo = ttk.Combobox(row, textvariable=type_var, values=VALID_TRANSACTION_TYPES, state="readonly", width=15)
        type_combo.pack(side='left', padx=5)

        # Category
        row = ttk.Frame(main_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Category:", width=12, anchor='e').pack(side='left')
        category_combo = ttk.Combobox(row, textvariable=category_var, state="readonly", width=20)
        category_combo.pack(side='left', padx=5)

        # Subcategory
        row = ttk.Frame(main_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Subcategory:", width=12, anchor='e').pack(side='left')
        subcategory_combo = ttk.Combobox(row, textvariable=subcategory_var, state="readonly", width=20)
        subcategory_combo.pack(side='left', padx=5)

        # Frequency
        row = ttk.Frame(main_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Frequency:", width=12, anchor='e').pack(side='left')
        freq_display_values = [f[0] for f in SUBSCRIPTION_FREQUENCIES]
        freq_combo = ttk.Combobox(row, values=freq_display_values, state="readonly", width=15)
        # Set initial frequency display
        for display, value in SUBSCRIPTION_FREQUENCIES:
            if value == frequency_var.get():
                freq_combo.set(display)
                break
        freq_combo.pack(side='left', padx=5)

        # Start Date
        row = ttk.Frame(main_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Start Date:", width=12, anchor='e').pack(side='left')
        start_date_entry = DateEntry(row, width=12)
        if is_edit and subscription_data.get('start_date'):
            try:
                start_dt = datetime.strptime(subscription_data['start_date'], '%Y-%m-%d')
                start_date_entry.entry.delete(0, 'end')
                start_date_entry.entry.insert(0, start_dt.strftime('%m/%d/%Y'))
            except Exception:
                pass
        start_date_entry.pack(side='left', padx=5)
        bind_date_autoformat(start_date_entry.entry)

        # End Date (optional)
        row = ttk.Frame(main_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="End Date:", width=12, anchor='e').pack(side='left')
        end_date_entry = DateEntry(row, width=12)
        end_date_entry.entry.delete(0, 'end')  # Clear default
        if is_edit and subscription_data.get('end_date'):
            try:
                end_dt = datetime.strptime(subscription_data['end_date'], '%Y-%m-%d')
                end_date_entry.entry.insert(0, end_dt.strftime('%m/%d/%Y'))
            except Exception:
                pass
        end_date_entry.pack(side='left', padx=5)
        bind_date_autoformat(end_date_entry.entry)
        ttk.Label(row, text="(optional)", foreground='gray').pack(side='left', padx=5)

        # Notes
        row = ttk.Frame(main_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Notes:", width=12, anchor='e').pack(side='left')
        ttk.Entry(row, textvariable=notes_var, width=30).pack(side='left', padx=5)

        # Active checkbox
        row = ttk.Frame(main_frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="", width=12).pack(side='left')
        ttk.Checkbutton(row, text="Active", variable=is_active_var).pack(side='left', padx=5)

        # Update category/subcategory based on type
        def update_categories(*args):
            trans_type = type_var.get()
            if trans_type == "Income":
                categories = INCOME_CATEGORIES
            elif trans_type == "Expense":
                categories = EXPENSE_CATEGORIES
            else:
                categories = CONTRIBUTION_CATEGORIES

            # Include custom categories
            custom_cats = self.data_manager.get_custom_categories(trans_type)
            all_cats = list(categories) + list(custom_cats)

            category_combo['values'] = all_cats
            if category_var.get() not in all_cats:
                category_var.set(all_cats[0] if all_cats else '')
            update_subcategories()

        def update_subcategories(*args):
            trans_type = type_var.get()
            category = category_var.get()

            if trans_type == "Income":
                subcats = INCOME_SUBCATEGORIES.get(category, [])
            elif trans_type == "Expense":
                subcats = EXPENSE_SUBCATEGORIES.get(category, [])
            else:
                subcats = CONTRIBUTION_SUBCATEGORIES.get(category, [])

            # Include custom subcategories
            custom_subcats = self.data_manager.get_custom_subcategories(trans_type, category)
            all_subcats = [''] + list(subcats) + list(custom_subcats)

            subcategory_combo['values'] = all_subcats
            if subcategory_var.get() not in all_subcats:
                subcategory_var.set('')

        type_var.trace('w', update_categories)
        category_var.trace('w', update_subcategories)

        # Initial population
        update_categories()

        # Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill="x", pady=(20, 0))

        def save_subscription():
            # Validate
            desc = description_var.get().strip()
            if not desc:
                messagebox.showwarning("Validation Error", "Description is required.")
                return

            try:
                amount = float(amount_var.get())
                if amount <= 0:
                    raise ValueError()
            except ValueError:
                messagebox.showwarning("Validation Error", "Please enter a valid positive amount.")
                return

            category = category_var.get()
            if not category:
                messagebox.showwarning("Validation Error", "Please select a category.")
                return

            # Get frequency value from display
            freq_display = freq_combo.get()
            frequency = 'monthly'  # default
            for display, value in SUBSCRIPTION_FREQUENCIES:
                if display == freq_display:
                    frequency = value
                    break

            # Parse dates
            try:
                start_date_str = start_date_entry.entry.get()
                if start_date_str:
                    start_dt = datetime.strptime(start_date_str, '%m/%d/%Y')
                    start_date = start_dt.strftime('%Y-%m-%d')
                else:
                    start_date = datetime.now().strftime('%Y-%m-%d')
            except Exception:
                start_date = datetime.now().strftime('%Y-%m-%d')

            end_date = None
            try:
                end_date_str = end_date_entry.entry.get()
                if end_date_str:
                    end_dt = datetime.strptime(end_date_str, '%m/%d/%Y')
                    end_date = end_dt.strftime('%Y-%m-%d')
            except Exception:
                pass

            subcategory = subcategory_var.get() or None
            notes = notes_var.get().strip() or None

            if is_edit:
                # Update existing
                success = self.data_manager.update_subscription(
                    subscription_data['id'],
                    description=desc,
                    amount=amount,
                    type=type_var.get(),
                    category=category,
                    subcategory=subcategory,
                    frequency=frequency,
                    start_date=start_date,
                    end_date=end_date,
                    is_active=1 if is_active_var.get() else 0,
                    notes=notes
                )
                if success:
                    dialog.destroy()
                    self._load_subscriptions()
                    self.refresh_callback()
                    messagebox.showinfo("Success", "Subscription updated.")
                else:
                    messagebox.showerror("Error", "Failed to update subscription.")
            else:
                # Add new
                sub_id = self.data_manager.add_subscription(
                    description=desc,
                    amount=amount,
                    type=type_var.get(),
                    category=category,
                    subcategory=subcategory,
                    frequency=frequency,
                    start_date=start_date,
                    end_date=end_date,
                    notes=notes
                )
                if sub_id:
                    dialog.destroy()
                    self._load_subscriptions()
                    self.refresh_callback()
                    messagebox.showinfo("Success", "Subscription added.")
                else:
                    messagebox.showerror("Error", "Failed to add subscription.")

        tb.Button(btn_frame, text="Save", command=save_subscription, bootstyle="success").pack(side="right", padx=5)
        tb.Button(btn_frame, text="Cancel", command=dialog.destroy, bootstyle="secondary-outline").pack(side="right", padx=5)

    def update_display(self):
        """Refresh the display"""
        self._load_subscriptions()
