import tkinter as tk
from tkinter import ttk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import pandas as pd
import numpy as np
from typing import Callable
from Logger import *
from constants import *
from scaling import FontSizes, get_scaled_font

class TimelineTab:
    def __init__(self, notebook, transaction_manager, refresh_callback: Callable):
        self.initialized = False
        self.notebook = notebook
        self.transaction_manager = transaction_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        
        # Main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Timeline")

        # Timeline controls
        self._create_controls()

        # Timeline content
        self._create_timeline_content()

        # Initialize period selector
        self._update_timeline_period_selector()
        self.initialized = True

    def _create_controls(self):
        self.logger.debug("Entered")
        """Create control panel for timeline view"""
        timeline_ctrl_frame = ttk.Frame(self.frame)
        timeline_ctrl_frame.pack(fill='x', padx=10, pady=5)

        # View mode (Monthly/Yearly)
        ttk.Label(timeline_ctrl_frame, text="View:").pack(side=tk.LEFT, padx=(0, 5))
        self.timeline_mode_var = tk.StringVar(value="Monthly")
        ttk.Radiobutton(timeline_ctrl_frame, text="Monthly", variable=self.timeline_mode_var,
                       value="Monthly", command=self._update_timeline_period_selector).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(timeline_ctrl_frame, text="Yearly", variable=self.timeline_mode_var,
                       value="Yearly", command=self._update_timeline_period_selector).pack(side=tk.LEFT, padx=5)

        # Type filter (right side)
        self.timeline_type_var = tk.StringVar(value="Expense")
        type_combo = ttk.Combobox(timeline_ctrl_frame, textvariable=self.timeline_type_var,
                                  values=['Expense', 'Income', 'Contribution'], # Removed All
                                  state='readonly', width=15)
        type_combo.pack(side=tk.RIGHT, padx=(5, 0))
        type_combo.bind('<<ComboboxSelected>>', lambda _: self._update_timeline_period_selector())
        ttk.Label(timeline_ctrl_frame, text="Type:").pack(side=tk.RIGHT, padx=(10, 5))

        # Mapping for period display names to values
        self.period_display_to_value = {}

        # Period selector
        ttk.Label(timeline_ctrl_frame, text="Period:").pack(side=tk.LEFT, padx=(20, 5))
        self.timeline_period_var = tk.StringVar()
        self.timeline_period_menu = ttk.OptionMenu(timeline_ctrl_frame, self.timeline_period_var, "")
        self.timeline_period_menu.pack(side=tk.LEFT, padx=5)

    def _create_timeline_content(self):
        self.logger.debug("Entered")
        """Create the timeline content area with table and chart"""
        # Create paned window for table and chart
        timeline_paned = ttk.PanedWindow(self.frame, orient=tk.VERTICAL)
        timeline_paned.pack(fill='both', expand=True, padx=10, pady=5)

        # Table frame
        table_frame = ttk.Frame(timeline_paned)
        timeline_paned.add(table_frame, weight=1)

        # Scrollbar for table
        table_scroll = ttk.Scrollbar(table_frame)
        table_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Treeview for breakdown data
        self.timeline_tree = ttk.Treeview(table_frame, yscrollcommand=table_scroll.set, height=8)
        self.timeline_tree.pack(fill='both', expand=True)
        table_scroll.config(command=self.timeline_tree.yview)

        # Chart frame
        chart_frame = ttk.Frame(timeline_paned)
        timeline_paned.add(chart_frame, weight=2)

        # Create matplotlib figure for stacked bar chart
        self.timeline_fig, self.ax_timeline = plt.subplots(figsize=(12, 6))
        self.timeline_canvas = FigureCanvasTkAgg(self.timeline_fig, chart_frame)
        self.timeline_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Tooltip support
        self.bar_patches = []  # Store bar patches for hover detection
        self.bar_data = []  # Store data associated with each bar segment
        self.annotation = None  # Tooltip annotation object

        # Connect hover event
        self.timeline_fig.canvas.mpl_connect('motion_notify_event', self._on_hover)

    def _update_timeline_period_selector(self):
        self.logger.debug("Entered")
        """Update the period selector options based on view mode and type filter"""
        df = self.transaction_manager.get_transactions_df()
        mode = self.timeline_mode_var.get()
        if df.empty:
            self.timeline_period_var.set("No data")
            return

        # Apply type filter to determine available periods
        type_filter = self.timeline_type_var.get()
        print(type_filter)
        if type_filter != "All":
            df = df[df['type'] == type_filter].copy()
            if df.empty:
                print("AGAGAGAG")
                menu = self.timeline_period_menu["menu"]
                menu.delete(0, "end")
                self.timeline_period_var.set("No data")
                self._clear_timeline()
                return

        self.period_display_to_value = {}

        # Get available periods from data
        if mode == "Monthly":
            # Generate list of available months with display names
            df['year_month'] = df['date'].dt.to_period('M')
            periods = df['year_month'].unique()
            periods = sorted(periods, reverse=True)
            period_options = []
            for p in periods:
                display_name = p.strftime('%B %Y')  # "January 2024"
                value = str(p)  # "2024-01"
                self.period_display_to_value[display_name] = value
                period_options.append(display_name)
        else:  # Yearly
            # Generate list of available years
            years = df['date'].dt.year.unique()
            years = sorted(years, reverse=True)
            period_options = [str(y) for y in years]
            for y in period_options:
                self.period_display_to_value[y] = y

        # Update the OptionMenu
        menu = self.timeline_period_menu["menu"]
        menu.delete(0, "end")

        if period_options:
            for option in period_options:
                menu.add_command(label=option,
                               command=lambda value=option: self._on_period_selected(value))

            # Set default to most recent period
            self.timeline_period_var.set(period_options[0])

            # Auto-update the timeline view
            self._update_timeline()
        else:
            self.timeline_period_var.set("No data")

    def _on_period_selected(self, value):
        self.logger.debug("Entered")
        """Handle period selection change"""
        self.timeline_period_var.set(value)
        self._update_timeline()

    def _update_timeline(self):
        self.logger.debug("Entered")
        """Update the timeline breakdown table and chart"""
        df = self.transaction_manager.get_transactions_df()

        if df.empty:
            self._clear_timeline()
            return

        # Apply type filter
        type_filter = self.timeline_type_var.get()
        if type_filter != "All":
            df = df[df['type'] == type_filter].copy()
            if df.empty:
                self._clear_timeline()
                return

        # Exclude Prior Payments from timeline (they're for historical loan balance tracking only)
        df = df[df['subcategory'] != 'Prior Payment']
        if df.empty:
            self._clear_timeline()
            return

        mode = self.timeline_mode_var.get()
        period_display = self.timeline_period_var.get()

        if not period_display or period_display == "No data":
            self._clear_timeline()
            return

        # Convert display name to internal value
        period = self.period_display_to_value.get(period_display, period_display)

        # Filter data based on selected period
        if mode == "Monthly":
            # Parse year-month (format: YYYY-MM)
            year, month = period.split('-')
            year, month = int(year), int(month)

            # Filter to selected month
            df_filtered = df[(df['date'].dt.year == year) & (df['date'].dt.month == month)].copy()

            if df_filtered.empty:
                self._clear_timeline()
                return

            # Group by week
            df_filtered['week'] = df_filtered['date'].dt.isocalendar().week
            df_filtered['week_start'] = df_filtered['date'] - pd.to_timedelta(df_filtered['date'].dt.dayofweek, unit='d')

            self._update_timeline_monthly(df_filtered)
        else:  # Yearly
            year = int(period)

            # Filter to selected year
            df_filtered = df[df['date'].dt.year == year].copy()

            if df_filtered.empty:
                self._clear_timeline()
                return

            self._update_timeline_yearly(df_filtered)

    def _update_timeline_monthly(self, df):
        self.logger.debug("Entered")
        """Update timeline for monthly view (week-by-week breakdown)"""
        # Clear existing data
        self.timeline_tree.delete(*self.timeline_tree.get_children())

        # Get the selected month/year from the period
        period = self.timeline_period_var.get()
        try:
            month, year = period.split(' ')
        except:
            self.logger.error("Failed to split period: {}".format(period))
            return

        for key in MONTH_NAMES:
            if month == MONTH_NAMES[key]:
                month = key
                break


        year, month = int(year), int(month)

        # Generate all weeks in the selected month
        month_start = pd.Timestamp(year=year, month=month, day=1)
        if month == 12:
            month_end = pd.Timestamp(year=year + 1, month=1, day=1) - pd.Timedelta(days=1)
        else:
            month_end = pd.Timestamp(year=year, month=month + 1, day=1) - pd.Timedelta(days=1)

        # Generate all week starts for the month
        all_weeks = []
        current_date = month_start - pd.to_timedelta(month_start.dayofweek, unit='d')  # Start of first week
        while current_date <= month_end:
            all_weeks.append(current_date)
            current_date += pd.Timedelta(days=7)

        # Group by week and category
        df['week_start'] = df['date'] - pd.to_timedelta(df['date'].dt.dayofweek, unit='d')
        week_category_data = df.groupby(['week_start', 'category', 'type'])['amount'].sum().reset_index()

        # Get unique categories for the current type filter
        type_filter = self.timeline_type_var.get()
        all_df = self.transaction_manager.get_transactions_df()
        if not all_df.empty:
            type_df = all_df[all_df['type'] == type_filter]
            all_categories = sorted(type_df['category'].unique()) if not type_df.empty else []
        else:
            all_categories = sorted(df['category'].unique()) if not df.empty else []

        # Use all weeks in the month
        weeks = sorted(all_weeks)

        # Configure treeview columns - Total moved next to Week
        columns = ['Week', 'Total'] + all_categories
        self.timeline_tree['columns'] = columns
        self.timeline_tree['show'] = 'headings'

        for col in columns:
            self.timeline_tree.heading(col, text=col)
            self.timeline_tree.column(col, width=100, anchor='center')

        # Prepare data for chart
        chart_data = {cat: [] for cat in all_categories}
        subcategory_data = {cat: [] for cat in all_categories}
        week_labels = []

        # Get full dataframe for subcategory breakdown
        full_df = df.copy()

        # Track category totals for the summary row
        category_totals = {cat: 0 for cat in all_categories}
        grand_total = 0

        # Collect all row data first
        all_rows = []

        # Populate table and prepare chart data
        for week in weeks:
            week_data = week_category_data[week_category_data['week_start'] == week]
            week_str = week.strftime('%Y-%m-%d')
            week_labels.append(week_str)

            week_total = 0
            category_amounts = []

            for cat in all_categories:
                cat_data = week_data[week_data['category'] == cat]

                # Sum all transaction types for this category
                amount = cat_data['amount'].sum()

                chart_data[cat].append(amount)
                category_amounts.append(f"${amount:,.2f}" if amount > 0 else "-")
                week_total += amount
                category_totals[cat] += amount

                # Get subcategory breakdown for this category and week
                week_cat_df = full_df[(full_df['week_start'] == week) & (full_df['category'] == cat)]
                subcat_breakdown = week_cat_df.groupby('subcategory')['amount'].sum().to_dict()
                subcategory_data[cat].append(subcat_breakdown)

            grand_total += week_total
            # Row format: Week, Total, then categories
            row_values = [week_str, f"${week_total:,.2f}"] + category_amounts
            all_rows.append(row_values)

        # Insert total row at the top
        total_row = ['TOTAL', f"${grand_total:,.2f}"]
        for cat in all_categories:
            total_row.append(f"${category_totals[cat]:,.2f}" if category_totals[cat] > 0 else "-")
        self.timeline_tree.insert('', 'end', values=total_row, tags=('total_row',))

        # Configure tag for total row styling
        self.timeline_tree.tag_configure('total_row', background='#2a4a2a', font=('TkDefaultFont', 9, 'bold'))

        # Insert all data rows
        for row_values in all_rows:
            self.timeline_tree.insert('', 'end', values=row_values)

        # Create stacked bar chart
        self._create_stacked_bar_chart(week_labels, chart_data, "Weekly Breakdown", subcategory_data)

    def _update_timeline_yearly(self, df):
        self.logger.debug("Entered")
        """Update timeline for yearly view (month-by-month breakdown)"""
        # Clear existing data
        self.timeline_tree.delete(*self.timeline_tree.get_children())

        # Get the selected year
        period = self.timeline_period_var.get()
        year = int(period)

        # Generate all 12 months for the year
        all_months = [pd.Period(year=year, month=m, freq='M') for m in range(1, 13)]

        # Group by month and category
        df['month'] = df['date'].dt.to_period('M')
        month_category_data = df.groupby(['month', 'category', 'type'])['amount'].sum().reset_index()

        # Get unique categories for the current type filter
        type_filter = self.timeline_type_var.get()
        all_df = self.transaction_manager.get_transactions_df()
        if not all_df.empty:
            type_df = all_df[all_df['type'] == type_filter]
            all_categories = sorted(type_df['category'].unique()) if not type_df.empty else []
        else:
            all_categories = sorted(df['category'].unique()) if not df.empty else []

        # Use all 12 months
        months = sorted(all_months)

        # Configure treeview columns - Total moved next to Month
        columns = ['Month', 'Total'] + all_categories
        self.timeline_tree['columns'] = columns
        self.timeline_tree['show'] = 'headings'

        for col in columns:
            self.timeline_tree.heading(col, text=col)
            self.timeline_tree.column(col, width=100, anchor='center')

        # Prepare data for chart
        chart_data = {cat: [] for cat in all_categories}
        subcategory_data = {cat: [] for cat in all_categories}
        month_labels = []

        # Get full dataframe for subcategory breakdown
        full_df = df.copy()

        # Track category totals for the summary row
        category_totals = {cat: 0 for cat in all_categories}
        grand_total = 0

        # Collect all row data first
        all_rows = []

        # Populate table and prepare chart data
        for month in months:
            month_data = month_category_data[month_category_data['month'] == month]
            month_str = str(month)
            month_labels.append(month_str)

            month_total = 0
            category_amounts = []

            for cat in all_categories:
                cat_data = month_data[month_data['category'] == cat]

                # Sum all transaction types for this category
                amount = cat_data['amount'].sum()

                chart_data[cat].append(amount)
                category_amounts.append(f"${amount:,.2f}" if amount > 0 else "-")
                month_total += amount
                category_totals[cat] += amount

                # Get subcategory breakdown for this category and month
                month_cat_df = full_df[(full_df['month'] == month) & (full_df['category'] == cat)]
                subcat_breakdown = month_cat_df.groupby('subcategory')['amount'].sum().to_dict()
                subcategory_data[cat].append(subcat_breakdown)

            grand_total += month_total
            # Row format: Month, Total, then categories
            row_values = [month_str, f"${month_total:,.2f}"] + category_amounts
            all_rows.append(row_values)

        # Insert total row at the top
        total_row = ['TOTAL', f"${grand_total:,.2f}"]
        for cat in all_categories:
            total_row.append(f"${category_totals[cat]:,.2f}" if category_totals[cat] > 0 else "-")
        self.timeline_tree.insert('', 'end', values=total_row, tags=('total_row',))

        # Configure tag for total row styling
        self.timeline_tree.tag_configure('total_row', background='#2a4a2a', font=('TkDefaultFont', 9, 'bold'))

        # Insert all data rows
        for row_values in all_rows:
            self.timeline_tree.insert('', 'end', values=row_values)

        # Create stacked bar chart
        self._create_stacked_bar_chart(month_labels, chart_data, "Monthly Breakdown", subcategory_data)

    def _create_stacked_bar_chart(self, labels, data, title, subcategory_data=None):
        self.logger.debug("Entered")
        """Create a stacked bar chart from the provided data"""
        self.ax_timeline.clear()

        # Clear previous bar data for tooltip
        self.bar_patches = []
        self.bar_data = []

        # Reset annotation so it gets recreated on the cleared axis
        self.annotation = None

        # Dark background
        self.timeline_fig.patch.set_facecolor("#1e1e1e")
        self.ax_timeline.set_facecolor("#1e1e1e")

        # Filter out categories with no data
        categories = [cat for cat in data.keys() if sum(data[cat]) > 0]

        if not categories:
            self.ax_timeline.text(0.5, 0.5, "No data for selected period",
                                 ha="center", va="center", fontsize=14, color='wheat')
            self.timeline_canvas.draw()
            return

        # Prepare data for stacking
        x = np.arange(len(labels))
        width = 0.6

        # Fallback colors for unknown categories
        fallback_colors = plt.cm.Set3(np.linspace(0, 1, 12))

        # Create stacked bars
        bottom = np.zeros(len(labels))

        for i, cat in enumerate(categories):
            values = data[cat]
            # Use predefined color or fallback
            color = CATEGORY_COLORS.get(cat, fallback_colors[i % len(fallback_colors)])
            bars = self.ax_timeline.bar(x, values, width, label=cat, bottom=bottom,
                               color=color, edgecolor='white', linewidth=0.5)

            # Store bar patches and associated data for tooltips
            for j, (bar, value) in enumerate(zip(bars, values)):
                if value > 0:  # Only store bars with actual data
                    # Get subcategory breakdown if available
                    subcats = {}
                    if subcategory_data and cat in subcategory_data and j < len(subcategory_data[cat]):
                        subcats = subcategory_data[cat][j]

                    self.bar_patches.append(bar)
                    self.bar_data.append({
                        'period': labels[j],
                        'category': cat,
                        'amount': value,
                        'subcategories': subcats
                    })

            bottom += values

        # Styling
        self.ax_timeline.set_xlabel("Period", fontsize=11, color='wheat', fontweight='bold')
        self.ax_timeline.set_ylabel("Amount ($)", fontsize=11, color='wheat', fontweight='bold')
        self.ax_timeline.set_title(title, fontsize=13, fontweight='bold', color='wheat', pad=15)
        self.ax_timeline.set_xticks(x)
        self.ax_timeline.set_xticklabels(labels, rotation=45, ha='right', fontsize=9)
        self.ax_timeline.tick_params(colors='wheat', labelsize=9)
        self.ax_timeline.grid(True, alpha=0.3, linestyle='--', axis='y', color='gray')

        # Legend
        legend = self.ax_timeline.legend(loc='upper left', fontsize=9, framealpha=0.9,
                                        bbox_to_anchor=(1, 1))
        for text in legend.get_texts():
            text.set_color('wheat')

        # Style spines
        for spine in self.ax_timeline.spines.values():
            spine.set_color('white')
            spine.set_linewidth(0.5)

        self.timeline_fig.tight_layout()
        self.timeline_canvas.draw()

    def _clear_timeline(self):
        self.logger.debug("Entered")
        """Clear timeline tab when no data is available"""
        self.timeline_tree.delete(*self.timeline_tree.get_children())
        self.ax_timeline.clear()
        self.ax_timeline.set_facecolor("#1e1e1e")
        self.ax_timeline.text(0.5, 0.5, "No data available for selected period",
                             ha="center", va="center", fontsize=14, color='wheat')
        self.timeline_canvas.draw()

    def _on_hover(self, event):
        self.logger.debug("Entered")
        """Handle hover event to display tooltips on bar segments"""
        if event.inaxes != self.ax_timeline:
            if self.annotation:
                self.annotation.set_visible(False)
                self.timeline_canvas.draw_idle()
            return

        # Check if hovering over any bar patch
        for patch, data in zip(self.bar_patches, self.bar_data):
            if patch.contains(event)[0]:
                # Get data for this segment
                period_label = data['period']
                category = data['category']
                amount = data['amount']
                subcategories = data['subcategories']

                # Build tooltip text
                tooltip_text = f"{category}\n"
                tooltip_text += f"Total: ${amount:,.2f}\n"
                if subcategories:
                    tooltip_text += "\nBreakdown:\n"
                    for subcat, subcat_amount in subcategories.items():
                        tooltip_text += f"  • {subcat}: ${subcat_amount:,.2f}\n"

                # Create or update annotation
                if self.annotation is None:
                    self.annotation = self.ax_timeline.annotate(
                        tooltip_text,
                        xy=(event.xdata, event.ydata),
                        xytext=(10, 10),
                        textcoords='offset points',
                        bbox=dict(boxstyle='round,pad=0.5', fc='#2e2e2e', alpha=0.95, edgecolor='white'),
                        color='white',
                        fontsize=9,
                        zorder=100
                    )
                else:
                    self.annotation.set_text(tooltip_text)
                    self.annotation.xy = (event.xdata, event.ydata)
                    self.annotation.set_visible(True)

                self.timeline_canvas.draw_idle()
                return

        # No bar hovered - hide tooltip
        if self.annotation:
            self.annotation.set_visible(False)
            self.timeline_canvas.draw_idle()

    def update_timeline(self):
        self.logger.debug("Entered")
        """Public method to refresh timeline data"""
        self._update_timeline_period_selector()
