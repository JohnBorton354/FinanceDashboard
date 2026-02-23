"""
Home Tab - Dashboard with charts and KPIs
"""

import tkinter as tk
from tkinter import ttk, filedialog
from ttkbootstrap.widgets import DateEntry
import matplotlib.pyplot as plt
import csv
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.ticker import FuncFormatter
import pandas as pd
from datetime import datetime
from typing import Callable
from Logger import *
from utils import show_info, show_error, ask_yes_no


class HomeTab:
    def __init__(self, notebook, transaction_manager, refresh_callback: Callable):
        self.notebook = notebook
        self.transaction_manager = transaction_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        
        # Main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Home")

        # Filter date entries (initialized in _create_controls)
        self.filter_date_start = None
        self.filter_date_end = None
        self._create_controls()

        # Layout
        self._create_layout()

        # Initial update
        self.update_dashboard()

    # ---------------- CONTROLS ---------------- #
    def _create_controls(self):
        self.logger.debug("Entered")
        ctrl_frame = ttk.Frame(self.frame)
        ctrl_frame.pack(fill="x", padx=10, pady=5)

        # Chart type toggle buttons
        self.chart_type_var = tk.StringVar(value="Net Worth")
        toggle_frame = ttk.Frame(ctrl_frame)
        toggle_frame.pack(side=tk.LEFT, padx=(0, 20))

        self.btn_net_worth = tk.Button(
            toggle_frame, text="Net Worth", font=("Arial", 11, "bold"),
            width=14, height=1, relief=tk.RAISED, cursor="hand2",
            command=lambda: self._select_chart_type("Net Worth")
        )
        self.btn_net_worth.pack(side=tk.LEFT, padx=(0, 2))

        self.btn_transactions = tk.Button(
            toggle_frame, text="Transactions", font=("Arial", 11, "bold"),
            width=14, height=1, relief=tk.RAISED, cursor="hand2",
            command=lambda: self._select_chart_type("Transactions")
        )
        self.btn_transactions.pack(side=tk.LEFT)

        # Set initial button states
        self._update_toggle_buttons()

        # Quick date range dropdown
        ttk.Label(ctrl_frame, text="Quick Range:").pack(side=tk.LEFT, padx=(0, 5))
        self.quick_range_var = tk.StringVar(value="All Time")
        options = ["All Time", "Last 30 Days", "Last 90 Days", "Last 6 Months", "Last Year", "YTD"]
        ttk.OptionMenu(ctrl_frame, self.quick_range_var, options[0], *options,
                      command=self._on_quick_range_selected).pack(side=tk.LEFT, padx=(0, 15))

        ttk.Label(ctrl_frame, text="Date From:").pack(side=tk.LEFT, padx=(0, 5))
        self.filter_date_start = DateEntry(ctrl_frame, width=10)
        self.filter_date_start.pack(side=tk.LEFT, padx=(0, 10))
        self.filter_date_start.entry.delete(0, 'end')  # Clear default date
        self.filter_date_start.bind('<<DateEntrySelected>>', lambda e: self.update_dashboard())

        ttk.Label(ctrl_frame, text="Date To:").pack(side=tk.LEFT, padx=(0, 5))
        self.filter_date_end = DateEntry(ctrl_frame, width=10)
        self.filter_date_end.pack(side=tk.LEFT, padx=(0, 15))
        self.filter_date_end.entry.delete(0, 'end')  # Clear default date
        self.filter_date_end.bind('<<DateEntrySelected>>', lambda e: self.update_dashboard())

        ttk.Button(ctrl_frame, text="Clear Filters", command=self._clear_date_filters).pack(side='left', padx=5)
        ttk.Button(ctrl_frame, text="Clear All Data", command=self.delete_transactions).pack(side='left', padx=5)
        ttk.Button(ctrl_frame, text="Export All to CSV", command=self.export_to_csv).pack(side='left', padx=5)

    def _select_chart_type(self, chart_type):
        """Handle chart type button selection"""
        self.chart_type_var.set(chart_type)
        self._update_toggle_buttons()
        self.update_dashboard()

    def _update_toggle_buttons(self):
        """Update toggle button appearance based on selection"""
        selected = self.chart_type_var.get()
        # Active style: sunken, highlighted background
        # Inactive style: raised, normal background
        if selected == "Net Worth":
            self.btn_net_worth.config(relief=tk.SUNKEN, bg="#4a90d9", fg="white")
            self.btn_transactions.config(relief=tk.RAISED, bg="#3d3d3d", fg="white")
        else:
            self.btn_net_worth.config(relief=tk.RAISED, bg="#3d3d3d", fg="white")
            self.btn_transactions.config(relief=tk.SUNKEN, bg="#4a90d9", fg="white")

    def _on_quick_range_selected(self, selection):
        """Set date boxes based on quick range selection"""
        today = datetime.now()
        today_str = today.strftime("%Y-%m-%d")

        # Clear existing dates
        self.filter_date_start.entry.delete(0, 'end')
        self.filter_date_end.entry.delete(0, 'end')

        if selection == "All Time":
            # Leave both empty for all data
            pass
        elif selection == "Last 30 Days":
            start = today - pd.DateOffset(days=30)
            self.filter_date_start.entry.insert(0, start.strftime("%Y-%m-%d"))
            self.filter_date_end.entry.insert(0, today_str)
        elif selection == "Last 90 Days":
            start = today - pd.DateOffset(days=90)
            self.filter_date_start.entry.insert(0, start.strftime("%Y-%m-%d"))
            self.filter_date_end.entry.insert(0, today_str)
        elif selection == "Last 6 Months":
            start = today - pd.DateOffset(months=6)
            self.filter_date_start.entry.insert(0, start.strftime("%Y-%m-%d"))
            self.filter_date_end.entry.insert(0, today_str)
        elif selection == "Last Year":
            start = today - pd.DateOffset(years=1)
            self.filter_date_start.entry.insert(0, start.strftime("%Y-%m-%d"))
            self.filter_date_end.entry.insert(0, today_str)
        elif selection == "YTD":
            start = datetime(today.year, 1, 1)
            self.filter_date_start.entry.insert(0, start.strftime("%Y-%m-%d"))
            self.filter_date_end.entry.insert(0, today_str)

        self.update_dashboard()

    def _clear_date_filters(self):
        """Clear date filter fields and refresh"""
        self.filter_date_start.entry.delete(0, 'end')
        self.filter_date_end.entry.delete(0, 'end')
        self.quick_range_var.set("All Time")
        self.update_dashboard()

    def delete_transactions(self):
        self.logger.debug("Entered")

        if not ask_yes_no(self.frame, "Confirm Deletion", "This cannot be undone"):
            return

        self.transaction_manager.delete_all_transactions()
        self.refresh_callback()


    def export_to_csv(self):
        self.logger.debug("Entered")

        """Export all transactions to a CSV file"""
        if len(self.transaction_manager.get_transactions_df()) == 0:
            show_info(self.frame, "No Data", "There are no transactions to export.")
            return
        
        # Ask user for save location
        filename = filedialog.asksaveasfilename(
            title="Export Transactions to CSV",
            defaultextension=".csv",
            initialfile=f"transactions_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if not filename:
            return
        
        try:
            # Write CSV file
            with open(filename, 'w', newline='', encoding='utf-8') as file:
                fieldnames = ['date', 'type', 'category', 'subcategory', 'amount', 'description']
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                
                # Sort transactions by date for export
                sorted_transactions = self.transaction_manager.get_transactions_df().sort_values(by='date')
                
                
                for index, transaction in sorted_transactions.iterrows():
                    writer.writerow({
                        'date': transaction.loc['date'],
                        'type': transaction.loc['type'],
                        'category': transaction.loc['category'],
                        'subcategory': transaction.loc['subcategory'],
                        'amount': transaction.loc['amount'],
                        'description': transaction.loc['description']
                    })
            
            show_info(self.frame, "Export Successful",
                f"Successfully exported {len(self.transaction_manager.get_transactions_df())} transactions to:\n{filename}")

        except Exception as e:
            show_error(self.frame, "Export Error", f"Failed to export transactions: {str(e)}")
    # ---------------- LAYOUT ---------------- #
    def _create_layout(self):
        self.logger.debug("Entered")

        # Charts + KPIs frame
        main_frame = ttk.Frame(self.frame)
        main_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # Net worth chart
        chart_frame = ttk.Frame(main_frame)
        chart_frame.pack(fill="both", expand=True, side="top")

        self.fig, self.ax_networth = plt.subplots(1, 1, figsize=(12, 5))

        # Dark background
        self.fig.patch.set_facecolor("#1e1e1e")
        self.ax_networth.set_facecolor("#1e1e1e")

        self.canvas = FigureCanvasTkAgg(self.fig, chart_frame)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        # KPI cards frame
        kpi_frame = ttk.Frame(main_frame)
        kpi_frame.pack(fill="x", pady=10)

        # Top row KPIs - Row 1: Income and Assets
        top_row1_frame = ttk.Frame(kpi_frame)
        top_row1_frame.pack(fill="x", pady=(0, 5))

        self.total_income_label = ttk.Label(
            top_row1_frame,
            text="Total Income: $0.00",
            font=("Arial", 11, "bold"),
            foreground="green"
        )
        self.total_income_label.pack(side="left", expand=True, padx=5)

        self.total_assets_label = ttk.Label(
            top_row1_frame,
            text="Total Assets: $0.00",
            font=("Arial", 11, "bold"),
            foreground="green"
        )
        self.total_assets_label.pack(side="left", expand=True, padx=5)

        # Top row KPIs - Row 2: Expenses and Liabilities
        top_row2_frame = ttk.Frame(kpi_frame)
        top_row2_frame.pack(fill="x", pady=(0, 5))

        self.total_expense_label = ttk.Label(
            top_row2_frame,
            text="Total Expenses: $0.00",
            font=("Arial", 11, "bold"),
            foreground="red"
        )
        self.total_expense_label.pack(side="left", expand=True, padx=5)

        self.total_liabilities_label = ttk.Label(
            top_row2_frame,
            text="Total Liabilities: $0.00",
            font=("Arial", 11, "bold"),
            foreground="red"
        )
        self.total_liabilities_label.pack(side="left", expand=True, padx=5)

        # Middle row KPI (Net Worth - prominently displayed)
        middle_kpi_frame = ttk.Frame(kpi_frame)
        middle_kpi_frame.pack(fill="x", pady=5)

        self.net_worth_label = ttk.Label(
            middle_kpi_frame,
            text="Net Worth: $0.00",
            font=("Arial", 14, "bold"),
            foreground="white"
        )
        self.net_worth_label.pack(side="left", expand=True)

        # Bottom row KPIs (Monthly averages)
        bottom_kpi_frame = ttk.Frame(kpi_frame)
        bottom_kpi_frame.pack(fill="x")

        self.avg_income_label = ttk.Label(
            bottom_kpi_frame,
            text="Avg Monthly Income: $0.00",
            font=("Arial", 10)
        )
        self.avg_income_label.pack(side="left", expand=True, padx=5)

        self.avg_expense_label = ttk.Label(
            bottom_kpi_frame,
            text="Avg Monthly Expense: $0.00",
            font=("Arial", 10)
        )
        self.avg_expense_label.pack(side="left", expand=True, padx=5)

        # Recent transactions section
        tx_frame = ttk.LabelFrame(main_frame, text="Recent Transactions", padding=10)
        tx_frame.pack(fill="both", expand=True, pady=(10, 0))

        # Create treeview for transactions
        columns = ("date", "type", "category", "subcategory", "amount")
        self.tx_table = ttk.Treeview(tx_frame, columns=columns, show="headings", height=8)

        # Configure columns
        self.tx_table.heading("date", text="Date")
        self.tx_table.heading("type", text="Type")
        self.tx_table.heading("category", text="Category")
        self.tx_table.heading("subcategory", text="Subcategory")
        self.tx_table.heading("amount", text="Amount")

        self.tx_table.column("date", width=100, anchor="center")
        self.tx_table.column("type", width=80, anchor="center")
        self.tx_table.column("category", width=150, anchor="center")
        self.tx_table.column("subcategory", width=120, anchor="center")
        self.tx_table.column("amount", width=100, anchor="center")

        # Scrollbar
        scrollbar = ttk.Scrollbar(tx_frame, orient="vertical", command=self.tx_table.yview)
        self.tx_table.configure(yscrollcommand=scrollbar.set)

        self.tx_table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Mark as not configured for tags
        self._tx_table_configured = False

    # ---------------- DASHBOARD UPDATE ---------------- #
    def update_dashboard(self):
        self.logger.debug("Entered")

        """Update dashboard with improved error handling and performance"""
        df = self.transaction_manager.get_transactions_df()
        if df.empty:
            self._clear_charts()
            self._show_empty_state()
            return

        # Apply filter
        df = self._apply_filter(df)
        if df.empty:
            self._clear_charts()
            self._show_empty_state("No transactions match the current filter")
            return

        # --- KPIs ---
        total_income = df[df["type"] == "Income"]["amount"].sum()
        total_expense = df[df["type"] == "Expense"]["amount"].sum()

        # Get asset and liability data
        net_worth_data = self.transaction_manager.get_net_worth()
        total_assets = net_worth_data['total_assets']
        total_liabilities = net_worth_data['total_liabilities']

        # Calculate net worth: Assets - Liabilities
        net_worth = total_assets - total_liabilities

        # Calculate monthly averages
        monthly = df.groupby([df["date"].dt.to_period("M"), "type"])["amount"].sum().unstack(fill_value=0)

        if not monthly.empty:
            monthly.index = monthly.index.to_timestamp()
            avg_income = monthly.get("Income", pd.Series([0])).mean()
            avg_expense = monthly.get("Expense", pd.Series([0])).mean()
        else:
            avg_income = 0
            avg_expense = 0

        # Update KPI labels
        self.total_income_label.config(text=f"Total Income: ${total_income:,.2f}")
        self.total_expense_label.config(text=f"Total Expenses: ${total_expense:,.2f}")
        self.total_assets_label.config(text=f"Total Assets: ${total_assets:,.2f}")
        self.total_liabilities_label.config(text=f"Total Liabilities: ${total_liabilities:,.2f}")

        # Net worth with color coding
        net_worth_color = "green" if net_worth >= 0 else "red"
        self.net_worth_label.config(
            text=f"Net Worth: ${net_worth:,.2f}",
            foreground=net_worth_color
        )

        self.avg_income_label.config(text=f"Avg Monthly Income: ${avg_income:,.2f}")
        self.avg_expense_label.config(text=f"Avg Monthly Expense: ${avg_expense:,.2f}")

        # --- Chart based on selection ---
        self.ax_networth.clear()
        self.ax_networth.set_facecolor("#1e1e1e")

        chart_type = self.chart_type_var.get()

        try:
            if chart_type == "Net Worth":
                self._render_net_worth_chart(df)
            else:
                self._render_transactions_chart(df)

            # Common formatting
            self.ax_networth.tick_params(
                colors="white",
                labelsize=9,
                rotation=30
            )

            # Format y-axis to show currency
            def currency_formatter(x, p):
                return f'${x:,.0f}'
            self.ax_networth.yaxis.set_major_formatter(FuncFormatter(currency_formatter))

            # Style spines
            for spine in self.ax_networth.spines.values():
                spine.set_color("white")
                spine.set_linewidth(0.5)

            # Add grid lines
            self.ax_networth.grid(True, alpha=0.3, linestyle='--', color='gray')

        except Exception as e:
            self.logger.error(f"Error updating chart: {e}")
            import traceback
            traceback.print_exc()
            self.ax_networth.text(
                0.5, 0.5,
                "Error loading chart",
                ha='center',
                va='center',
                color='white',
                transform=self.ax_networth.transAxes
            )

        self.fig.tight_layout()
        self.canvas.draw()

        # --- Recent Transactions ---
        self._update_recent_transactions(df)

    def _update_recent_transactions(self, df):
        self.logger.debug("Entered")

        """Update the recent transactions table"""
        # Clear existing rows
        for row in self.tx_table.get_children():
            self.tx_table.delete(row)

        # Get recent transactions
        recent = df.sort_values("date", ascending=False).head(25)
        
        # Insert rows with alternating colors for better readability
        for idx, (_, row) in enumerate(recent.iterrows()):
            # Color code by type
            tag = "income" if row["type"] == "Income" else "expense"
            
            self.tx_table.insert(
                "", "end",
                values=(
                    row["date"].strftime("%Y-%m-%d"),
                    row["type"],
                    row["category"],
                    row["subcategory"],
                    f"${row['amount']:,.2f}",
                ),
                tags=(tag,)
            )
        
        # Configure row colors if not already done
        if not self._tx_table_configured:
            self.tx_table.tag_configure("income", background="#09290b")
            self.tx_table.tag_configure("expense", background="#27060b")
            self._tx_table_configured = True

    def _apply_filter(self, df):
        self.logger.debug("Entered")
        """Apply date range filter to dataframe"""
        # Get date filter values
        start_str = self.filter_date_start.entry.get().strip()
        end_str = self.filter_date_end.entry.get().strip()

        # Parse start date
        date_start = None
        if start_str:
            try:
                date_start = pd.to_datetime(start_str)
            except ValueError:
                pass

        # Parse end date
        date_end = None
        if end_str:
            try:
                date_end = pd.to_datetime(end_str)
            except ValueError:
                pass

        # Apply filters
        if date_start is not None:
            df = df[df["date"] >= date_start]
        if date_end is not None:
            df = df[df["date"] <= date_end]

        return df

    def _show_empty_state(self, message="No transactions to display"):
        self.logger.debug("Entered")
        """Show empty state message when no data available"""
        # Get asset and liability data even when no transactions
        net_worth_data = self.transaction_manager.get_net_worth()
        total_assets = net_worth_data['total_assets']
        total_liabilities = net_worth_data['total_liabilities']

        # Calculate true net worth: Assets + Cash Flow (0) - Liabilities
        net_worth = total_assets - total_liabilities

        # Update KPIs
        self.total_income_label.config(text="Total Income: $0.00")
        self.total_expense_label.config(text="Total Expenses: $0.00")
        self.total_assets_label.config(text=f"Total Assets: ${total_assets:,.2f}")
        self.total_liabilities_label.config(text=f"Total Liabilities: ${total_liabilities:,.2f}")
        self.avg_income_label.config(text="Avg Monthly Income: $0.00")
        self.avg_expense_label.config(text="Avg Monthly Expense: $0.00")

        # Net worth with color coding
        net_worth_color = "green" if net_worth >= 0 else "red"
        self.net_worth_label.config(
            text=f"Net Worth: ${net_worth:,.2f}",
            foreground=net_worth_color
        )
        
        # Show message in chart area
        self.ax_networth.clear()
        self.ax_networth.set_facecolor("#1e1e1e")
        self.ax_networth.text(
            0.5, 0.5, 
            message, 
            ha='center', 
            va='center', 
            color='white',
            fontsize=12,
            transform=self.ax_networth.transAxes
        )
        self.ax_networth.set_xticks([])
        self.ax_networth.set_yticks([])
        for spine in self.ax_networth.spines.values():
            spine.set_color("white")
        
        self.canvas.draw()
        
        # Clear transactions table
        for row in self.tx_table.get_children():
            self.tx_table.delete(row)

    def _clear_charts(self):
        self.logger.debug("Entered")
        """Clear all chart data"""
        self.ax_networth.clear()
        self.ax_networth.set_facecolor("#1e1e1e")
        for spine in self.ax_networth.spines.values():
            spine.set_color("white")
        self.canvas.draw()

    def _render_net_worth_chart(self, _df):
        """Render the Net Worth chart showing assets and liabilities over time"""
        # Get filter dates directly from the DateEntry widgets (net worth uses all data)
        start_str = self.filter_date_start.entry.get().strip()
        end_str = self.filter_date_end.entry.get().strip()

        filter_start_date = None
        filter_end_date = None
        if start_str:
            try:
                filter_start_date = pd.to_datetime(start_str)
            except ValueError:
                pass
        if end_str:
            try:
                filter_end_date = pd.to_datetime(end_str)
            except ValueError:
                pass

        # Get assets and liabilities timeline (initial values at origination)
        assets_liabilities_df = self.transaction_manager.get_assets_liabilities_timeline()

        # Get ALL transactions to find contributions that change asset/liability values
        all_transactions = self.transaction_manager.get_transactions_df()

        # Create a combined timeline
        combined_data = []

        # Add initial asset/liability values at origination dates
        for _, row in assets_liabilities_df.iterrows():
            if row['type'] == 'asset':
                combined_data.append({
                    'date': row['date'],
                    'asset': row['amount'],
                    'liability': 0
                })
            else:  # liability
                combined_data.append({
                    'date': row['date'],
                    'asset': 0,
                    'liability': row['amount']
                })

        # Add contribution transactions that change asset/liability values
        if not all_transactions.empty:
            contributions = all_transactions[all_transactions['type'] == 'Contribution'].copy()
            # Exclude Prior Payments (they're already reflected in origination values)
            contributions = contributions[contributions['subcategory'] != 'Prior Payment']

            for _, row in contributions.iterrows():
                if row['category'] == 'Loan':
                    # Loan payments reduce liabilities (negative liability change)
                    combined_data.append({
                        'date': row['date'],
                        'asset': 0,
                        'liability': -row['amount']
                    })
                else:
                    # Investment/savings contributions increase assets
                    combined_data.append({
                        'date': row['date'],
                        'asset': row['amount'],
                        'liability': 0
                    })

        if combined_data:
            # Create combined DataFrame and sort by date
            combined_df = pd.DataFrame(combined_data).sort_values('date')

            # Group by date to get net totals for each day
            combined_df = combined_df.groupby('date').agg({
                'asset': 'sum',
                'liability': 'sum'
            }).reset_index()

            # Calculate cumulative values from ALL historical data
            combined_df['cumulative_assets'] = combined_df['asset'].cumsum()
            combined_df['cumulative_liabilities'] = combined_df['liability'].cumsum()

            # Net worth = Assets - Liabilities
            combined_df['net_worth'] = (combined_df['cumulative_assets'] -
                                       combined_df['cumulative_liabilities'])

            # Filter display range only (net worth is already calculated from all data)
            if filter_start_date is not None:
                combined_df = combined_df[combined_df['date'] >= filter_start_date]
            if filter_end_date is not None:
                combined_df = combined_df[combined_df['date'] <= filter_end_date]

            if combined_df.empty:
                self.ax_networth.text(
                    0.5, 0.5, "No data in selected date range",
                    ha='center', va='center', fontsize=12, color='wheat',
                    transform=self.ax_networth.transAxes
                )
                return

            # Plot net worth over time
            line_color = "cyan" if combined_df["net_worth"].iloc[-1] >= 0 else "red"
            self.ax_networth.plot(
                combined_df["date"],
                combined_df["net_worth"],
                color=line_color,
                linewidth=2,
                alpha=0.9
            )

            # Add fill under curve
            self.ax_networth.fill_between(
                combined_df["date"],
                combined_df["net_worth"],
                0,
                alpha=0.2,
                color=line_color
            )

            # Add zero line reference
            if combined_df["net_worth"].min() < 0 or combined_df["net_worth"].max() > 0:
                self.ax_networth.axhline(
                    y=0,
                    color='white',
                    linestyle='--',
                    linewidth=0.5,
                    alpha=0.5
                )
        else:
            # No assets or liabilities data
            self.ax_networth.text(
                0.5, 0.5, "No assets or liabilities to display",
                ha='center', va='center', fontsize=12, color='wheat',
                transform=self.ax_networth.transAxes
            )

        # Set title
        self.ax_networth.set_title(
            "Cumulative Net Worth Over Time",
            fontsize=12,
            fontweight="bold",
            color="white",
            pad=10
        )

    def _render_transactions_chart(self, df):
        """Render the Transactions chart showing cumulative income/expenses over time"""
        # Filter to only Income and Expense transactions
        tx_df = df[df['type'].isin(['Income', 'Expense'])].copy()

        if tx_df.empty:
            self.ax_networth.text(
                0.5, 0.5, "No income or expense transactions to display",
                ha='center', va='center', fontsize=12, color='wheat',
                transform=self.ax_networth.transAxes
            )
            return

        # Get ALL transactions for cumulative calculation (to start where we left off when filtered)
        all_transactions = self.transaction_manager.get_transactions_df()
        all_tx = all_transactions[all_transactions['type'].isin(['Income', 'Expense'])].copy()

        if all_tx.empty:
            return

        # Group by date and calculate net (income - expense) for each day
        all_tx['net'] = all_tx.apply(
            lambda x: x['amount'] if x['type'] == 'Income' else -x['amount'],
            axis=1
        )

        # Group by date
        daily = all_tx.groupby('date')['net'].sum().reset_index()
        daily = daily.sort_values('date')

        # Calculate cumulative sum
        daily['cumulative'] = daily['net'].cumsum()

        # Filter to only show data within the filtered range
        filter_start_date = tx_df['date'].min()
        daily_filtered = daily[daily['date'] >= filter_start_date]

        if daily_filtered.empty:
            return

        # Plot cumulative cash flow
        line_color = "green" if daily_filtered["cumulative"].iloc[-1] >= 0 else "red"
        self.ax_networth.plot(
            daily_filtered["date"],
            daily_filtered["cumulative"],
            color=line_color,
            linewidth=2,
            alpha=0.9
        )

        # Add fill under curve
        self.ax_networth.fill_between(
            daily_filtered["date"],
            daily_filtered["cumulative"],
            0,
            alpha=0.2,
            color=line_color
        )

        # Add zero line reference
        if daily_filtered["cumulative"].min() < 0 or daily_filtered["cumulative"].max() > 0:
            self.ax_networth.axhline(
                y=0,
                color='white',
                linestyle='--',
                linewidth=0.5,
                alpha=0.5
            )

        # Set title
        self.ax_networth.set_title(
            "Cumulative Cash Flow (Income - Expenses)",
            fontsize=12,
            fontweight="bold",
            color="white",
            pad=10
        )