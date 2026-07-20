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
from constants import *
from scaling import FontSizes, get_scaled_font, get_scaled_dimension, ScalingManager

# Categories that only have annual budgets
class BudgetTab:
    def __init__(self, notebook, data_manager, refresh_callback: Callable, skip_initial_refresh: bool = False):
        self.initialized = False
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
        if not skip_initial_refresh:
            self.update_display()

        # Bind to tab change event to check for initial budget setup
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.initialized = True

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
        # Summary section at top
        summary_frame = ttk.LabelFrame(self.frame, text="Budget Summary", padding=10)
        summary_frame.pack(fill='x', padx=10, pady=(5, 0))

        summary_grid = ttk.Frame(summary_frame)
        summary_grid.pack(fill='x')

        # Total Budget
        ttk.Label(summary_grid, text="Total Budget:", font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold')).grid(
            row=0, column=0, padx=10, pady=3, sticky='e')
        self.total_budget_label = ttk.Label(summary_grid, text="$0.00",
            font=get_scaled_font('Segoe UI', FontSizes.NORMAL), foreground='#4a90e2')
        self.total_budget_label.grid(row=0, column=1, padx=5, pady=3, sticky='w')

        # Total Spent
        ttk.Label(summary_grid, text="Total Spent:", font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold')).grid(
            row=0, column=2, padx=10, pady=3, sticky='e')
        self.total_spent_label = ttk.Label(summary_grid, text="$0.00",
            font=get_scaled_font('Segoe UI', FontSizes.NORMAL), foreground='#ff6b6b')
        self.total_spent_label.grid(row=0, column=3, padx=5, pady=3, sticky='w')

        # Remaining
        ttk.Label(summary_grid, text="Remaining:", font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold')).grid(
            row=0, column=4, padx=10, pady=3, sticky='e')
        self.total_remaining_label = ttk.Label(summary_grid, text="$0.00",
            font=get_scaled_font('Segoe UI', FontSizes.NORMAL), foreground='#6bcf7f')
        self.total_remaining_label.grid(row=0, column=5, padx=5, pady=3, sticky='w')

        # Period Income
        ttk.Label(summary_grid, text="Period Income:", font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold')).grid(
            row=0, column=6, padx=10, pady=3, sticky='e')
        self.period_income_label = ttk.Label(summary_grid, text="$0.00",
            font=get_scaled_font('Segoe UI', FontSizes.NORMAL), foreground='#87ceeb')
        self.period_income_label.grid(row=0, column=7, padx=5, pady=3, sticky='w')

        # Budget as % of Income
        ttk.Label(summary_grid, text="Budget % of Income:", font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'bold')).grid(
            row=0, column=8, padx=10, pady=3, sticky='e')
        self.budget_pct_income_label = ttk.Label(summary_grid, text="0%",
            font=get_scaled_font('Segoe UI', FontSizes.NORMAL), foreground='wheat')
        self.budget_pct_income_label.grid(row=0, column=9, padx=5, pady=3, sticky='w')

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

        # Tooltip annotation (hidden by default)
        self.tooltip_annot = self.ax.annotate(
            "", xy=(0, 0), xytext=(15, 15),
            textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", fc="#2e2e2e", ec="wheat", alpha=0.95),
            fontsize=10, color='wheat',
            zorder=100  # Ensure tooltip is on top
        )
        self.tooltip_annot.set_visible(False)

        # Store chart data for tooltip
        self.chart_categories = []
        self.chart_budgets = []
        self.chart_spent = []
        self.chart_percentages = []
        self.budget_bars = None
        self.spent_bars = None

        # Connect motion event for tooltip
        self.canvas.mpl_connect('motion_notify_event', self._on_chart_hover)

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
            month_names = MONTH_NAMES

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
                ttk.Label(year_row, text=f"{year}:", font=get_scaled_font('Arial', FontSizes.NORMAL, 'bold')).pack(side='left', padx=(5, 10))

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
                               font=get_scaled_font('Arial', FontSizes.LARGE, 'bold'), width=8, height=1)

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
        """Calculate overall budget status for a period using prorated logic for yearly"""
        from datetime import datetime

        # Get dynamic annual-only categories (default + custom)
        annual_only_cats = self.data_manager.get_annual_only_categories()

        # Build effective budgets based on period type
        effective_budgets = []

        if period_type == 'monthly':
            for category in monthly_budget_dict.keys():
                if category not in annual_only_cats:
                    effective_budgets.append({
                        'category': category,
                        'amount': monthly_budget_dict[category]
                    })
            for category in annual_budget_dict.keys():
                if category in annual_only_cats:
                    effective_budgets.append({
                        'category': category,
                        'amount': annual_budget_dict[category] / 12
                    })
        else:  # yearly
            for category in monthly_budget_dict.keys():
                if category not in annual_only_cats:
                    effective_budgets.append({
                        'category': category,
                        'amount': monthly_budget_dict[category] * 12
                    })
            for category in annual_budget_dict.keys():
                if category in annual_only_cats:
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

        # Calculate total budget and total spent
        total_budget = sum(b['amount'] for b in effective_budgets)
        total_spent = sum(spending.get(b['category'], 0) for b in effective_budgets)

        # For yearly, use prorated budget based on months elapsed
        if period_type == 'yearly':
            now = datetime.now()
            year_str = period.split('-')[0] if '-' in period else period
            # Only prorate for current year
            if int(year_str) == now.year:
                months_elapsed = now.month
                prorated_budget = total_budget * (months_elapsed / 12)
            else:
                # For past years, compare against full budget
                prorated_budget = total_budget
        else:
            prorated_budget = total_budget

        # Check if any individual category is over its prorated budget
        any_category_over = False
        for budget in effective_budgets:
            category = budget['category']
            budget_amount = budget['amount']
            spent = spending.get(category, 0)

            # Prorate category budget for yearly current year
            if period_type == 'yearly':
                year_str = period.split('-')[0] if '-' in period else period
                if int(year_str) == datetime.now().year:
                    category_prorated = budget_amount * (datetime.now().month / 12)
                else:
                    category_prorated = budget_amount
            else:
                category_prorated = budget_amount

            if category_prorated > 0 and spent > category_prorated:
                any_category_over = True
                break

        # Determine status based on prorated comparison:
        # Red (over_budget): Total spending exceeds prorated budget
        # Yellow (warning): One or more categories over prorated, but total is within
        # Green (on_track): All categories within prorated budget
        if prorated_budget > 0 and total_spent > prorated_budget:
            return 'over_budget'
        elif any_category_over:
            return 'warning'
        else:
            return 'on_track'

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
        import ttkbootstrap as tb

        dialog = tk.Toplevel(self.frame)
        dialog.withdraw()
        dialog.title("Set Budgets")
        dialog.transient(self.frame)
        dialog.configure(bg='#2b3e50')

        period_type = self.period_type_var.get()
        period_type_lower = period_type.lower()

        # Main container with padding
        main_container = ttk.Frame(dialog, padding=30)
        main_container.pack(fill='both', expand=True)

        # Header section - centered
        header_frame = ttk.Frame(main_container)
        header_frame.pack(fill='x', pady=(0, 20))

        # Title with icon
        title_text = f"📊  Set {period_type} Budgets"
        title_label = ttk.Label(header_frame, text=title_text,
                               font=get_scaled_font('Segoe UI', FontSizes.HEADER, 'bold'))
        title_label.pack(anchor='center')

        # Subtitle
        subtitle_label = ttk.Label(header_frame,
                                  text="Configure your spending limits for each category",
                                  font=get_scaled_font('Segoe UI', FontSizes.MEDIUM), foreground='#a8dadc')
        subtitle_label.pack(anchor='center', pady=(8, 0))

        # Info note with styled background
        note_frame = ttk.Frame(main_container)
        note_frame.pack(fill='x', pady=(0, 20))

        if period_type_lower == 'monthly':
            note_text = "ℹ️  Travel, Healthcare, Pet, and Education use annual-only budgets"
            note_color = '#ffd93d'
        else:
            note_text = "ℹ️  Annual budgets are divided by 12 for monthly tracking"
            note_color = '#6bcf7f'

        note_label = ttk.Label(note_frame, text=note_text,
                              font=get_scaled_font('Segoe UI', FontSizes.NORMAL), foreground=note_color)
        note_label.pack(anchor='center')

        # Separator
        ttk.Separator(main_container, orient='horizontal').pack(fill='x', pady=(0, 10))

        # Scrollable frame for budget entries
        canvas_frame = ttk.Frame(main_container)
        canvas_frame.pack(fill='both', expand=True)

        canvas = tk.Canvas(canvas_frame, bg='#2b3e50', highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        # Center the scrollable content
        canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="n")

        def on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)
        canvas.bind('<Configure>', on_canvas_configure)

        canvas.configure(yscrollcommand=scrollbar.set)

        # Enable mousewheel scrolling (targeted binding, not bind_all)
        def on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")

        def bind_mousewheel(event):
            canvas.bind("<MouseWheel>", on_mousewheel)

        def unbind_mousewheel(event):
            canvas.unbind("<MouseWheel>")

        # Bind mousewheel only when mouse enters canvas area
        canvas.bind("<Enter>", bind_mousewheel)
        canvas.bind("<Leave>", unbind_mousewheel)
        scrollable_frame.bind("<Enter>", bind_mousewheel)
        scrollable_frame.bind("<Leave>", unbind_mousewheel)

        # Get all expense categories (default + custom) with their budget periods
        all_categories = self.data_manager.get_all_expense_categories_for_budget()
        annual_only_categories = self.data_manager.get_annual_only_categories()

        # Load existing budgets
        monthly_budgets = self.data_manager.get_budgets('monthly')
        annual_budgets = self.data_manager.get_budgets('yearly')
        monthly_budget_dict = {b['category']: b['amount'] for b in monthly_budgets}
        annual_budget_dict = {b['category']: b['amount'] for b in annual_budgets}

        # Create entry fields for each category - centered layout
        entries = {}

        for cat_info in all_categories:
            category = cat_info['category']
            is_annual_only = category in annual_only_categories
            is_custom = cat_info.get('is_custom', False)

            # Row frame for each category - centered
            row_frame = ttk.Frame(scrollable_frame)
            row_frame.pack(fill='x', pady=5, padx=40)

            # Inner frame for centering content
            inner_frame = ttk.Frame(row_frame)
            inner_frame.pack(anchor='center')

            # Category label with custom indicator
            cat_display = f"* {category}" if is_custom else category

            if period_type_lower == 'monthly' and is_annual_only:
                # For annual-only categories in monthly view, show them as disabled/info only
                cat_label = ttk.Label(inner_frame, text=cat_display,
                                     font=get_scaled_font('Segoe UI', FontSizes.MEDIUM), width=18, anchor='e')
                cat_label.pack(side='left', padx=(0, 15))

                status_label = ttk.Label(inner_frame, text="(Annual Only)",
                                        font=get_scaled_font('Segoe UI', FontSizes.NORMAL, 'italic'),
                                        foreground='#ffd93d', width=20)
                status_label.pack(side='left')

            else:
                # Category label
                cat_label = ttk.Label(inner_frame, text=cat_display,
                                     font=get_scaled_font('Segoe UI', FontSizes.MEDIUM), width=18, anchor='e')
                cat_label.pack(side='left', padx=(0, 15))

                # Dollar sign prefix
                dollar_label = ttk.Label(inner_frame, text="$",
                                        font=get_scaled_font('Segoe UI', FontSizes.MEDIUM, 'bold'),
                                        foreground='#6bcf7f')
                dollar_label.pack(side='left', padx=(0, 5))

                # Entry field - larger and more prominent
                entry = ttk.Entry(inner_frame, width=15, font=get_scaled_font('Segoe UI', FontSizes.MEDIUM),
                                 justify='right')
                entry.pack(side='left')

                # Pre-fill with existing budget if available
                if period_type_lower == 'monthly':
                    if category in monthly_budget_dict:
                        entry.insert(0, f"{monthly_budget_dict[category]:,.0f}")
                else:  # yearly
                    if is_annual_only:
                        if category in annual_budget_dict:
                            entry.insert(0, f"{annual_budget_dict[category]:,.0f}")
                    else:
                        if category in monthly_budget_dict:
                            annual_amount = monthly_budget_dict[category] * 12
                            entry.insert(0, f"{annual_amount:,.0f}")

                entries[category] = entry

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Bottom separator
        ttk.Separator(main_container, orient='horizontal').pack(fill='x', pady=(15, 20))

        # Button frame - centered
        button_frame = ttk.Frame(main_container)
        button_frame.pack(fill='x')

        # Save button - prominent and centered
        def save_budgets():
            self.logger.debug("Entered")
            for category, entry in entries.items():
                amount_str = entry.get().strip().replace(',', '')
                if amount_str:
                    try:
                        amount = float(amount_str)
                        is_annual_only = category in annual_only_categories

                        if period_type_lower == 'yearly' and not is_annual_only:
                            monthly_amount = amount / 12
                            self.data_manager.set_budget(category, monthly_amount, 'monthly')
                        else:
                            self.data_manager.set_budget(category, amount, period_type_lower)
                    except ValueError:
                        show_error(dialog, "Invalid Amount",
                                           f"Invalid amount for {category}: {amount_str}")
                        return

            # Unbind mousewheel before closing
            canvas.unbind_all("<MouseWheel>")
            show_info(dialog, "Success", "Budgets saved successfully!")
            dialog.destroy()
            self.update_display()
            # Refresh all tabs to reflect budget changes
            self.refresh_callback()

        save_btn = tb.Button(button_frame, text="💾 Save Budget",
                            command=save_budgets, bootstyle="success",
                            width=25)
        save_btn.pack(anchor='center', pady=(0, 10))

        # Cancel button - secondary style
        def cancel_dialog():
            canvas.unbind_all("<MouseWheel>")
            dialog.destroy()

        cancel_btn = tb.Button(button_frame, text="Cancel",
                              command=cancel_dialog, bootstyle="secondary-outline-round",
                              width=15)
        cancel_btn.pack(anchor='center')

        center_dialog(dialog, self.frame)
        dialog.deiconify()
        dialog.grab_set()

    def update_display(self):
        self.logger.debug("Entered")
        """Update the budget display"""
        from datetime import datetime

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

        # Get dynamic annual-only categories (default + custom)
        annual_only_cats = self.data_manager.get_annual_only_categories()

        # Build the effective budget dict based on period type
        effective_budgets = []

        if period_type == 'monthly':
            # For monthly view:
            # - Use monthly budgets for non-annual-only categories
            # - Use annual budgets / 12 for annual-only categories
            for category in monthly_budget_dict.keys():
                if category not in annual_only_cats:
                    effective_budgets.append({
                        'category': category,
                        'amount': monthly_budget_dict[category]
                    })

            for category in annual_budget_dict.keys():
                if category in annual_only_cats:
                    effective_budgets.append({
                        'category': category,
                        'amount': annual_budget_dict[category] / 12
                    })
        else:  # yearly
            # For yearly view:
            # - Use annual budgets for annual-only categories
            # - Use monthly budgets * 12 for non-annual-only categories
            for category in monthly_budget_dict.keys():
                if category not in annual_only_cats:
                    effective_budgets.append({
                        'category': category,
                        'amount': monthly_budget_dict[category] * 12
                    })

            for category in annual_budget_dict.keys():
                if category in annual_only_cats:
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

        # Calculate proration factor for yearly current year
        prorate_factor = 1.0
        is_current_year = False
        if period_type == 'yearly':
            now = datetime.now()
            year_str = period.split('-')[0] if '-' in period else period
            if int(year_str) == now.year:
                is_current_year = True
                prorate_factor = now.month / 12

        # Update column header based on prorated view
        if is_current_year:
            self.budget_tree.heading('budget', text='Prorated / Annual')
            self.budget_tree.column('budget', width=140, anchor='e')
        else:
            self.budget_tree.heading('budget', text='Budget')
            self.budget_tree.column('budget', width=100, anchor='e')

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

            # Skip annual-only categories in monthly table view
            if period_type == 'monthly' and category in annual_only_cats:
                continue

            # For yearly current year, use prorated budget for status
            if period_type == 'yearly' and is_current_year:
                prorated_budget = budget_amount * prorate_factor
                remaining = prorated_budget - spent
                percentage = (spent / prorated_budget * 100) if prorated_budget > 0 else 0

                # Determine status based on prorated budget
                if percentage > 100:
                    status = "Over Pace"
                    tag = 'over_budget'
                elif percentage > 85:
                    status = "Warning"
                    tag = 'warning'
                else:
                    status = "On Track"
                    tag = 'on_track'

                # Show both prorated and full budget in display
                self.budget_tree.insert('', 'end', values=(
                    category,
                    f"${prorated_budget:,.0f} / ${budget_amount:,.0f}",
                    f"${spent:,.2f}",
                    f"${remaining:,.2f}",
                    f"{percentage:.1f}%",
                    status
                ), tags=(tag,))

                # Store prorated budget for chart
                categories.append(category)
                budget_amounts.append(prorated_budget)
                spent_amounts.append(spent)
                percentages.append(min(percentage, 150))
            else:
                remaining = budget_amount - spent
                percentage = (spent / budget_amount * 100) if budget_amount > 0 else 0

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
                if period_type == 'monthly' and category in annual_only_cats:
                    continue

                categories.append(category)
                budget_amounts.append(budget_amount)
                spent_amounts.append(spent)
                percentages.append(min(percentage, 150))  # Cap at 150% for display

        # Calculate and update summary values
        total_budget = sum(budget_amounts)
        total_spent = sum(spent_amounts)
        total_remaining = total_budget - total_spent

        # For yearly current year, also show full annual budget
        if period_type == 'yearly' and is_current_year:
            full_annual_budget = sum(b['amount'] for b in effective_budgets)
            self.total_budget_label.configure(text=f"${total_budget:,.0f} / ${full_annual_budget:,.0f}")
        else:
            self.total_budget_label.configure(text=f"${total_budget:,.2f}")

        # Get income for the period
        df_income = df_filtered[df_filtered['type'] == 'Income']
        period_income = df_income['amount'].sum() if not df_income.empty else 0

        # Calculate budget as percentage of income
        budget_pct_income = (total_budget / period_income * 100) if period_income > 0 else 0

        # Update summary labels
        self.total_spent_label.configure(text=f"${total_spent:,.2f}")
        self.total_remaining_label.configure(text=f"${total_remaining:,.2f}")

        # Color remaining based on positive/negative
        if total_remaining >= 0:
            self.total_remaining_label.configure(foreground='#6bcf7f')
        else:
            self.total_remaining_label.configure(foreground='#ff6b6b')

        self.period_income_label.configure(text=f"${period_income:,.2f}")
        self.budget_pct_income_label.configure(text=f"{budget_pct_income:.1f}%")

        # Update chart - pass prorated info for title
        self._update_chart(categories, budget_amounts, spent_amounts, percentages,
                          is_prorated=(period_type == 'yearly' and is_current_year))

    def _update_chart(self, categories, budgets, spent, percentages, is_prorated=False):
        self.logger.debug("Entered")
        """Update the budget visualization chart"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")

        # Store chart data for tooltip
        self.chart_categories = categories
        self.chart_budgets = budgets
        self.chart_spent = spent
        self.chart_percentages = percentages

        if not categories:
            self.budget_bars = None
            self.spent_bars = None
            self._show_empty_state()
            return

        x = np.arange(len(categories))
        width = 0.35

        # Create bars and store references
        self.budget_bars = self.ax.bar(x - width/2, budgets, width, label='Budget',
                           color='#4a90e2', alpha=0.8, edgecolor='white', linewidth=1)
        self.spent_bars = self.ax.bar(x + width/2, spent, width, label='Spent',
                           edgecolor='white', linewidth=1)

        # Color spent bars based on percentage
        for i, (bar, pct) in enumerate(zip(self.spent_bars, percentages)):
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
        title_suffix = " (Prorated YTD)" if is_prorated else ""
        self.ax.set_title(f'{period_type} Budget vs Actual - {period}{title_suffix}',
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

        # Recreate tooltip annotation after clearing axes
        self.tooltip_annot = self.ax.annotate(
            "", xy=(0, 0), xytext=(15, 15),
            textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", fc="#2e2e2e", ec="wheat", alpha=0.95),
            fontsize=10, color='wheat',
            zorder=100
        )
        self.tooltip_annot.set_visible(False)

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

    def _on_chart_hover(self, event):
        """Handle mouse hover over chart to show tooltip with budget details"""
        if event.inaxes != self.ax or not self.chart_categories:
            if hasattr(self, 'tooltip_annot'):
                self.tooltip_annot.set_visible(False)
                self.canvas.draw_idle()
            return

        try:
            # Check if mouse is over any bar
            found_bar = False
            tooltip_text = ""

            # Check budget bars
            if self.budget_bars:
                for i, bar in enumerate(self.budget_bars):
                    if bar.contains(event)[0]:
                        category = self.chart_categories[i]
                        budget = self.chart_budgets[i]
                        spent = self.chart_spent[i]
                        remaining = budget - spent
                        pct = self.chart_percentages[i]

                        # Determine status
                        if pct > 100:
                            status = "Over Budget"
                        elif pct > 80:
                            status = "Warning"
                        else:
                            status = "On Track"

                        tooltip_text = (
                            f"{category}\n"
                            f"─────────────\n"
                            f"Budget: ${budget:,.2f}\n"
                            f"Spent: ${spent:,.2f}\n"
                            f"Remaining: ${remaining:,.2f}\n"
                            f"Used: {pct:.1f}%\n"
                            f"Status: {status}"
                        )
                        found_bar = True
                        break

            # Check spent bars if not found in budget bars
            if not found_bar and self.spent_bars:
                for i, bar in enumerate(self.spent_bars):
                    if bar.contains(event)[0]:
                        category = self.chart_categories[i]
                        budget = self.chart_budgets[i]
                        spent = self.chart_spent[i]
                        remaining = budget - spent
                        pct = self.chart_percentages[i]

                        # Determine status
                        if pct > 100:
                            status = "Over Budget"
                        elif pct > 80:
                            status = "Warning"
                        else:
                            status = "On Track"

                        tooltip_text = (
                            f"{category}\n"
                            f"─────────────\n"
                            f"Budget: ${budget:,.2f}\n"
                            f"Spent: ${spent:,.2f}\n"
                            f"Remaining: ${remaining:,.2f}\n"
                            f"Used: {pct:.1f}%\n"
                            f"Status: {status}"
                        )
                        found_bar = True
                        break

            if found_bar:
                # Position tooltip at cursor location (like timeline tab)
                self.tooltip_annot.xy = (event.xdata, event.ydata)
                self.tooltip_annot.set_text(tooltip_text)
                self.tooltip_annot.set_visible(True)
            else:
                self.tooltip_annot.set_visible(False)

            self.canvas.draw_idle()

        except Exception as e:
            self.logger.error(f"Error in budget chart hover: {e}")
            if hasattr(self, 'tooltip_annot'):
                self.tooltip_annot.set_visible(False)
                self.canvas.draw_idle()
