"""
Budget Tracking Tab
Allows users to set budgets for categories and track spending against them
"""

import tkinter as tk
from tkinter import ttk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import pandas as pd
import numpy as np
from typing import Callable
from Logger import *
from utils import center_dialog, show_info, show_error

# Categories that only have annual budgets
ANNUAL_ONLY_CATEGORIES = ["Travel", "Healthcare", "Pet", "Education"]


class BudgetTab:
    def __init__(self, notebook, data_manager, refresh_callback: Callable):
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        # Main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Budget")

        # Period type (monthly or yearly)
        self.period_type_var = tk.StringVar(value="Monthly")
        self.period_var = tk.StringVar()

        # Track if we've done the initial budget check
        self._initial_budget_check_done = False


        # Create controls
        self._create_controls()

        # Create content area
        self._create_content()

        # Initialize
        self._update_period_selector()
        self.update_display()

        # Bind to tab change event to check for initial budget setup
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    def _create_controls(self):
        self.logger.debug("Entered")
        """Create control buttons and selectors"""
        # Top control frame for period type and action buttons
        top_control_frame = ttk.Frame(self.frame)
        top_control_frame.pack(fill='x', padx=10, pady=5)

        # Set budgets button on the left (larger)
        self.set_budget_button = ttk.Button(top_control_frame, text="Set Monthly Budget",
                  command=self._open_budget_dialog, width=20)
        self.set_budget_button.pack(side='left', padx=5)

        # Period type selector on the right as radio buttons
        period_frame = ttk.LabelFrame(top_control_frame, text="Budget Period", padding=5)
        period_frame.pack(side='right', padx=5)

        ttk.Radiobutton(period_frame, text="Monthly", variable=self.period_type_var,
                       value="Monthly", command=self._on_period_type_changed).pack(side='left', padx=10)
        ttk.Radiobutton(period_frame, text="Yearly", variable=self.period_type_var,
                       value="Yearly", command=self._on_period_type_changed).pack(side='left', padx=10)

        # Period selector frame (for month/year buttons)
        self.period_button_frame = ttk.Frame(self.frame)
        self.period_button_frame.pack(fill='x', padx=10, pady=5)

    def _create_content(self):
        self.logger.debug("Entered")
        """Create main content area"""
        # Create paned window for table and chart
        paned = ttk.PanedWindow(self.frame, orient='vertical')
        paned.pack(fill='both', expand=True, padx=10, pady=5)

        # Budget table frame
        table_frame = ttk.LabelFrame(paned, text="Budget vs Actual", padding=10)
        paned.add(table_frame, weight=1)

        # Create treeview
        columns = ('category', 'budget', 'spent', 'remaining', 'percentage', 'status')
        self.budget_tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=12)

        self.budget_tree.heading('category', text='Category')
        self.budget_tree.heading('budget', text='Budget')
        self.budget_tree.heading('spent', text='Spent')
        self.budget_tree.heading('remaining', text='Remaining')
        self.budget_tree.heading('percentage', text='% Used')
        self.budget_tree.heading('status', text='Status')

        self.budget_tree.column('category', width=150)
        self.budget_tree.column('budget', width=100, anchor='e')
        self.budget_tree.column('spent', width=100, anchor='e')
        self.budget_tree.column('remaining', width=100, anchor='e')
        self.budget_tree.column('percentage', width=80, anchor='center')
        self.budget_tree.column('status', width=100, anchor='center')

        # Scrollbar
        scrollbar = ttk.Scrollbar(table_frame, orient='vertical', command=self.budget_tree.yview)
        self.budget_tree.configure(yscrollcommand=scrollbar.set)

        self.budget_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Configure tags for color coding
        self.budget_tree.tag_configure('over_budget', background='#4a1a1a', foreground='#ff6b6b')
        self.budget_tree.tag_configure('warning', background='#4a3a1a', foreground='#ffd93d')
        self.budget_tree.tag_configure('on_track', background='#1a3a1a', foreground='#6bcf7f')

        # Chart frame
        chart_frame = ttk.LabelFrame(paned, text="Budget Usage Visualization", padding=10)
        paned.add(chart_frame, weight=1)

        # Create matplotlib figure
        self.fig, self.ax = plt.subplots(figsize=(12, 5))
        self.fig.patch.set_facecolor("#1e1e1e")
        self.ax.set_facecolor("#1e1e1e")

        self.canvas = FigureCanvasTkAgg(self.fig, chart_frame)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

    def _on_period_type_changed(self):
        self.logger.debug("Entered")
        """Handle period type change"""
        # Update the button text based on selected period type
        period_type = self.period_type_var.get()
        if period_type == "Monthly":
            self.set_budget_button.configure(text="Set Monthly Budget")
        else:
            self.set_budget_button.configure(text="Set Annual Budget")

        self._update_period_selector()
        self.update_display()

    def _update_period_selector(self):
        self.logger.debug("Entered")
        """Update period selector buttons based on period type"""
        # Clear existing buttons
        for widget in self.period_button_frame.winfo_children():
            widget.destroy()

        df = self.data_manager.get_transactions_df()

        if df.empty:
            ttk.Label(self.period_button_frame, text="No data available",
                     foreground='gray').pack(pady=10)
            return

        period_type = self.period_type_var.get()

        # Reset period buttons dictionary
        self.period_buttons = {}
        self.period_budget_status = {}  # Store budget status for each period

        # Get budgets for color coding
        monthly_budgets = self.data_manager.get_budgets('monthly')
        annual_budgets = self.data_manager.get_budgets('yearly')
        monthly_budget_dict = {b['category']: b['amount'] for b in monthly_budgets}
        annual_budget_dict = {b['category']: b['amount'] for b in annual_budgets}

        if period_type == 'Monthly':
            # Get all unique months
            months = df['date'].dt.to_period('M').unique()
            periods = sorted([str(m) for m in months], reverse=True)

            # Month name mapping
            month_names = {
                1: 'January', 2: 'February', 3: 'March', 4: 'April',
                5: 'May', 6: 'June', 7: 'July', 8: 'August',
                9: 'September', 10: 'October', 11: 'November', 12: 'December'
            }

            # Calculate budget status for each period
            for period_str in periods:
                status = self._calculate_period_budget_status(period_str, 'monthly',
                                                             monthly_budget_dict, annual_budget_dict, df)
                self.period_budget_status[period_str] = status

            # Group periods by year
            years_data = {}
            for period_str in periods:
                try:
                    year, month = period_str.split('-')
                    if year not in years_data:
                        years_data[year] = []
                    years_data[year].append((period_str, int(month)))
                except:
                    return
            # Sort years in reverse order (most recent first)
            sorted_years = sorted(years_data.keys(), reverse=True)

            # Create a row for each year
            for year in sorted_years:
                # Year row frame
                year_row = ttk.Frame(self.period_button_frame)
                year_row.pack(fill='x', pady=2)

                # Year label
                ttk.Label(year_row, text=f"{year}:", font=('Arial', 10, 'bold')).pack(side='left', padx=(5, 10))

                # Sort months for this year (1-12)
                year_months = sorted(years_data[year], key=lambda x: x[1])

                # Create button for each month
                for period_str, month_num in year_months:
                    display_text = month_names[month_num]

                    btn = tk.Button(year_row, text=display_text, width=10,
                                   command=lambda p=period_str: self._select_period(p),
                                   relief='raised', borderwidth=2)

                    # Set color based on budget status
                    status = self.period_budget_status.get(period_str, 'on_track')
                    if status == 'over_budget':
                        btn.configure(bg='#8B0000', fg='white', activebackground='#A00000')
                    elif status == 'warning':
                        btn.configure(bg='#DAA520', fg='black', activebackground='#F0B520')
                    else:  # on_track
                        btn.configure(bg='#228B22', fg='white', activebackground='#32A032')

                    btn.pack(side='left', padx=2)

                    # Store button reference for styling
                    self.period_buttons[period_str] = btn

        else:  # Yearly
            # Get all unique years
            years = df['date'].dt.year.unique()
            periods = sorted([str(y) for y in years], reverse=True)

            # Calculate budget status for each year
            for period_str in periods:
                status = self._calculate_period_budget_status(period_str, 'yearly',
                                                             monthly_budget_dict, annual_budget_dict, df)
                self.period_budget_status[period_str] = status

            # Create container for year buttons (centered)
            button_container = ttk.Frame(self.period_button_frame)
            button_container.pack(expand=True, pady=10)

            # Create buttons for each year
            for period_str in periods:
                btn = tk.Button(button_container, text=period_str,
                               command=lambda p=period_str: self._select_period(p),
                               relief='raised', borderwidth=2,
                               font=('Arial', 12, 'bold'), width=8, height=1)

                # Set color based on budget status
                status = self.period_budget_status.get(period_str, 'on_track')
                if status == 'over_budget':
                    btn.configure(bg='#8B0000', fg='white', activebackground='#A00000')
                elif status == 'warning':
                    btn.configure(bg='#DAA520', fg='black', activebackground='#F0B520')
                else:  # on_track
                    btn.configure(bg='#228B22', fg='white', activebackground='#32A032')

                btn.pack(side='left', padx=5, pady=2)

                # Store button reference for styling
                self.period_buttons[period_str] = btn

        # Set initial period if not set
        if periods and not self.period_var.get():
            self.period_var.set(periods[0])
            self._highlight_selected_button()
        else:
            self._highlight_selected_button()

    def _calculate_period_budget_status(self, period, period_type, monthly_budget_dict, annual_budget_dict, df):
        self.logger.debug("Entered")
        """Calculate overall budget status for a period"""
        # Build effective budgets based on period type
        effective_budgets = []

        if period_type == 'monthly':
            for category in monthly_budget_dict.keys():
                if category not in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets.append({
                        'category': category,
                        'amount': monthly_budget_dict[category]
                    })
            for category in annual_budget_dict.keys():
                if category in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets.append({
                        'category': category,
                        'amount': annual_budget_dict[category] / 12
                    })
        else:  # yearly
            for category in monthly_budget_dict.keys():
                if category not in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets.append({
                        'category': category,
                        'amount': monthly_budget_dict[category] * 12
                    })
            for category in annual_budget_dict.keys():
                if category in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets.append({
                        'category': category,
                        'amount': annual_budget_dict[category]
                    })

        if not effective_budgets:
            return 'on_track'

        # Filter transactions by period
        if period_type == 'monthly':
            df_filtered = df[df['date'].dt.to_period('M') == pd.Period(period)]
        else:  # yearly
            year_str = period.split('-')[0] if '-' in period else period
            df_filtered = df[df['date'].dt.year == int(year_str)]

        # Filter expenses only
        df_expenses = df_filtered[df_filtered['type'] == 'Expense']
        spending = df_expenses.groupby('category')['amount'].sum().to_dict()

        # Calculate worst budget status
        worst_status = 'on_track'
        max_percentage = 0

        for budget in effective_budgets:
            category = budget['category']
            budget_amount = budget['amount']
            spent = spending.get(category, 0)

            if budget_amount > 0:
                percentage = (spent / budget_amount * 100)
                max_percentage = max(max_percentage, percentage)

                if percentage > 100:
                    worst_status = 'over_budget'
                elif percentage > 80 and worst_status != 'over_budget':
                    worst_status = 'warning'

        return worst_status

    def _select_period(self, period):
        self.logger.debug("Entered")
        """Handle period button click"""
        self.period_var.set(period)
        self._highlight_selected_button()
        self.update_display()

    def _highlight_selected_button(self):
        self.logger.debug("Entered")
        """Highlight the currently selected period button"""
        if not hasattr(self, 'period_buttons'):
            return

        selected_period = self.period_var.get()

        # Reset all buttons to their budget status colors
        for period, btn in self.period_buttons.items():
            status = self.period_budget_status.get(period, 'on_track')

            if status == 'over_budget':
                btn.configure(bg='#8B0000', fg='white', relief='raised', borderwidth=2)
            elif status == 'warning':
                btn.configure(bg='#DAA520', fg='black', relief='raised', borderwidth=2)
            else:  # on_track
                btn.configure(bg='#228B22', fg='white', relief='raised', borderwidth=2)

        # Highlight selected button with a border
        if selected_period in self.period_buttons:
            btn = self.period_buttons[selected_period]
            status = self.period_budget_status.get(selected_period, 'on_track')

            # Use sunken relief and thicker border for selected button
            if status == 'over_budget':
                btn.configure(relief='sunken', borderwidth=4, bg='#A00000')
            elif status == 'warning':
                btn.configure(relief='sunken', borderwidth=4, bg='#F0B520')
            else:  # on_track
                btn.configure(relief='sunken', borderwidth=4, bg='#32A032')

    def _on_tab_changed(self, event):
        self.logger.debug("Entered")
        """Handle notebook tab change - check for initial budget setup"""
        # Check if the budget tab is now selected
        try:
            selected_tab = self.notebook.select()
            tab_name = self.notebook.tab(selected_tab, "text")

            if tab_name == "Budget" and not self._initial_budget_check_done:
                self._initial_budget_check_done = True
                self._check_initial_budget_setup()
        except Exception:
            pass

    def _check_initial_budget_setup(self):
        self.logger.debug("Entered")
        """Check if budgets exist and prompt user to set them if not"""
        monthly_budgets = self.data_manager.get_budgets('monthly')
        annual_budgets = self.data_manager.get_budgets('yearly')

        # If no budgets are set, prompt the user with the annual budget dialog
        if not monthly_budgets and not annual_budgets:
            # Set to Yearly mode and open the budget dialog
            self.period_type_var.set("Yearly")
            self._on_period_type_changed()
            # Use after() to ensure the tab is fully displayed before showing dialog
            self.frame.after(100, self._open_budget_dialog)

    def _open_budget_dialog(self):
        self.logger.debug("Entered")
        """Open dialog to set budgets for categories"""
        dialog = tk.Toplevel(self.frame)
        dialog.title("Set Budgets")
        dialog.geometry("600x700")
        dialog.transient(self.frame)
        dialog.grab_set()
        center_dialog(dialog, self.frame)

        period_type = self.period_type_var.get()
        period_type_lower = period_type.lower()

        # Instructions
        ttk.Label(dialog, text="Set budget amounts for each category:",
                 font=('Arial', 11, 'bold')).pack(pady=10)

        ttk.Label(dialog, text=f"Budget Period: {period_type}",
                 font=('Arial', 10)).pack(pady=5)

        if period_type_lower == 'monthly':
            ttk.Label(dialog,
                     text="Note: Travel, Healthcare, Pet, and Education are annual-only budgets",
                     font=('Arial', 9, 'italic'), foreground='#ffd93d').pack(pady=5)
        else:  # yearly
            ttk.Label(dialog,
                     text="Note: Setting annual budgets will automatically set monthly budgets to 1/12 of the amount",
                     font=('Arial', 9, 'italic'), foreground='#6bcf7f').pack(pady=5)

        # Scrollable frame for budget entries
        canvas = tk.Canvas(dialog, bg='#1e1e1e')
        scrollbar = ttk.Scrollbar(dialog, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        # Get expense categories
        from constants import EXPENSE_CATEGORIES

        # Load existing budgets
        monthly_budgets = self.data_manager.get_budgets('monthly')
        annual_budgets = self.data_manager.get_budgets('yearly')
        monthly_budget_dict = {b['category']: b['amount'] for b in monthly_budgets}
        annual_budget_dict = {b['category']: b['amount'] for b in annual_budgets}

        # Create entry fields for each category
        entries = {}
        row_num = 0

        for category in EXPENSE_CATEGORIES:
            is_annual_only = category in ANNUAL_ONLY_CATEGORIES

            if period_type_lower == 'monthly' and is_annual_only:
                # For annual-only categories in monthly view, show them as disabled/info only
                ttk.Label(scrollable_frame, text=f"{category}:").grid(
                    row=row_num, column=0, sticky='e', padx=10, pady=5)

                ttk.Label(scrollable_frame, text="(Annual Only)",
                         foreground='#ffd93d').grid(
                    row=row_num, column=1, padx=10, pady=5)

            else:
                # Regular budget entry
                ttk.Label(scrollable_frame, text=f"{category}:").grid(
                    row=row_num, column=0, sticky='e', padx=10, pady=5)

                entry = ttk.Entry(scrollable_frame, width=20)
                entry.grid(row=row_num, column=1, padx=10, pady=5)

                # Pre-fill with existing budget if available
                if period_type_lower == 'monthly':
                    if category in monthly_budget_dict:
                        entry.insert(0, str(monthly_budget_dict[category]))
                else:  # yearly
                    if is_annual_only:
                        # For annual-only categories, use the yearly budget
                        if category in annual_budget_dict:
                            entry.insert(0, str(annual_budget_dict[category]))
                    else:
                        # For non-annual-only categories, show monthly × 12
                        if category in monthly_budget_dict:
                            annual_amount = monthly_budget_dict[category] * 12
                            entry.insert(0, str(annual_amount))

                entries[category] = entry

            row_num += 1

        canvas.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        scrollbar.pack(side="right", fill="y")

        # Save button
        def save_budgets():
            self.logger.debug("Entered")
            for category, entry in entries.items():
                amount_str = entry.get().strip()
                if amount_str:
                    try:
                        amount = float(amount_str)
                        is_annual_only = category in ANNUAL_ONLY_CATEGORIES

                        if period_type_lower == 'yearly' and not is_annual_only:
                            # For non-annual-only categories in yearly view,
                            # save to monthly budget as annual/12
                            monthly_amount = amount / 12
                            self.data_manager.set_budget(category, monthly_amount, 'monthly')
                        else:
                            # For monthly budgets or annual-only categories, save as-is
                            self.data_manager.set_budget(category, amount, period_type_lower)
                    except ValueError:
                        show_error(dialog, "Invalid Amount",
                                           f"Invalid amount for {category}: {amount_str}")
                        return

            show_info(dialog, "Success", "Budgets saved successfully!")
            dialog.destroy()
            self.update_display()

        ttk.Button(dialog, text="Save All Budgets", command=save_budgets).pack(pady=10)

    def update_display(self):
        self.logger.debug("Entered")
        """Update the budget display"""
        # Refresh period selector buttons to update colors based on new data/budgets
        self._update_period_selector()

        # Clear existing data
        for item in self.budget_tree.get_children():
            self.budget_tree.delete(item)

        period = self.period_var.get()
        if not period:
            self._show_empty_state()
            return

        period_type = self.period_type_var.get().lower()

        # Get both monthly and annual budgets
        monthly_budgets = self.data_manager.get_budgets('monthly')
        annual_budgets = self.data_manager.get_budgets('yearly')

        monthly_budget_dict = {b['category']: b['amount'] for b in monthly_budgets}
        annual_budget_dict = {b['category']: b['amount'] for b in annual_budgets}

        # Build the effective budget dict based on period type
        effective_budgets = []

        if period_type == 'monthly':
            # For monthly view:
            # - Use monthly budgets for non-annual-only categories
            # - Use annual budgets / 12 for annual-only categories
            for category in monthly_budget_dict.keys():
                if category not in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets.append({
                        'category': category,
                        'amount': monthly_budget_dict[category]
                    })

            for category in annual_budget_dict.keys():
                if category in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets.append({
                        'category': category,
                        'amount': annual_budget_dict[category] / 12
                    })
        else:  # yearly
            # For yearly view:
            # - Use annual budgets for annual-only categories
            # - Use monthly budgets * 12 for non-annual-only categories
            for category in monthly_budget_dict.keys():
                if category not in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets.append({
                        'category': category,
                        'amount': monthly_budget_dict[category] * 12
                    })

            for category in annual_budget_dict.keys():
                if category in ANNUAL_ONLY_CATEGORIES:
                    effective_budgets.append({
                        'category': category,
                        'amount': annual_budget_dict[category]
                    })

        if not effective_budgets:
            self._show_empty_state("No budgets set. Click 'Set Budgets' to create budgets.")
            return

        # Get transactions for the period
        df = self.data_manager.get_transactions_df()
        if df.empty:
            self._show_empty_state("No transactions available")
            return

        # Filter by period
        if period_type == 'monthly':
            df_filtered = df[df['date'].dt.to_period('M') == pd.Period(period)]
        else:  # yearly
            # Extract year from period string (handle both "2024" and "2024-01" formats)
            year_str = period.split('-')[0] if '-' in period else period
            df_filtered = df[df['date'].dt.year == int(year_str)]

        # Filter expenses only
        df_expenses = df_filtered[df_filtered['type'] == 'Expense']

        # Calculate spending by category
        spending = df_expenses.groupby('category')['amount'].sum().to_dict()

        # Prepare data for visualization
        categories = []
        budget_amounts = []
        spent_amounts = []
        percentages = []

        # Populate table
        for budget in effective_budgets:
            category = budget['category']
            budget_amount = budget['amount']
            spent = spending.get(category, 0)
            remaining = budget_amount - spent
            percentage = (spent / budget_amount * 100) if budget_amount > 0 else 0

            # Skip annual-only categories in monthly table view
            if period_type == 'monthly' and category in ANNUAL_ONLY_CATEGORIES:
                continue

            # Determine status and tag
            if percentage > 100:
                status = "Over Budget"
                tag = 'over_budget'
            elif percentage > 80:
                status = "Warning"
                tag = 'warning'
            else:
                status = "On Track"
                tag = 'on_track'

            self.budget_tree.insert('', 'end', values=(
                category,
                f"${budget_amount:,.2f}",
                f"${spent:,.2f}",
                f"${remaining:,.2f}",
                f"{percentage:.1f}%",
                status
            ), tags=(tag,))

            # Store for chart - exclude annual-only categories in monthly view
            if period_type == 'monthly' and category in ANNUAL_ONLY_CATEGORIES:
                continue  # Skip annual-only categories in monthly chart

            categories.append(category)
            budget_amounts.append(budget_amount)
            spent_amounts.append(spent)
            percentages.append(min(percentage, 150))  # Cap at 150% for display

        # Update chart
        self._update_chart(categories, budget_amounts, spent_amounts, percentages)

    def _update_chart(self, categories, budgets, spent, percentages):
        self.logger.debug("Entered")
        """Update the budget visualization chart"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")

        if not categories:
            self._show_empty_state()
            return

        x = np.arange(len(categories))
        width = 0.35

        # Create bars
        bars1 = self.ax.bar(x - width/2, budgets, width, label='Budget',
                           color='#4a90e2', alpha=0.8, edgecolor='white', linewidth=1)
        bars2 = self.ax.bar(x + width/2, spent, width, label='Spent',
                           edgecolor='white', linewidth=1)

        # Color spent bars based on percentage
        for i, (bar, pct) in enumerate(zip(bars2, percentages)):
            if pct > 100:
                bar.set_color('#ff6b6b')  # Red for over budget
            elif pct > 80:
                bar.set_color('#ffd93d')  # Yellow for warning
            else:
                bar.set_color('#6bcf7f')  # Green for on track

        # Formatting
        self.ax.set_xlabel('Category', fontsize=11, color='wheat', fontweight='bold')
        self.ax.set_ylabel('Amount ($)', fontsize=11, color='wheat', fontweight='bold')

        period_type = self.period_type_var.get()
        period = self.period_var.get()
        self.ax.set_title(f'{period_type} Budget vs Actual - {period}',
                         fontsize=13, fontweight='bold', color='wheat', pad=15)

        self.ax.set_xticks(x)
        self.ax.set_xticklabels(categories, rotation=45, ha='right', fontsize=9, color='wheat')
        self.ax.tick_params(colors='wheat')

        self.ax.legend(facecolor='#2e2e2e', edgecolor='wheat', labelcolor='wheat')
        self.ax.grid(True, alpha=0.3, color='gray', axis='y')

        # Style spines
        for spine in self.ax.spines.values():
            spine.set_color('wheat')
            spine.set_linewidth(0.5)

        self.fig.tight_layout()
        self.canvas.draw()

    def _show_empty_state(self, message="No data available"):
        self.logger.debug("Entered")
        """Show empty state message"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")
        self.ax.text(0.5, 0.5, message, ha='center', va='center',
                    color='wheat', fontsize=12, transform=self.ax.transAxes)
        self.ax.set_xticks([])
        self.ax.set_yticks([])
        for spine in self.ax.spines.values():
            spine.set_color('wheat')
        self.canvas.draw()
