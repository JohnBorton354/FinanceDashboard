"""
Forecast Tab - Retirement/Net Worth Planner
Projects future net worth based on current assets, liabilities, and planned contributions.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.ticker import FuncFormatter
import pandas as pd
import numpy as np
from datetime import datetime
from dateutil.relativedelta import relativedelta
from typing import Callable
from Logger import Logger


class ForecastTab:
    """Handles retirement/net worth forecasting interface"""

    def __init__(self, parent_notebook, data_manager, refresh_callback: Callable):
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        self.parent_notebook = parent_notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback

        # Create the tab frame
        self.frame = ttk.Frame(parent_notebook)
        parent_notebook.add(self.frame, text="Forecast")

        # Store contribution entries for each asset
        self.contribution_entries = {}
        self.rate_entries = {}
        self.asset_data = []

        # Store hover annotation and event connection
        self.hover_annotation = None
        self.hover_cid = None
        self.forecast_dates = []
        self.forecast_values = []
        self.asset_projections = {}  # Store individual asset projections for tooltips

        # Create the interface
        self._create_layout()

        # Initial update
        self.refresh_data()

    def _create_layout(self):
        """Create the main layout with controls, asset list, and chart"""
        # Main paned window
        main_paned = ttk.PanedWindow(self.frame, orient='horizontal')
        main_paned.pack(fill='both', expand=True, padx=5, pady=5)

        # Left panel: Controls and asset configuration
        left_panel = ttk.Frame(main_paned)
        main_paned.add(left_panel, weight=1)

        # Right panel: Chart
        right_panel = ttk.Frame(main_paned)
        main_paned.add(right_panel, weight=2)

        # === LEFT PANEL ===
        # Forecast settings
        settings_frame = ttk.LabelFrame(left_panel, text="Forecast Settings", padding=10)
        settings_frame.pack(fill='x', padx=5, pady=5)

        # Forecast period
        period_frame = ttk.Frame(settings_frame)
        period_frame.pack(fill='x', pady=2)
        ttk.Label(period_frame, text="Forecast Period:").pack(side='left')
        self.forecast_years_var = tk.StringVar(value="30")
        years_combo = ttk.Combobox(period_frame, textvariable=self.forecast_years_var,
                                   values=["5", "10", "15", "20", "25", "30", "40"],
                                   state='readonly', width=8)
        years_combo.pack(side='left', padx=5)
        ttk.Label(period_frame, text="years").pack(side='left')
        years_combo.bind('<<ComboboxSelected>>', lambda e: self._update_forecast())

        # Inflation rate
        inflation_frame = ttk.Frame(settings_frame)
        inflation_frame.pack(fill='x', pady=2)
        ttk.Label(inflation_frame, text="Inflation Rate:").pack(side='left')
        self.inflation_var = tk.StringVar(value="2.5")
        inflation_entry = ttk.Entry(inflation_frame, textvariable=self.inflation_var, width=8)
        inflation_entry.pack(side='left', padx=5)
        ttk.Label(inflation_frame, text="%").pack(side='left')
        inflation_entry.bind('<KeyRelease>', lambda e: self._update_forecast())

        # Update button
        ttk.Button(settings_frame, text="Update Forecast",
                   command=self._update_forecast).pack(pady=10)

        # Assets/Liabilities configuration
        assets_frame = ttk.LabelFrame(left_panel, text="Monthly Contributions", padding=5)
        assets_frame.pack(fill='both', expand=True, padx=5, pady=5)

        # Create scrollable frame for assets
        canvas = tk.Canvas(assets_frame, highlightthickness=0)
        scrollbar = ttk.Scrollbar(assets_frame, orient='vertical', command=canvas.yview)
        self.assets_container = ttk.Frame(canvas)

        self.assets_container.bind(
            '<Configure>',
            lambda e: canvas.configure(scrollregion=canvas.bbox('all'))
        )

        canvas.create_window((0, 0), window=self.assets_container, anchor='nw')
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Bind mousewheel
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)

        # === RIGHT PANEL ===
        chart_frame = ttk.LabelFrame(right_panel, text="Net Worth Projection", padding=5)
        chart_frame.pack(fill='both', expand=True, padx=5, pady=5)

        # Create matplotlib figure
        self.fig, self.ax = plt.subplots(figsize=(10, 6))
        self.fig.patch.set_facecolor("#1e1e1e")
        self.ax.set_facecolor("#1e1e1e")

        self.canvas = FigureCanvasTkAgg(self.fig, chart_frame)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

        # Summary section below chart
        summary_frame = ttk.Frame(right_panel)
        summary_frame.pack(fill='x', padx=5, pady=5)

        self.summary_labels = {}
        summaries = [
            ("current_net_worth", "Current Net Worth:"),
            ("projected_net_worth", "Projected Net Worth:"),
            ("total_contributions", "Total Contributions:"),
            ("total_growth", "Total Growth:")
        ]

        for i, (key, label) in enumerate(summaries):
            frame = ttk.Frame(summary_frame)
            frame.pack(side='left', expand=True, padx=10)
            ttk.Label(frame, text=label, font=("Arial", 9)).pack()
            self.summary_labels[key] = ttk.Label(frame, text="$0", font=("Arial", 11, "bold"))
            self.summary_labels[key].pack()

    def _populate_assets_list(self):
        """Populate the assets configuration list"""
        # Clear existing entries
        for widget in self.assets_container.winfo_children():
            widget.destroy()
        self.contribution_entries.clear()
        self.rate_entries.clear()
        self.asset_data = []
        self.asset_projections = {}

        # Get all assets
        investments = self.data_manager.get_investments_df()
        savings = self.data_manager.get_savings_accounts_df()
        loans = self.data_manager.get_loans_df()

        row = 0

        # Section: Investments
        if not investments.empty:
            ttk.Label(self.assets_container, text="INVESTMENTS",
                      font=("Arial", 10, "bold")).grid(row=row, column=0, columnspan=3,
                                                        sticky='w', pady=(10, 5))
            row += 1

            for _, inv in investments.iterrows():
                self._add_asset_row(row, inv['id'], inv['name'], 'investment',
                                   inv['current_value'], inv.get('return_rate', 7))
                row += 1

        # Section: Savings
        if not savings.empty:
            ttk.Label(self.assets_container, text="SAVINGS",
                      font=("Arial", 10, "bold")).grid(row=row, column=0, columnspan=3,
                                                        sticky='w', pady=(10, 5))
            row += 1

            for _, sav in savings.iterrows():
                self._add_asset_row(row, sav['id'], sav['name'], 'savings',
                                   sav['balance'], sav.get('interest_rate', 4))
                row += 1

        # Section: Loans (negative)
        if not loans.empty:
            ttk.Label(self.assets_container, text="LOANS",
                      font=("Arial", 10, "bold")).grid(row=row, column=0, columnspan=3,
                                                        sticky='w', pady=(10, 5))
            row += 1

            for _, loan in loans.iterrows():
                self._add_asset_row(row, loan['id'], loan['name'], 'loan',
                                   -loan['remaining_balance'], loan.get('interest_rate', 5),
                                   default_contribution=loan.get('monthly_payment', 0))
                row += 1

        # If no assets
        if investments.empty and savings.empty and loans.empty:
            ttk.Label(self.assets_container,
                      text="No assets or loans found.\nAdd some in the Assets tab.",
                      font=("Arial", 10)).grid(row=0, column=0, pady=20)

    def _add_asset_row(self, row, asset_id, name, asset_type, current_value, rate, default_contribution=0):
        """Add a row for an asset with contribution and rate inputs"""
        # Asset info
        color = self._get_type_color(asset_type)

        # Color indicator
        color_label = tk.Label(self.assets_container, text="  ", bg=color, width=2)
        color_label.grid(row=row, column=0, padx=(5, 2), pady=2)

        # Name and current value
        info_frame = ttk.Frame(self.assets_container)
        info_frame.grid(row=row, column=1, sticky='w', padx=5, pady=2)

        ttk.Label(info_frame, text=name, font=("Arial", 9, "bold")).pack(anchor='w')
        value_text = f"${current_value:,.0f}"
        ttk.Label(info_frame, text=value_text, font=("Arial", 8)).pack(anchor='w')

        # Rate entry
        rate_frame = ttk.Frame(self.assets_container)
        rate_frame.grid(row=row, column=2, padx=5, pady=2)

        ttk.Label(rate_frame, text="Rate:").pack(side='left')
        rate_var = tk.StringVar(value=f"{rate:.2f}")
        rate_entry = ttk.Entry(rate_frame, textvariable=rate_var, width=6)
        rate_entry.pack(side='left', padx=2)
        ttk.Label(rate_frame, text="%").pack(side='left')

        # Store original rate for comparison
        original_rate = rate

        def on_rate_change(event):
            try:
                new_rate = float(rate_var.get())
                if abs(new_rate - original_rate) > 0.001:
                    self._confirm_rate_change(asset_id, name, asset_type, original_rate, new_rate, rate_var)
            except ValueError:
                pass

        rate_entry.bind('<FocusOut>', on_rate_change)
        rate_entry.bind('<Return>', on_rate_change)

        # Monthly contribution entry
        contrib_frame = ttk.Frame(self.assets_container)
        contrib_frame.grid(row=row, column=3, padx=5, pady=2)

        ttk.Label(contrib_frame, text="$/mo:").pack(side='left')
        contrib_var = tk.StringVar(value=str(int(default_contribution)))
        contrib_entry = ttk.Entry(contrib_frame, textvariable=contrib_var, width=8)
        contrib_entry.pack(side='left', padx=2)
        contrib_entry.bind('<KeyRelease>', lambda e: self._update_forecast())

        # Store reference
        key = f"{asset_type}_{asset_id}"
        self.contribution_entries[key] = contrib_var
        self.rate_entries[key] = rate_var
        self.asset_data.append({
            'id': asset_id,
            'name': name,
            'type': asset_type,
            'current_value': current_value,
            'rate': rate,
            'rate_var': rate_var,
            'contribution_var': contrib_var
        })

    def _get_type_color(self, asset_type):
        """Get color for asset type"""
        colors = {
            'investment': '#4CAF50',  # Green
            'savings': '#2196F3',     # Blue
            'loan': '#F44336',        # Red
            'possession': '#FF9800'   # Orange
        }
        return colors.get(asset_type, '#9E9E9E')

    def _confirm_rate_change(self, asset_id, name, asset_type, old_rate, new_rate, rate_var):
        """Confirm and save rate change to database"""
        result = messagebox.askyesno(
            "Confirm Rate Change",
            f"Change {name}'s rate from {old_rate:.2f}% to {new_rate:.2f}%?\n\n"
            "This will update the rate in the database.",
            parent=self.frame
        )

        if result:
            # Update database based on asset type
            try:
                if asset_type == 'investment':
                    self.data_manager.update_investment(asset_id, return_rate=new_rate)
                elif asset_type == 'savings':
                    self.data_manager.update_savings_account(asset_id, interest_rate=new_rate)
                elif asset_type == 'loan':
                    self.data_manager.update_loan(asset_id, interest_rate=new_rate)

                # Update the asset_data entry
                for asset in self.asset_data:
                    if asset['id'] == asset_id and asset['type'] == asset_type:
                        asset['rate'] = new_rate
                        break

                # Refresh forecast
                self._update_forecast()
                self.refresh_callback()

            except Exception as e:
                messagebox.showerror("Error", f"Failed to update rate: {e}", parent=self.frame)
                rate_var.set(f"{old_rate:.2f}")
        else:
            # Revert to original rate
            rate_var.set(f"{old_rate:.2f}")

    def _update_forecast(self):
        """Calculate and update the forecast chart"""
        self.ax.clear()
        self.ax.set_facecolor("#1e1e1e")

        if not self.asset_data:
            self.ax.text(0.5, 0.5, "No assets to forecast",
                        ha='center', va='center', fontsize=12, color='wheat',
                        transform=self.ax.transAxes)
            self.canvas.draw()
            return

        try:
            years = int(self.forecast_years_var.get())
            inflation = float(self.inflation_var.get()) / 100
        except ValueError:
            years = 30
            inflation = 0.025

        months = years * 12
        dates = [datetime.now() + relativedelta(months=i) for i in range(months + 1)]

        # Calculate projections for each asset
        projections = {}
        total_projection = np.zeros(months + 1)

        for asset in self.asset_data:
            try:
                monthly_contrib = float(asset['contribution_var'].get() or 0)
            except ValueError:
                monthly_contrib = 0

            # Get rate from rate_var if available, otherwise use stored rate
            try:
                rate = float(asset.get('rate_var', tk.StringVar(value=str(asset['rate']))).get())
            except (ValueError, AttributeError):
                rate = asset['rate']

            # Monthly rate from annual rate
            monthly_rate = rate / 100 / 12

            # Project values
            values = np.zeros(months + 1)
            values[0] = asset['current_value']

            for i in range(1, months + 1):
                if asset['type'] == 'loan':
                    # Loans: reduce by payment, increase by interest
                    interest = abs(values[i-1]) * monthly_rate
                    values[i] = values[i-1] + interest + monthly_contrib
                    # Cap at 0 (paid off)
                    if values[i] > 0:
                        values[i] = 0
                else:
                    # Assets: grow by interest, add contributions
                    values[i] = values[i-1] * (1 + monthly_rate) + monthly_contrib

            projections[asset['name']] = {
                'values': values,
                'type': asset['type'],
                'color': self._get_type_color(asset['type'])
            }
            total_projection += values

        # Store projections for tooltip display
        self.asset_projections = projections

        # Plot stacked areas
        # Sort by type for better visualization
        sorted_assets = sorted(projections.items(),
                              key=lambda x: ('loan' in x[1]['type'], x[0]))

        # Separate positive and negative for stacking
        positive_stack = np.zeros(months + 1)
        negative_stack = np.zeros(months + 1)

        lines = []
        labels = []

        for name, data in sorted_assets:
            values = data['values']
            color = data['color']

            if data['type'] == 'loan':
                # Plot loans as negative area
                line = self.ax.fill_between(dates, negative_stack, negative_stack + values,
                                           alpha=0.7, color=color, label=name)
                negative_stack += values
            else:
                # Plot assets as positive area
                line = self.ax.fill_between(dates, positive_stack, positive_stack + values,
                                           alpha=0.7, color=color, label=name)
                positive_stack += values

            lines.append(line)
            labels.append(name)

        # Plot net worth line
        net_line, = self.ax.plot(dates, total_projection, 'white', linewidth=2,
                                 label='Net Worth', linestyle='--')

        # Add zero line
        self.ax.axhline(y=0, color='gray', linestyle='-', linewidth=0.5, alpha=0.5)

        # Styling
        self.ax.set_title(f"{years}-Year Net Worth Projection",
                         fontsize=12, fontweight='bold', color='white', pad=10)
        self.ax.set_xlabel("Date", color='wheat', fontsize=10)
        self.ax.set_ylabel("Value ($)", color='wheat', fontsize=10)
        self.ax.tick_params(colors='wheat', labelsize=9)
        self.ax.grid(True, alpha=0.3, color='gray', linestyle='--')

        for spine in self.ax.spines.values():
            spine.set_color('wheat')

        # Currency formatter
        def currency_fmt(x, p):
            if abs(x) >= 1e6:
                return f'${x/1e6:.1f}M'
            elif abs(x) >= 1e3:
                return f'${x/1e3:.0f}K'
            return f'${x:.0f}'
        self.ax.yaxis.set_major_formatter(FuncFormatter(currency_fmt))

        # Legend
        self.ax.legend(loc='upper left', facecolor='#2e2e2e', edgecolor='wheat',
                      labelcolor='wheat', fontsize=8)

        # Store data for hover tooltips
        self.forecast_dates = dates
        self.forecast_values = total_projection

        # Create hover annotation (hidden initially)
        if self.hover_annotation is not None:
            self.hover_annotation.remove()
        self.hover_annotation = self.ax.annotate(
            "", xy=(0, 0), xytext=(20, 20),
            textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", facecolor='#2e2e2e', edgecolor='wheat', alpha=0.95),
            color='white', fontsize=8, family='monospace',
            visible=False
        )

        # Disconnect old event handler if exists
        if self.hover_cid is not None:
            self.fig.canvas.mpl_disconnect(self.hover_cid)

        # Connect new hover event
        self.hover_cid = self.fig.canvas.mpl_connect('motion_notify_event', self._on_hover)

        self.fig.tight_layout()
        self.canvas.draw()

        # Update summary
        current_net = sum(a['current_value'] for a in self.asset_data)
        projected_net = total_projection[-1]
        total_contrib = sum(
            float(a['contribution_var'].get() or 0) * months
            for a in self.asset_data
        )
        total_growth = projected_net - current_net - total_contrib

        self.summary_labels['current_net_worth'].config(
            text=f"${current_net:,.0f}",
            foreground='green' if current_net >= 0 else 'red'
        )
        self.summary_labels['projected_net_worth'].config(
            text=f"${projected_net:,.0f}",
            foreground='green' if projected_net >= 0 else 'red'
        )
        self.summary_labels['total_contributions'].config(
            text=f"${total_contrib:,.0f}",
            foreground='cyan'
        )
        self.summary_labels['total_growth'].config(
            text=f"${total_growth:,.0f}",
            foreground='lime' if total_growth >= 0 else 'red'
        )

    def _on_hover(self, event):
        """Handle mouse hover to show tooltips with net worth and asset breakdown"""
        if event.inaxes != self.ax or not self.forecast_dates:
            if self.hover_annotation and self.hover_annotation.get_visible():
                self.hover_annotation.set_visible(False)
                self.canvas.draw_idle()
            return

        # Find closest data point
        if event.xdata is None:
            return

        # Convert x position to index
        try:
            from matplotlib.dates import num2date
            hover_date = num2date(event.xdata)

            # Find closest date index
            min_dist = float('inf')
            closest_idx = 0
            for i, d in enumerate(self.forecast_dates):
                dist = abs((d - hover_date.replace(tzinfo=None)).total_seconds())
                if dist < min_dist:
                    min_dist = dist
                    closest_idx = i

            # Only show if reasonably close (within 30 days)
            if min_dist < 30 * 24 * 3600:
                date = self.forecast_dates[closest_idx]
                net_worth = self.forecast_values[closest_idx]

                # Build tooltip text with asset breakdown
                lines = [f"{date.strftime('%b %Y')}"]
                lines.append(f"Net Worth: ${net_worth:,.0f}")
                lines.append("─" * 20)

                # Add individual asset values
                if self.asset_projections:
                    for name, data in self.asset_projections.items():
                        value = data['values'][closest_idx]
                        if abs(value) >= 1:  # Only show non-zero values
                            lines.append(f"{name}: ${value:,.0f}")

                tooltip_text = "\n".join(lines)

                self.hover_annotation.xy = (event.xdata, event.ydata)
                self.hover_annotation.set_text(tooltip_text)
                self.hover_annotation.set_visible(True)
                self.canvas.draw_idle()
            else:
                self.hover_annotation.set_visible(False)
                self.canvas.draw_idle()
        except Exception:
            pass

    def refresh_data(self):
        """Refresh asset data and update forecast"""
        self._populate_assets_list()
        self._update_forecast()
