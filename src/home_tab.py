"""
Home Tab - Dashboard with charts and KPIs
"""

import tkinter as tk
from tkinter import ttk, filedialog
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

        # Filter
        self.month_filter = tk.StringVar(value="All")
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

        ttk.Label(ctrl_frame, text="Month Range:").pack(side=tk.LEFT, padx=(0, 5))
        options = ["All", "Last Month","Last 3 Months", "Last 6 Months", "YTD"]
        ttk.OptionMenu(ctrl_frame, self.month_filter, options[0], *options, 
                      command=lambda _: self.update_dashboard()).pack(side=tk.LEFT, padx=(0, 15))

        ttk.Button(ctrl_frame, text="Clear All Data", command = self.delete_transactions).pack(side='left', padx=5)
        ttk.Button(ctrl_frame, text="Export All to CSV", command=self.export_to_csv).pack(side='left', padx=5)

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
        cash_flow = total_income - total_expense

        # Get asset and liability data
        net_worth_data = self.transaction_manager.get_net_worth()
        total_assets = net_worth_data['total_assets']
        total_liabilities = net_worth_data['total_liabilities']

        # Calculate true net worth: Assets + Cash Flow - Liabilities
        net_worth = total_assets + cash_flow - total_liabilities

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

        # --- Cumulative Net Worth Chart ---
        self.ax_networth.clear()
        self.ax_networth.set_facecolor("#1e1e1e")

        try:
            # Get transactions and calculate cash flow
            df_sorted = df.sort_values("date").copy()
            df_sorted["net"] = df_sorted.apply(
                lambda x: x["amount"] if x["type"] == "Income" else (
                    -x["amount"] if x["type"] == "Expense" else x["amount"]
                ),
                axis=1
            )

            # Get assets and liabilities timeline
            assets_liabilities_df = self.transaction_manager.get_assets_liabilities_timeline()

            # Create a combined timeline
            combined_data = []

            # Add transactions
            for _, row in df_sorted.iterrows():
                combined_data.append({
                    'date': row['date'],
                    'cash_flow': row['net'],
                    'asset': 0,
                    'liability': 0
                })

            # Add assets and liabilities
            for _, row in assets_liabilities_df.iterrows():
                if row['type'] == 'asset':
                    combined_data.append({
                        'date': row['date'],
                        'cash_flow': 0,
                        'asset': row['amount'],
                        'liability': 0
                    })
                else:  # liability
                    combined_data.append({
                        'date': row['date'],
                        'cash_flow': 0,
                        'asset': 0,
                        'liability': row['amount']
                    })

            if combined_data:
                # Create combined DataFrame and sort by date
                combined_df = pd.DataFrame(combined_data).sort_values('date')

                # Group by date to get net totals for each day
                combined_df = combined_df.groupby('date').agg({
                    'cash_flow': 'sum',
                    'asset': 'sum',
                    'liability': 'sum'
                }).reset_index()

                # Calculate cumulative values
                combined_df['cumulative_cash'] = combined_df['cash_flow'].cumsum()
                combined_df['cumulative_assets'] = combined_df['asset'].cumsum()
                combined_df['cumulative_liabilities'] = combined_df['liability'].cumsum()

                # Net worth = Cash Flow + Assets - Liabilities
                combined_df['net_worth'] = (combined_df['cumulative_cash'] +
                                           combined_df['cumulative_assets'] -
                                           combined_df['cumulative_liabilities'])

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
                # No combined data, just plot cash flow
                df_sorted["cumulative"] = df_sorted["net"].cumsum()
                line_color = "cyan" if df_sorted["cumulative"].iloc[-1] >= 0 else "red"
                self.ax_networth.plot(
                    df_sorted["date"],
                    df_sorted["cumulative"],
                    color=line_color,
                    linewidth=2,
                    alpha=0.9
                )
                self.ax_networth.fill_between(
                    df_sorted["date"],
                    df_sorted["cumulative"],
                    0,
                    alpha=0.2,
                    color=line_color
                )

            # Formatting
            self.ax_networth.set_title(
                "Cumulative Net Worth Over Time",
                fontsize=12,
                fontweight="bold",
                color="white",
                pad=10
            )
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
            self.logger.error(f"Error updating net worth chart: {e}")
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
        """Apply time-based filter to dataframe"""
        filter_value = self.month_filter.get()
        
        if filter_value == "All":
            return df
        
        today = pd.Timestamp.now()
        if filter_value == "Last Month":
            cutoff = today - pd.DateOffset(months=1)
        elif filter_value == "Last 3 Months":
            cutoff = today - pd.DateOffset(months=3)
        elif filter_value == "Last 6 Months":
            cutoff = today - pd.DateOffset(months=6)
        elif filter_value == "YTD":
            cutoff = pd.Timestamp(today.year, 1, 1)
        else:
            return df
        
        return df[df["date"] >= cutoff]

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