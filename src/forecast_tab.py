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
        self.forecast_values_real = []  # Store real (non-adjusted) values for tooltip
        self.inflation_multipliers = []
        self.asset_projections = {}  # Store individual asset projections for tooltips
        self.withdrawal_projection = []  # Store withdrawal amounts for retirement
        self.retirement_enabled = False
        self.months_to_retirement = 0
        self.end_month = 0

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

        # Scale contributions with inflation checkbox
        self.scale_contributions_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(settings_frame, text="Scale contributions with inflation",
                       variable=self.scale_contributions_var,
                       command=self._update_forecast).pack(anchor='w', pady=2)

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

        # Retirement allocation section
        retirement_frame = ttk.LabelFrame(left_panel, text="Retirement Allocation", padding=5)
        retirement_frame.pack(fill='x', padx=5, pady=5)

        # Enable checkbox
        self.retirement_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(retirement_frame, text="Enable Retirement Simulation",
                       variable=self.retirement_enabled_var,
                       command=self._update_forecast).pack(anchor='w')

        # Current age
        age_frame = ttk.Frame(retirement_frame)
        age_frame.pack(fill='x', pady=2)
        ttk.Label(age_frame, text="Current Age:").pack(side='left')
        self.current_age_var = tk.StringVar(value="30")
        current_age_entry = ttk.Entry(age_frame, textvariable=self.current_age_var, width=6)
        current_age_entry.pack(side='left', padx=5)
        current_age_entry.bind('<KeyRelease>', lambda e: self._update_forecast())

        # Retirement age
        retire_frame = ttk.Frame(retirement_frame)
        retire_frame.pack(fill='x', pady=2)
        ttk.Label(retire_frame, text="Retirement Age:").pack(side='left')
        self.retirement_age_var = tk.StringVar(value="65")
        retire_age_entry = ttk.Entry(retire_frame, textvariable=self.retirement_age_var, width=6)
        retire_age_entry.pack(side='left', padx=5)
        retire_age_entry.bind('<KeyRelease>', lambda e: self._update_forecast())

        # Monthly withdrawal
        withdraw_frame = ttk.Frame(retirement_frame)
        withdraw_frame.pack(fill='x', pady=2)
        ttk.Label(withdraw_frame, text="Monthly Withdrawal:").pack(side='left')
        ttk.Label(withdraw_frame, text="$").pack(side='left')
        self.monthly_withdrawal_var = tk.StringVar(value="5000")
        withdraw_entry = ttk.Entry(withdraw_frame, textvariable=self.monthly_withdrawal_var, width=8)
        withdraw_entry.pack(side='left', padx=2)
        withdraw_entry.bind('<KeyRelease>', lambda e: self._update_forecast())

        # Save button at bottom of left panel
        save_frame = ttk.Frame(left_panel)
        save_frame.pack(fill='x', padx=5, pady=10)
        ttk.Button(save_frame, text="Save Settings",
                   command=self._save_forecast_settings).pack(fill='x')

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

        # Count items per type for color shading
        type_counts = {
            'investment': len(investments) if not investments.empty else 0,
            'savings': len(savings) if not savings.empty else 0,
            'loan': len(loans) if not loans.empty else 0
        }
        type_indices = {'investment': 0, 'savings': 0, 'loan': 0}

        row = 0

        # Section: Investments
        if not investments.empty:
            ttk.Label(self.assets_container, text="INVESTMENTS",
                      font=("Arial", 10, "bold")).grid(row=row, column=0, columnspan=3,
                                                        sticky='w', pady=(10, 5))
            row += 1

            for _, inv in investments.iterrows():
                contrib = inv.get('monthly_contribution', 0) or 0
                self._add_asset_row(row, inv['id'], inv['name'], 'investment',
                                   inv['current_value'], inv.get('return_rate', 7),
                                   default_contribution=contrib,
                                   type_index=type_indices['investment'],
                                   type_count=type_counts['investment'])
                type_indices['investment'] += 1
                row += 1

        # Section: Savings
        if not savings.empty:
            ttk.Label(self.assets_container, text="SAVINGS",
                      font=("Arial", 10, "bold")).grid(row=row, column=0, columnspan=3,
                                                        sticky='w', pady=(10, 5))
            row += 1

            for _, sav in savings.iterrows():
                contrib = sav.get('monthly_contribution', 0) or 0
                self._add_asset_row(row, sav['id'], sav['name'], 'savings',
                                   sav['balance'], sav.get('interest_rate', 4),
                                   default_contribution=contrib,
                                   type_index=type_indices['savings'],
                                   type_count=type_counts['savings'])
                type_indices['savings'] += 1
                row += 1

        # Section: Loans (negative)
        if not loans.empty:
            ttk.Label(self.assets_container, text="LOANS",
                      font=("Arial", 10, "bold")).grid(row=row, column=0, columnspan=3,
                                                        sticky='w', pady=(10, 5))
            row += 1

            for _, loan in loans.iterrows():
                contrib = loan.get('monthly_contribution', 0) or loan.get('monthly_payment', 0) or 0
                # Use effective balance with accrued interest
                effective_balance = self.data_manager.get_loan_effective_balance(loan['id'])
                self._add_asset_row(row, loan['id'], loan['name'], 'loan',
                                   -effective_balance, loan.get('interest_rate', 5),
                                   default_contribution=contrib,
                                   type_index=type_indices['loan'],
                                   type_count=type_counts['loan'])
                type_indices['loan'] += 1
                row += 1

        # If no assets
        if investments.empty and savings.empty and loans.empty:
            ttk.Label(self.assets_container,
                      text="No assets or loans found.\nAdd some in the Assets tab.",
                      font=("Arial", 10)).grid(row=0, column=0, pady=20)

    def _add_asset_row(self, row, asset_id, name, asset_type, current_value, rate,
                       default_contribution=0, type_index=0, type_count=1):
        """Add a row for an asset with contribution and rate inputs"""
        # Asset info - get color with shade variation
        color = self._get_type_color(asset_type, type_index, type_count)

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
            'contribution_var': contrib_var,
            'color': color,
            'type_index': type_index,
            'type_count': type_count
        })

    def _get_type_color(self, asset_type, type_index=0, type_count=1):
        """Get color for asset type with shade variation for multiple items"""
        # Base colors (HSL-friendly hex values)
        base_colors = {
            'investment': (76, 175, 80),    # Green RGB
            'savings': (33, 150, 243),      # Blue RGB
            'loan': (244, 67, 54),          # Red RGB
            'possession': (255, 152, 0)     # Orange RGB
        }

        base = base_colors.get(asset_type, (158, 158, 158))

        if type_count <= 1:
            return f'#{base[0]:02x}{base[1]:02x}{base[2]:02x}'

        # Create shade variation: lighter for earlier indices, darker for later
        # Range from +40 (lighter) to -40 (darker)
        shade_range = 80
        shade_offset = int(shade_range * (0.5 - type_index / (type_count - 1))) if type_count > 1 else 0

        # Apply shade offset while clamping to valid RGB range
        r = max(0, min(255, base[0] + shade_offset))
        g = max(0, min(255, base[1] + shade_offset))
        b = max(0, min(255, base[2] + shade_offset))

        return f'#{r:02x}{g:02x}{b:02x}'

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

    def _save_forecast_settings(self):
        """Save all monthly contributions and rates to the database"""
        saved_count = 0
        errors = []

        for asset in self.asset_data:
            try:
                # Get current values from entries
                monthly_contrib = float(asset['contribution_var'].get() or 0)
                rate = float(asset['rate_var'].get() or asset['rate'])

                if asset['type'] == 'investment':
                    success = self.data_manager.update_investment(
                        asset['id'],
                        return_rate=rate,
                        monthly_contribution=monthly_contrib
                    )
                elif asset['type'] == 'savings':
                    success = self.data_manager.update_savings_account(
                        asset['id'],
                        interest_rate=rate,
                        monthly_contribution=monthly_contrib
                    )
                elif asset['type'] == 'loan':
                    success = self.data_manager.update_loan(
                        asset['id'],
                        interest_rate=rate,
                        monthly_contribution=monthly_contrib
                    )
                else:
                    success = False

                if success:
                    saved_count += 1
                else:
                    errors.append(asset['name'])

            except ValueError as e:
                errors.append(f"{asset['name']}: Invalid value")
            except Exception as e:
                errors.append(f"{asset['name']}: {str(e)}")

        # Show result message
        if errors:
            messagebox.showwarning(
                "Partial Save",
                f"Saved {saved_count} items.\n\nErrors:\n" + "\n".join(errors),
                parent=self.frame
            )
        else:
            messagebox.showinfo(
                "Settings Saved",
                f"Successfully saved settings for {saved_count} items.",
                parent=self.frame
            )

        # Refresh to ensure UI matches database
        self.refresh_callback()

    def _update_forecast(self):
        """Calculate and update the forecast chart"""
        # Remove old hover annotation if it exists (it's a figure text, not an axes artist)
        if self.hover_annotation is not None:
            try:
                self.hover_annotation.remove()
            except (ValueError, AttributeError):
                pass
        self.hover_annotation = None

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

        # Get retirement settings
        retirement_enabled = self.retirement_enabled_var.get()
        try:
            current_age = int(self.current_age_var.get())
            retirement_age = int(self.retirement_age_var.get())
            monthly_withdrawal = float(self.monthly_withdrawal_var.get())
        except ValueError:
            current_age = 30
            retirement_age = 65
            monthly_withdrawal = 5000

        # Calculate months until retirement
        months_to_retirement = max(0, (retirement_age - current_age) * 12)

        # When retirement is enabled, extend to age 120 (we'll trim later if net worth hits 0)
        if retirement_enabled:
            max_age = 120
            months = (max_age - current_age) * 12
        else:
            months = years * 12

        dates = [datetime.now() + relativedelta(months=i) for i in range(months + 1)]

        # Calculate monthly inflation rate
        monthly_inflation = inflation / 12

        # Inflation factors: used to convert adjusted values back to nominal for tooltip
        # Factor > 1 means future nominal dollars are worth less
        inflation_multipliers = np.array([(1 + monthly_inflation) ** i for i in range(months + 1)])

        # Check if contributions should scale with inflation
        scale_contributions = self.scale_contributions_var.get()

        # Calculate projections for each asset using REAL (inflation-adjusted) rates
        # All values are in "today's dollars" throughout
        projections = {}
        total_projection_adjusted = np.zeros(months + 1)

        for asset in self.asset_data:
            try:
                monthly_contrib_base = float(asset['contribution_var'].get() or 0)
            except ValueError:
                monthly_contrib_base = 0

            # Get nominal rate from rate_var if available, otherwise use stored rate
            try:
                nominal_rate = float(asset.get('rate_var', tk.StringVar(value=str(asset['rate']))).get())
            except (ValueError, AttributeError):
                nominal_rate = asset['rate']

            # Convert nominal rate to real rate (inflation-adjusted)
            # Real rate = (1 + nominal) / (1 + inflation) - 1
            annual_real_rate = ((1 + nominal_rate / 100) / (1 + inflation)) - 1
            monthly_real_rate = annual_real_rate / 12

            # For loans, the real rate is also adjusted (debt grows slower in real terms)
            if asset['type'] == 'loan':
                loan_nominal_rate = nominal_rate / 100
                loan_real_rate = ((1 + loan_nominal_rate) / (1 + inflation)) - 1
                monthly_real_rate = loan_real_rate / 12

            # Project values in inflation-adjusted (today's dollars) terms
            adjusted_values = np.zeros(months + 1)
            adjusted_values[0] = asset['current_value']  # Current value is already in today's dollars

            for i in range(1, months + 1):
                # Calculate contribution for this month
                # If scaling with inflation: contribution grows with inflation, so in today's dollars
                # it's the same each month. If NOT scaling: fixed nominal contribution, which means
                # in today's dollars it decreases over time
                if scale_contributions:
                    # Contribution scales with inflation - same purchasing power each month
                    monthly_contrib = monthly_contrib_base
                else:
                    # Fixed nominal contribution - divide by inflation to get today's dollars
                    monthly_contrib = monthly_contrib_base / inflation_multipliers[i]

                if asset['type'] == 'loan':
                    # Loans: reduce by payment, increase by real interest
                    real_interest = adjusted_values[i-1] * monthly_real_rate
                    adjusted_values[i] = adjusted_values[i-1] + real_interest + monthly_contrib
                    # Cap at 0 (paid off)
                    if adjusted_values[i] > 0:
                        adjusted_values[i] = 0
                else:
                    # Assets: grow by real interest, add contributions (in today's dollars)
                    adjusted_values[i] = adjusted_values[i-1] * (1 + monthly_real_rate) + monthly_contrib

            # Calculate nominal values for tooltip display (convert from today's $ to future $)
            nominal_values = adjusted_values * inflation_multipliers

            projections[asset['name']] = {
                'values': nominal_values,  # Nominal values for tooltip
                'adjusted_values': adjusted_values,  # Inflation-adjusted (today's $) for everything else
                'type': asset['type'],
                'color': asset.get('color', self._get_type_color(asset['type'])),
                'real_rate': annual_real_rate * 100  # Store real rate for retirement calc
            }
            total_projection_adjusted += adjusted_values

        # Calculate retirement withdrawals if enabled
        # All calculations in inflation-adjusted (today's $) terms
        withdrawal_projection = np.zeros(months + 1)  # Nominal withdrawals
        withdrawal_real = np.zeros(months + 1)  # Real withdrawals (today's dollars)
        net_worth_adjusted = total_projection_adjusted.copy()
        end_month = months  # Track where to end the chart

        if retirement_enabled and months_to_retirement < months:
            # Build list of non-loan assets sorted by REAL interest rate (lowest first)
            # This prioritizes depleting low-growth assets before high-growth ones
            retirement_assets = []
            for asset in self.asset_data:
                if asset['type'] != 'loan':
                    # Get the inflation-adjusted value at retirement start
                    initial_value = projections[asset['name']]['adjusted_values'][months_to_retirement]
                    if initial_value > 0:
                        # Get the real rate we calculated earlier
                        real_rate = projections[asset['name']]['real_rate']
                        retirement_assets.append({
                            'name': asset['name'],
                            'real_rate': real_rate,
                            'monthly_real_rate': real_rate / 100 / 12,
                            'balance': initial_value  # In today's dollars
                        })

            # Sort by real interest rate (lowest first - deplete these first)
            retirement_assets.sort(key=lambda x: x['real_rate'])

            # Track which asset we're currently withdrawing from
            current_asset_idx = 0

            # Simulate withdrawals starting at retirement
            # monthly_withdrawal is in TODAY'S dollars - we maintain purchasing power
            # So the nominal withdrawal amount increases with inflation each month
            for i in range(months_to_retirement, months + 1):
                if i == months_to_retirement:
                    # Initialize with starting balances
                    net_worth_adjusted[i] = total_projection_adjusted[i]
                else:
                    # First, apply REAL interest growth to all remaining assets
                    for asset in retirement_assets:
                        if asset['balance'] > 0:
                            asset['balance'] *= (1 + asset['monthly_real_rate'])

                    # Calculate the inflation-adjusted withdrawal for this specific month
                    # monthly_withdrawal is in today's dollars, but we need to withdraw
                    # the equivalent purchasing power, which means more nominal dollars over time
                    # Since balances are in today's dollars, we withdraw monthly_withdrawal directly
                    # The nominal amount withdrawn = monthly_withdrawal * inflation_multipliers[i]
                    real_withdrawal = monthly_withdrawal  # In today's dollars

                    # Withdraw from lowest-rate asset first
                    remaining_withdrawal = real_withdrawal
                    while remaining_withdrawal > 0 and current_asset_idx < len(retirement_assets):
                        current_asset = retirement_assets[current_asset_idx]

                        if current_asset['balance'] >= remaining_withdrawal:
                            # This asset can cover the full withdrawal
                            current_asset['balance'] -= remaining_withdrawal
                            remaining_withdrawal = 0
                        else:
                            # This asset is depleted, take what's left and move to next
                            remaining_withdrawal -= current_asset['balance']
                            current_asset['balance'] = 0
                            current_asset_idx += 1

                    # Calculate total remaining net worth (in today's dollars)
                    total_assets = sum(a['balance'] for a in retirement_assets)
                    # Add back any loan balances (they're negative, in adjusted values)
                    for name, data in projections.items():
                        if data['type'] == 'loan':
                            total_assets += data['adjusted_values'][i]

                    net_worth_adjusted[i] = total_assets
                    # Store the actual withdrawal made this month (in today's dollars)
                    actual_withdrawal_real = real_withdrawal - remaining_withdrawal
                    # Store real withdrawal (today's dollars) for consistent plotting
                    withdrawal_real[i] = actual_withdrawal_real
                    # Store nominal withdrawal (inflation-adjusted for this month)
                    withdrawal_projection[i] = actual_withdrawal_real * inflation_multipliers[i]

                    # Update individual asset projections with actual depleted values
                    for asset in retirement_assets:
                        if asset['name'] in projections:
                            # Store adjusted value (today's dollars)
                            projections[asset['name']]['adjusted_values'][i] = asset['balance']
                            # Convert back to nominal for tooltip
                            projections[asset['name']]['values'][i] = asset['balance'] * inflation_multipliers[i]

                    # Check if funds are depleted
                    if total_assets <= 0 or current_asset_idx >= len(retirement_assets):
                        net_worth_adjusted[i] = max(0, total_assets)
                        end_month = i
                        break

            # Trim all arrays to end_month
            if end_month < months:
                dates = dates[:end_month + 1]
                inflation_multipliers = inflation_multipliers[:end_month + 1]
                total_projection_adjusted = total_projection_adjusted[:end_month + 1]
                withdrawal_projection = withdrawal_projection[:end_month + 1]
                withdrawal_real = withdrawal_real[:end_month + 1]
                net_worth_adjusted = net_worth_adjusted[:end_month + 1]
                # Trim projections
                for name in projections:
                    projections[name]['values'] = projections[name]['values'][:end_month + 1]
                    projections[name]['adjusted_values'] = projections[name]['adjusted_values'][:end_month + 1]
                months = end_month

        # Store projections for tooltip display
        self.asset_projections = projections
        self.inflation_multipliers = inflation_multipliers
        self.withdrawal_projection = withdrawal_projection
        self.withdrawal_real = withdrawal_real
        self.retirement_enabled = retirement_enabled
        self.months_to_retirement = months_to_retirement
        self.end_month = end_month

        # Plot stacked areas (using inflation-adjusted values)
        # Sort by type for better visualization
        sorted_assets = sorted(projections.items(),
                              key=lambda x: ('loan' in x[1]['type'], x[0]))

        # Separate positive and negative for stacking
        positive_stack = np.zeros(months + 1)
        negative_stack = np.zeros(months + 1)

        # Track label data for each asset (store bottom and top for center of mass)
        label_data = []

        for name, data in sorted_assets:
            # Use inflation-adjusted values for plotting
            values = data['adjusted_values']
            color = data['color']

            if data['type'] == 'loan':
                # Plot loans as negative area
                bottom = negative_stack.copy()
                top = negative_stack + values
                self.ax.fill_between(dates, bottom, top, alpha=0.7, color=color, label=name)
                negative_stack += values
                label_data.append({'name': name, 'color': color, 'bottom': bottom, 'top': top,
                                  'values': values, 'type': 'loan'})
            else:
                # Plot assets as positive area
                bottom = positive_stack.copy()
                top = positive_stack + values
                self.ax.fill_between(dates, bottom, top, alpha=0.7, color=color, label=name)
                positive_stack += values
                label_data.append({'name': name, 'color': color, 'bottom': bottom, 'top': top,
                                  'values': values, 'type': 'asset'})

        # Add category labels at center of mass with rotation
        from matplotlib.dates import date2num
        for data in label_data:
            values = data['values']
            bottom = data['bottom']
            top = data['top']
            name = data['name']
            color = data['color']

            # Calculate center of mass of the area
            # Weight each x position by the area height at that point
            heights = np.abs(top - bottom)
            total_area = np.sum(heights)
            if total_area < 1000:  # Skip if area too small
                continue

            # Find weighted center x position
            x_indices = np.arange(len(dates))
            weighted_x_idx = int(np.sum(x_indices * heights) / total_area)
            weighted_x_idx = max(1, min(weighted_x_idx, len(dates) - 2))  # Keep away from edges

            # Calculate center y at that x position
            center_y = (bottom[weighted_x_idx] + top[weighted_x_idx]) / 2

            # Only label if the band is thick enough at this point
            band_height = abs(top[weighted_x_idx] - bottom[weighted_x_idx])
            if band_height < 500:  # Skip thin bands
                continue

            # Calculate rotation angle based on the slope of the midline curve
            # Use points before and after to calculate slope
            idx_before = max(0, weighted_x_idx - 5)
            idx_after = min(len(dates) - 1, weighted_x_idx + 5)

            mid_before = (bottom[idx_before] + top[idx_before]) / 2
            mid_after = (bottom[idx_after] + top[idx_after]) / 2

            # Convert to numeric dates for slope calculation
            x_before = date2num(dates[idx_before])
            x_after = date2num(dates[idx_after])

            # Calculate angle in degrees
            if x_after != x_before:
                # Get the figure's aspect ratio for correct angle
                fig_width, fig_height = self.fig.get_size_inches()
                ax_bbox = self.ax.get_position()
                ax_width = ax_bbox.width * fig_width
                ax_height = ax_bbox.height * fig_height

                # Get data ranges
                xlim = self.ax.get_xlim()
                ylim = self.ax.get_ylim()
                x_range = xlim[1] - xlim[0]
                y_range = ylim[1] - ylim[0] if ylim[1] != ylim[0] else 1

                # Calculate slope in display coordinates
                dx_data = x_after - x_before
                dy_data = mid_after - mid_before

                # Convert to display units
                dx_display = (dx_data / x_range) * ax_width
                dy_display = (dy_data / y_range) * ax_height

                angle = np.degrees(np.arctan2(dy_display, dx_display))
            else:
                angle = 0

            # Truncate long names
            display_name = name[:12] + '..' if len(name) > 12 else name

            self.ax.annotate(display_name, (dates[weighted_x_idx], center_y),
                           fontsize=7, color='white',
                           ha='center', va='center', fontweight='bold',
                           rotation=angle, rotation_mode='anchor',
                           bbox=dict(boxstyle='round,pad=0.2', facecolor=color, alpha=0.85))

        # Plot net worth line (with or without withdrawals)
        # All values are already in inflation-adjusted (today's $) terms
        if retirement_enabled and months_to_retirement < months:
            # Plot retirement net worth (already inflation-adjusted)
            net_line, = self.ax.plot(dates, net_worth_adjusted, 'white', linewidth=2,
                                     label='Net Worth', linestyle='--')

            # Add vertical line at retirement
            retirement_date = dates[months_to_retirement] if months_to_retirement < len(dates) else dates[-1]
            self.ax.axvline(x=retirement_date, color='yellow', linestyle=':', linewidth=1.5, alpha=0.8)
            self.ax.annotate('Retirement', (retirement_date, self.ax.get_ylim()[1] * 0.9),
                           fontsize=8, color='yellow', ha='center')

            # Plot cumulative withdrawals in today's dollars (consistent with chart)
            # withdrawal_real is in today's dollars, so cumulative is also in today's dollars
            cumulative_withdrawals_real = np.cumsum(withdrawal_real)
            self.cumulative_withdrawals_real = cumulative_withdrawals_real  # Store for tooltip
            if np.max(cumulative_withdrawals_real) > 0:
                self.ax.plot(dates, cumulative_withdrawals_real, color='orange', linewidth=1.5,
                           linestyle='-.', label="Cumulative Withdrawals (Today's $)", alpha=0.8)
        else:
            net_line, = self.ax.plot(dates, total_projection_adjusted, 'white', linewidth=2,
                                     label='Net Worth', linestyle='--')

        # Add zero line
        self.ax.axhline(y=0, color='gray', linestyle='-', linewidth=0.5, alpha=0.5)

        # Styling
        actual_years = months // 12
        title = f"{actual_years}-Year Net Worth Projection (Inflation Adjusted)"
        if retirement_enabled:
            final_age = current_age + actual_years
            title += f" - Retire at {retirement_age}"
            if end_month < (120 - current_age) * 12:
                title += f" (Depleted at {final_age})"
        self.ax.set_title(title, fontsize=12, fontweight='bold', color='white', pad=10)
        self.ax.set_xlabel("Date", color='wheat', fontsize=10)
        self.ax.set_ylabel("Value (Today's $)", color='wheat', fontsize=10)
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

        # Legend (smaller, positioned to not overlap)
        self.ax.legend(loc='upper left', facecolor='#2e2e2e', edgecolor='wheat',
                      labelcolor='wheat', fontsize=7)

        # Store data for hover tooltips
        # forecast_values = inflation-adjusted (today's $) for chart display
        # forecast_values_real = nominal values for tooltip "Real Net Worth"
        self.forecast_dates = dates
        if retirement_enabled and months_to_retirement < months:
            self.forecast_values = net_worth_adjusted.copy()  # Already inflation-adjusted
            self.forecast_values_real = net_worth_adjusted * inflation_multipliers  # Convert to nominal
        else:
            self.forecast_values = total_projection_adjusted.copy()  # Already inflation-adjusted
            self.forecast_values_real = total_projection_adjusted * inflation_multipliers  # Convert to nominal

        # Create hover annotation (hidden initially)
        # Use figure pixels for positioning so tooltip follows cursor exactly
        self.hover_annotation = self.fig.text(
            0, 0, "",
            fontsize=8, family='monospace', color='white',
            bbox=dict(boxstyle="round,pad=0.5", facecolor='#2e2e2e', edgecolor='wheat', alpha=0.95),
            visible=False, zorder=100
        )

        # Disconnect old event handler if exists
        if self.hover_cid is not None:
            self.fig.canvas.mpl_disconnect(self.hover_cid)

        # Connect new hover event
        self.hover_cid = self.fig.canvas.mpl_connect('motion_notify_event', self._on_hover)

        self.fig.tight_layout()
        self.canvas.draw()

        # Update summary (all values in inflation-adjusted today's dollars)
        current_net = sum(a['current_value'] for a in self.asset_data)
        if retirement_enabled and months_to_retirement < months:
            projected_net = net_worth_adjusted[-1]  # Already in today's dollars
            total_withdrawn = np.sum(withdrawal_real)  # In today's dollars
        else:
            projected_net = total_projection_adjusted[-1]  # Already in today's dollars
            total_withdrawn = 0

        # Calculate total contributions in today's dollars
        if scale_contributions:
            # Contributions maintain purchasing power - simple sum
            total_contrib = sum(
                float(a['contribution_var'].get() or 0) * months
                for a in self.asset_data
            )
        else:
            # Fixed nominal contributions - sum their real values
            total_contrib = sum(
                sum(float(a['contribution_var'].get() or 0) / inflation_multipliers[i]
                    for i in range(1, months + 1))
                for a in self.asset_data
            )
        total_growth = projected_net - current_net - total_contrib + total_withdrawn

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
                net_worth_adjusted = self.forecast_values[closest_idx]
                net_worth_real = self.forecast_values_real[closest_idx]

                # Build tooltip text with both real and adjusted values
                lines = [f"{date.strftime('%b %Y')}"]
                lines.append(f"Nominal Net Worth: ${net_worth_real:,.0f}")
                lines.append(f"Adjusted (Today's $): ${net_worth_adjusted:,.0f}")

                # Add retirement info if enabled
                if hasattr(self, 'retirement_enabled') and self.retirement_enabled:
                    if hasattr(self, 'months_to_retirement') and closest_idx >= self.months_to_retirement:
                        lines.append("─" * 25)
                        lines.append("IN RETIREMENT")
                        if hasattr(self, 'withdrawal_real') and hasattr(self, 'withdrawal_projection'):
                            monthly_withdraw_real = self.withdrawal_real[closest_idx]
                            monthly_withdraw_nominal = self.withdrawal_projection[closest_idx]
                            cumulative_real = np.sum(self.withdrawal_real[:closest_idx+1])
                            cumulative_nominal = np.sum(self.withdrawal_projection[:closest_idx+1])
                            if monthly_withdraw_real > 0:
                                lines.append(f"Monthly (Today's $): ${monthly_withdraw_real:,.0f}")
                                lines.append(f"Monthly (Nominal): ${monthly_withdraw_nominal:,.0f}")
                            lines.append(f"Total Withdrawn (Today's $): ${cumulative_real:,.0f}")
                            lines.append(f"Total Withdrawn (Nominal): ${cumulative_nominal:,.0f}")

                lines.append("─" * 25)

                # Add individual asset values (real values)
                if self.asset_projections:
                    for name, data in self.asset_projections.items():
                        value = data['values'][closest_idx]
                        if abs(value) >= 1:  # Only show non-zero values
                            lines.append(f"{name}: ${value:,.0f}")

                tooltip_text = "\n".join(lines)

                # Get figure dimensions
                fig = self.ax.get_figure()
                fig_width, fig_height = fig.get_size_inches() * fig.dpi

                # Calculate position in figure fraction coordinates (0-1)
                x_frac = event.x / fig_width
                y_frac = event.y / fig_height

                # Offset to keep tooltip inside figure
                x_offset = 0.02 if x_frac < 0.7 else -0.25

                # Position tooltip at cursor location
                self.hover_annotation.set_position((x_frac + x_offset, y_frac))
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
