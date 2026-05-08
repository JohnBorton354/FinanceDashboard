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
from scaling import FontSizes, get_scaled_font


class ForecastTab:
    """Handles retirement/net worth forecasting interface"""

    def __init__(self, parent_notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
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
        self.extra_annual_entries = {}  # Store extra annual payment settings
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
        self.initialized = True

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
        years_entry = ttk.Entry(period_frame, textvariable=self.forecast_years_var, width=5)
        years_entry.pack(side='left', padx=5)
        ttk.Label(period_frame, text="years").pack(side='left')
        years_entry.bind('<KeyRelease>', lambda e: self._update_forecast())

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
        self.assets_canvas = tk.Canvas(assets_frame, highlightthickness=0)
        scrollbar = ttk.Scrollbar(assets_frame, orient='vertical', command=self.assets_canvas.yview)
        self.assets_container = ttk.Frame(self.assets_canvas)

        self.assets_container.bind(
            '<Configure>',
            lambda e: self.assets_canvas.configure(scrollregion=self.assets_canvas.bbox('all'))
        )

        self.assets_window = self.assets_canvas.create_window((0, 0), window=self.assets_container, anchor='nw')
        self.assets_canvas.configure(yscrollcommand=scrollbar.set)

        # Make the container expand to fill canvas width
        def _on_canvas_configure(event):
            self.assets_canvas.itemconfig(self.assets_window, width=event.width)
        self.assets_canvas.bind('<Configure>', _on_canvas_configure)

        self.assets_canvas.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Bind mousewheel
        def _on_mousewheel(event):
            self.assets_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self.assets_canvas.bind_all("<MouseWheel>", _on_mousewheel)

        # Retirement allocation section
        retirement_frame = ttk.LabelFrame(left_panel, text="Retirement Simulation", padding=5)
        retirement_frame.pack(fill='x', padx=5, pady=5)

        # Enable checkbox
        self.retirement_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(retirement_frame, text="Enable Retirement Simulation",
                       variable=self.retirement_enabled_var,
                       command=self._update_forecast).pack(anchor='w')

        # Profile values display (read-only, pulled from Profile tab)
        profile_info_frame = ttk.Frame(retirement_frame)
        profile_info_frame.pack(fill='x', pady=5)

        self.profile_age_var = tk.StringVar(value="--")
        self.profile_retire_age_var = tk.StringVar(value="--")
        self.profile_withdrawal_var = tk.StringVar(value="--")

        ttk.Label(profile_info_frame, text="Current Age:", width=18).grid(row=0, column=0, sticky='w')
        ttk.Label(profile_info_frame, textvariable=self.profile_age_var,
                  font=get_scaled_font("Arial", FontSizes.SMALL, "bold")).grid(row=0, column=1, sticky='w')

        ttk.Label(profile_info_frame, text="Retirement Age:", width=18).grid(row=1, column=0, sticky='w')
        ttk.Label(profile_info_frame, textvariable=self.profile_retire_age_var,
                  font=get_scaled_font("Arial", FontSizes.SMALL, "bold")).grid(row=1, column=1, sticky='w')

        ttk.Label(profile_info_frame, text="Monthly Withdrawal:", width=18).grid(row=2, column=0, sticky='w')
        withdrawal_frame = ttk.Frame(profile_info_frame)
        withdrawal_frame.grid(row=2, column=1, sticky='w')
        ttk.Label(withdrawal_frame, text="$", font=get_scaled_font("Arial", FontSizes.SMALL)).pack(side='left')
        self.withdrawal_entry = ttk.Entry(withdrawal_frame, textvariable=self.profile_withdrawal_var,
                  font=get_scaled_font("Arial", FontSizes.SMALL, "bold"), width=10)
        self.withdrawal_entry.pack(side='left')
        self.withdrawal_entry.bind('<KeyRelease>', self._on_withdrawal_changed)
        self.withdrawal_entry.bind('<FocusOut>', self._save_withdrawal_to_profile)

        # Status label for retirement status
        self.retirement_status_var = tk.StringVar(value="")
        self.retirement_status_label = ttk.Label(profile_info_frame, textvariable=self.retirement_status_var,
                  font=get_scaled_font("Arial", FontSizes.SMALL, "italic"), foreground="orange")
        self.retirement_status_label.grid(row=4, column=0, columnspan=2, sticky='w', pady=(5, 0))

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
            ttk.Label(frame, text=label, font=get_scaled_font("Arial", FontSizes.SMALL)).pack()
            self.summary_labels[key] = ttk.Label(frame, text="$0", font=get_scaled_font("Arial", FontSizes.MEDIUM, "bold"))
            self.summary_labels[key].pack()

    def _populate_assets_list(self):
        """Populate the assets configuration list"""
        # Clear existing entries
        for widget in self.assets_container.winfo_children():
            widget.destroy()
        self.contribution_entries.clear()
        self.rate_entries.clear()
        self.extra_annual_entries.clear()
        self.asset_data = []
        self.asset_projections = {}

        # Configure grid columns: color(0), name(1-expand), rate(2), contrib(3-4)
        self.assets_container.columnconfigure(0, weight=0, minsize=25)  # Color indicator
        self.assets_container.columnconfigure(1, weight=1, minsize=120)  # Name - expands
        self.assets_container.columnconfigure(2, weight=0, minsize=90)   # Rate
        self.assets_container.columnconfigure(3, weight=0, minsize=100)  # Monthly contrib
        self.assets_container.columnconfigure(4, weight=0)  # Unused (contrib spans 3-4)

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
                      font=get_scaled_font("Arial", FontSizes.NORMAL, "bold")).grid(row=row, column=0, columnspan=5,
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
                row += 2  # Each asset now takes 2 rows

        # Section: Savings
        if not savings.empty:
            ttk.Label(self.assets_container, text="SAVINGS",
                      font=get_scaled_font("Arial", FontSizes.NORMAL, "bold")).grid(row=row, column=0, columnspan=5,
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
                row += 2  # Each asset now takes 2 rows

        # Section: Loans (negative)
        if not loans.empty:
            ttk.Label(self.assets_container, text="LOANS",
                      font=get_scaled_font("Arial", FontSizes.NORMAL, "bold")).grid(row=row, column=0, columnspan=5,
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
                row += 2  # Each asset now takes 2 rows

        # If no assets
        if investments.empty and savings.empty and loans.empty:
            ttk.Label(self.assets_container,
                      text="No assets or loans found.\nAdd some in the Assets tab.",
                      font=get_scaled_font("Arial", FontSizes.NORMAL)).grid(row=0, column=0, pady=20)

    def _add_asset_row(self, row, asset_id, name, asset_type, current_value, rate,
                       default_contribution=0, type_index=0, type_count=1):
        """Add a row for an asset with contribution and rate inputs"""
        # Asset info - get color with shade variation
        color = self._get_type_color(asset_type, type_index, type_count)

        # Color indicator
        color_label = tk.Label(self.assets_container, text="  ", bg=color, width=2)
        color_label.grid(row=row, column=0, padx=(5, 2), pady=2, sticky='w')

        # Name and current value - expands to fill space
        info_frame = ttk.Frame(self.assets_container)
        info_frame.grid(row=row, column=1, sticky='ew', padx=5, pady=2)

        ttk.Label(info_frame, text=name, font=get_scaled_font("Arial", FontSizes.SMALL, "bold")).pack(anchor='w')
        value_text = f"${current_value:,.0f}"
        ttk.Label(info_frame, text=value_text, font=get_scaled_font("Arial", FontSizes.TINY)).pack(anchor='w')

        # Rate entry
        rate_frame = ttk.Frame(self.assets_container)
        rate_frame.grid(row=row, column=2, padx=5, pady=2, sticky='w')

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
        contrib_frame.grid(row=row, column=3, columnspan=2, padx=5, pady=2, sticky='w')

        ttk.Label(contrib_frame, text="$/mo:").pack(side='left')
        contrib_var = tk.StringVar(value=str(int(default_contribution)))
        contrib_entry = ttk.Entry(contrib_frame, textvariable=contrib_var, width=8)
        contrib_entry.pack(side='left', padx=2)
        contrib_entry.bind('<KeyRelease>', lambda e: self._update_forecast())

        # Extra annual payments option (second line) - aligned right under monthly payment
        extra_frame = ttk.Frame(self.assets_container)
        extra_frame.grid(row=row+1, column=2, columnspan=2, padx=5, pady=(0, 5), sticky='e')

        extra_enabled_var = tk.BooleanVar(value=False)
        extra_count_var = tk.StringVar(value="1")

        extra_check = ttk.Checkbutton(extra_frame, text="Extra annual:",
                                       variable=extra_enabled_var,
                                       command=self._update_forecast)
        extra_check.pack(side='left')

        extra_spin = ttk.Spinbox(extra_frame, textvariable=extra_count_var,
                                  from_=1, to=12, increment=1, width=3)
        extra_spin.pack(side='left', padx=3)
        extra_spin.bind('<KeyRelease>', lambda e: self._update_forecast())
        extra_spin.bind('<<Increment>>', lambda e: self.frame.after(10, self._update_forecast))
        extra_spin.bind('<<Decrement>>', lambda e: self.frame.after(10, self._update_forecast))

        # Store reference
        key = f"{asset_type}_{asset_id}"
        self.contribution_entries[key] = contrib_var
        self.rate_entries[key] = rate_var
        self.extra_annual_entries[key] = {
            'enabled': extra_enabled_var,
            'count': extra_count_var
        }
        self.asset_data.append({
            'id': asset_id,
            'name': name,
            'type': asset_type,
            'current_value': current_value,
            'rate': rate,
            'rate_var': rate_var,
            'contribution_var': contrib_var,
            'extra_enabled_var': extra_enabled_var,
            'extra_count_var': extra_count_var,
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

    def _update_forecast(self, skip_withdrawal_reload=False):
        """Calculate and update the forecast chart

        Args:
            skip_withdrawal_reload: If True, don't reload withdrawal from database
                                   (used when user is actively editing the value)
        """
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

        # Get retirement settings from profile
        retirement_enabled = self.retirement_enabled_var.get()
        profile_values = self._load_profile_values(skip_withdrawal_reload=skip_withdrawal_reload)
        current_age = profile_values['current_age']
        retirement_age = profile_values['retirement_age']
        monthly_withdrawal = profile_values['monthly_withdrawal']

        # Handle missing profile data
        if current_age is None:
            current_age = 30  # Default if birthday not set

        # Yield error margin disabled (set to 0)
        yield_error_pct = 0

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

        # Calculate projections for each asset
        # Nominal values: calculated with nominal rates (independent of inflation setting)
        # Adjusted values: calculated with real rates (dependent on inflation setting)
        projections = {}
        total_projection_adjusted = np.zeros(months + 1)
        total_projection_nominal = np.zeros(months + 1)
        # Error margin projections (optimistic/pessimistic)
        total_projection_high = np.zeros(months + 1)
        total_projection_low = np.zeros(months + 1)

        for asset in self.asset_data:
            try:
                monthly_contrib_base = float(asset['contribution_var'].get() or 0)
            except ValueError:
                monthly_contrib_base = 0

            # Get extra annual payment settings
            extra_enabled = asset.get('extra_enabled_var', tk.BooleanVar(value=False)).get()
            try:
                extra_count = int(asset.get('extra_count_var', tk.StringVar(value="0")).get()) if extra_enabled else 0
            except ValueError:
                extra_count = 0

            # Get nominal rate from rate_var if available, otherwise use stored rate
            try:
                nominal_rate = float(asset.get('rate_var', tk.StringVar(value=str(asset['rate']))).get())
            except (ValueError, AttributeError):
                nominal_rate = asset['rate']

            # Monthly nominal rate (for nominal calculations - independent of inflation)
            monthly_nominal_rate = (nominal_rate / 100) / 12

            # Convert nominal rate to real rate (inflation-adjusted)
            # Real rate = (1 + nominal) / (1 + inflation) - 1
            annual_real_rate = ((1 + nominal_rate / 100) / (1 + inflation)) - 1
            monthly_real_rate = annual_real_rate / 12

            # For loans, the real rate is also adjusted (debt grows slower in real terms)
            if asset['type'] == 'loan':
                loan_nominal_rate = nominal_rate / 100
                loan_real_rate = ((1 + loan_nominal_rate) / (1 + inflation)) - 1
                monthly_real_rate = loan_real_rate / 12
                monthly_nominal_rate = loan_nominal_rate / 12

            # Error margin rates
            rate_high = monthly_nominal_rate * (1 + yield_error_pct)
            rate_low = monthly_nominal_rate * (1 - yield_error_pct)
            real_rate_high = monthly_real_rate * (1 + yield_error_pct)
            real_rate_low = monthly_real_rate * (1 - yield_error_pct)

            # Project values in both nominal and inflation-adjusted terms
            adjusted_values = np.zeros(months + 1)
            nominal_values = np.zeros(months + 1)
            high_values = np.zeros(months + 1)
            low_values = np.zeros(months + 1)
            adjusted_values[0] = asset['current_value']
            nominal_values[0] = asset['current_value']
            high_values[0] = asset['current_value']
            low_values[0] = asset['current_value']

            # Track loan payoff month (when balance reaches 0)
            payoff_month = None

            for i in range(1, months + 1):
                # Calculate contributions for this month
                # Adjusted: if scaling, same purchasing power; otherwise fixed nominal decreases in real terms
                if scale_contributions:
                    monthly_contrib_adj = monthly_contrib_base
                    monthly_contrib_nom = monthly_contrib_base * inflation_multipliers[i]
                else:
                    monthly_contrib_adj = monthly_contrib_base / inflation_multipliers[i]
                    monthly_contrib_nom = monthly_contrib_base

                # Add extra annual payments at year end (every 12 months)
                if extra_count > 0 and i % 12 == 0:
                    extra_payment_adj = monthly_contrib_base * extra_count if scale_contributions else (monthly_contrib_base * extra_count) / inflation_multipliers[i]
                    extra_payment_nom = (monthly_contrib_base * extra_count * inflation_multipliers[i]) if scale_contributions else (monthly_contrib_base * extra_count)
                    monthly_contrib_adj += extra_payment_adj
                    monthly_contrib_nom += extra_payment_nom

                if asset['type'] == 'loan':
                    # Loans: reduce by payment, increase by interest
                    # Adjusted values (real terms)
                    real_interest = adjusted_values[i-1] * monthly_real_rate
                    adjusted_values[i] = adjusted_values[i-1] + real_interest + monthly_contrib_adj
                    # Nominal values (independent of inflation setting)
                    nom_interest = nominal_values[i-1] * monthly_nominal_rate
                    nominal_values[i] = nominal_values[i-1] + nom_interest + monthly_contrib_nom
                    # Error bands (use adjusted rates for consistency with chart)
                    high_interest = high_values[i-1] * real_rate_high
                    high_values[i] = high_values[i-1] + high_interest + monthly_contrib_adj
                    low_interest = low_values[i-1] * real_rate_low
                    low_values[i] = low_values[i-1] + low_interest + monthly_contrib_adj
                    # Cap at 0 (paid off) and track payoff month
                    if adjusted_values[i] > 0:
                        if payoff_month is None:
                            payoff_month = i  # First month where loan is paid off
                        adjusted_values[i] = 0
                    if nominal_values[i] > 0:
                        nominal_values[i] = 0
                    if high_values[i] > 0:
                        high_values[i] = 0
                    if low_values[i] > 0:
                        low_values[i] = 0
                else:
                    # Assets: grow by interest, add contributions
                    # Adjusted values (real terms)
                    adjusted_values[i] = adjusted_values[i-1] * (1 + monthly_real_rate) + monthly_contrib_adj
                    # Nominal values (independent of inflation setting)
                    nominal_values[i] = nominal_values[i-1] * (1 + monthly_nominal_rate) + monthly_contrib_nom
                    # Error bands
                    high_values[i] = high_values[i-1] * (1 + real_rate_high) + monthly_contrib_adj
                    low_values[i] = low_values[i-1] * (1 + real_rate_low) + monthly_contrib_adj

            projections[asset['name']] = {
                'values': nominal_values,  # Nominal values (true balance, independent of inflation)
                'adjusted_values': adjusted_values,  # Inflation-adjusted (today's $) for chart
                'high_values': high_values,  # Optimistic projection
                'low_values': low_values,  # Pessimistic projection
                'type': asset['type'],
                'color': asset.get('color', self._get_type_color(asset['type'])),
                'real_rate': annual_real_rate * 100,  # Store real rate for retirement calc
                'nominal_rate': nominal_rate,  # Store nominal rate
                'payoff_month': payoff_month  # Month when loan is paid off (None for non-loans)
            }
            total_projection_adjusted += adjusted_values
            total_projection_nominal += nominal_values
            total_projection_high += high_values
            total_projection_low += low_values

        # Calculate retirement withdrawals if enabled
        # All calculations in inflation-adjusted (today's $) terms
        withdrawal_projection = np.zeros(months + 1)  # Nominal withdrawals
        withdrawal_real = np.zeros(months + 1)  # Real withdrawals (today's dollars)
        net_worth_adjusted = total_projection_adjusted.copy()
        net_worth_high = total_projection_high.copy()  # Optimistic retirement scenario
        net_worth_low = total_projection_low.copy()    # Pessimistic retirement scenario
        end_month = months  # Track where to end the chart
        end_month_high = months  # Optimistic depletion
        end_month_low = months   # Pessimistic depletion

        if retirement_enabled and months_to_retirement < months:
            # Helper function to simulate retirement for a given rate multiplier
            def simulate_retirement(starting_values, rate_multiplier=1.0):
                """Simulate retirement withdrawals and return net worth array and depletion month"""
                # Build list of non-loan assets sorted by REAL interest rate (lowest first)
                retirement_assets = []
                for asset in self.asset_data:
                    if asset['type'] != 'loan':
                        # Get the value at retirement start from the provided starting values
                        initial_value = starting_values[asset['name']][months_to_retirement]
                        if initial_value > 0:
                            real_rate = projections[asset['name']]['real_rate'] * rate_multiplier
                            retirement_assets.append({
                                'name': asset['name'],
                                'real_rate': real_rate,
                                'monthly_real_rate': real_rate / 100 / 12,
                                'balance': initial_value
                            })

                # Sort by real interest rate (lowest first)
                retirement_assets.sort(key=lambda x: x['real_rate'])

                result = np.zeros(months + 1)
                result[:months_to_retirement + 1] = [
                    sum(starting_values[a['name']][i] for a in self.asset_data if a['type'] != 'loan')
                    + sum(projections[a['name']]['adjusted_values'][i] for a in self.asset_data if a['type'] == 'loan')
                    for i in range(months_to_retirement + 1)
                ]

                current_asset_idx = 0
                depletion_month = months

                for i in range(months_to_retirement + 1, months + 1):
                    # Apply interest growth
                    for asset in retirement_assets:
                        if asset['balance'] > 0:
                            asset['balance'] *= (1 + asset['monthly_real_rate'])

                    # Withdraw
                    real_withdrawal = monthly_withdrawal
                    remaining = real_withdrawal
                    while remaining > 0 and current_asset_idx < len(retirement_assets):
                        curr = retirement_assets[current_asset_idx]
                        if curr['balance'] >= remaining:
                            curr['balance'] -= remaining
                            remaining = 0
                        else:
                            remaining -= curr['balance']
                            curr['balance'] = 0
                            current_asset_idx += 1

                    # Calculate total
                    total = sum(a['balance'] for a in retirement_assets)
                    for name, data in projections.items():
                        if data['type'] == 'loan':
                            total += data['adjusted_values'][i]

                    result[i] = max(0, total)

                    if total <= 0 or current_asset_idx >= len(retirement_assets):
                        depletion_month = i
                        break

                return result, depletion_month

            # Build starting values dictionaries for each scenario
            base_starting = {asset['name']: projections[asset['name']]['adjusted_values'].copy()
                           for asset in self.asset_data if asset['type'] != 'loan'}
            high_starting = {asset['name']: projections[asset['name']]['high_values'].copy()
                           for asset in self.asset_data if asset['type'] != 'loan'}
            low_starting = {asset['name']: projections[asset['name']]['low_values'].copy()
                          for asset in self.asset_data if asset['type'] != 'loan'}

            # Simulate base scenario (with original retirement_assets logic for backward compatibility)
            retirement_assets = []
            for asset in self.asset_data:
                if asset['type'] != 'loan':
                    initial_value = projections[asset['name']]['adjusted_values'][months_to_retirement]
                    if initial_value > 0:
                        real_rate = projections[asset['name']]['real_rate']
                        retirement_assets.append({
                            'name': asset['name'],
                            'real_rate': real_rate,
                            'monthly_real_rate': real_rate / 100 / 12,
                            'balance': initial_value
                        })

            retirement_assets.sort(key=lambda x: x['real_rate'])
            current_asset_idx = 0

            for i in range(months_to_retirement, months + 1):
                if i == months_to_retirement:
                    net_worth_adjusted[i] = total_projection_adjusted[i]
                else:
                    for asset in retirement_assets:
                        if asset['balance'] > 0:
                            asset['balance'] *= (1 + asset['monthly_real_rate'])

                    real_withdrawal = monthly_withdrawal
                    remaining_withdrawal = real_withdrawal
                    while remaining_withdrawal > 0 and current_asset_idx < len(retirement_assets):
                        current_asset = retirement_assets[current_asset_idx]
                        if current_asset['balance'] >= remaining_withdrawal:
                            current_asset['balance'] -= remaining_withdrawal
                            remaining_withdrawal = 0
                        else:
                            remaining_withdrawal -= current_asset['balance']
                            current_asset['balance'] = 0
                            current_asset_idx += 1

                    total_assets = sum(a['balance'] for a in retirement_assets)
                    for name, data in projections.items():
                        if data['type'] == 'loan':
                            total_assets += data['adjusted_values'][i]

                    net_worth_adjusted[i] = total_assets
                    actual_withdrawal_real = real_withdrawal - remaining_withdrawal
                    withdrawal_real[i] = actual_withdrawal_real
                    withdrawal_projection[i] = actual_withdrawal_real * inflation_multipliers[i]

                    for asset in retirement_assets:
                        if asset['name'] in projections:
                            projections[asset['name']]['adjusted_values'][i] = asset['balance']
                            projections[asset['name']]['values'][i] = asset['balance'] * inflation_multipliers[i]

                    if total_assets <= 0 or current_asset_idx >= len(retirement_assets):
                        net_worth_adjusted[i] = max(0, total_assets)
                        end_month = i
                        break

            # Simulate high/low scenarios if error margin is enabled
            if yield_error_pct > 0:
                # High scenario (optimistic - higher yields)
                net_worth_high, end_month_high = simulate_retirement(
                    high_starting, rate_multiplier=(1 + yield_error_pct))
                # Low scenario (pessimistic - lower yields)
                net_worth_low, end_month_low = simulate_retirement(
                    low_starting, rate_multiplier=(1 - yield_error_pct))

                # Update the projection arrays for plotting
                total_projection_high = net_worth_high
                total_projection_low = net_worth_low

            # Trim all arrays - use max end month to preserve error band data
            # Use base end_month for primary arrays, but keep high/low up to their respective ends
            max_end_month = max(end_month, end_month_high, end_month_low) if yield_error_pct > 0 else end_month
            trim_month = max_end_month

            if trim_month < months:
                dates = dates[:trim_month + 1]
                inflation_multipliers = inflation_multipliers[:trim_month + 1]
                total_projection_adjusted = total_projection_adjusted[:trim_month + 1]
                total_projection_nominal = total_projection_nominal[:trim_month + 1]
                total_projection_high = total_projection_high[:trim_month + 1]
                total_projection_low = total_projection_low[:trim_month + 1]
                withdrawal_projection = withdrawal_projection[:trim_month + 1]
                withdrawal_real = withdrawal_real[:trim_month + 1]
                net_worth_adjusted = net_worth_adjusted[:trim_month + 1]
                # Trim projections
                for name in projections:
                    projections[name]['values'] = projections[name]['values'][:trim_month + 1]
                    projections[name]['adjusted_values'] = projections[name]['adjusted_values'][:trim_month + 1]
                    projections[name]['high_values'] = projections[name]['high_values'][:trim_month + 1]
                    projections[name]['low_values'] = projections[name]['low_values'][:trim_month + 1]
                months = trim_month

        # Store projections for tooltip display
        self.asset_projections = projections
        self.inflation_multipliers = inflation_multipliers
        self.withdrawal_projection = withdrawal_projection
        self.withdrawal_real = withdrawal_real
        self.retirement_enabled = retirement_enabled
        self.months_to_retirement = months_to_retirement
        self.end_month = end_month
        self.end_month_high = end_month_high if retirement_enabled else end_month
        self.end_month_low = end_month_low if retirement_enabled else end_month
        self.current_age = current_age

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

        # Plot error margin bands if yield variance is enabled
        if yield_error_pct > 0:
            # Plot optimistic/pessimistic bands
            self.ax.fill_between(dates, total_projection_low, total_projection_high,
                                alpha=0.15, color='cyan', label=f'Yield Variance ({int(yield_error_pct*100)}%)')
            # Plot high/low boundary lines
            self.ax.plot(dates, total_projection_high, color='cyan', linewidth=0.8,
                        linestyle=':', alpha=0.5)
            self.ax.plot(dates, total_projection_low, color='cyan', linewidth=0.8,
                        linestyle=':', alpha=0.5)

        # Plot net worth line (with or without withdrawals)
        # All values are already in inflation-adjusted (today's $) terms
        if retirement_enabled and months_to_retirement < months:
            # Plot retirement net worth (already inflation-adjusted)
            net_line, = self.ax.plot(dates, net_worth_adjusted, 'white', linewidth=2,
                                     label='Net Worth', linestyle='--')

            # Add vertical line at retirement (only if not already past retirement age)
            if months_to_retirement > 0:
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

        # Add loan payoff markers
        for name, data in projections.items():
            if data['type'] == 'loan' and data.get('payoff_month') is not None:
                payoff_idx = data['payoff_month']
                if payoff_idx < len(dates):
                    payoff_date = dates[payoff_idx]
                    # Calculate time from today
                    today = datetime.now()
                    months_until = payoff_idx
                    years_until = months_until // 12
                    remaining_months = months_until % 12

                    if years_until > 0:
                        time_str = f"{years_until}y {remaining_months}m" if remaining_months else f"{years_until}y"
                    else:
                        time_str = f"{remaining_months}m"

                    # Add marker at payoff point (on the zero line)
                    self.ax.plot(payoff_date, 0, marker='o', markersize=8,
                                color=data['color'], markeredgecolor='white',
                                markeredgewidth=1.5, zorder=10)

                    # Add annotation with date and time until payoff
                    payoff_label = f"{name}\nPaid off: {payoff_date.strftime('%b %Y')}\n({time_str} from now)"
                    self.ax.annotate(payoff_label, (payoff_date, 0),
                                    xytext=(0, -30), textcoords='offset points',
                                    fontsize=7, color='white', ha='center', va='top',
                                    bbox=dict(boxstyle='round,pad=0.3', facecolor=data['color'],
                                             edgecolor='white', alpha=0.9),
                                    arrowprops=dict(arrowstyle='->', color='white', lw=1))

        # Styling
        actual_years = months // 12
        title = f"{actual_years}-Year Net Worth Projection (Inflation Adjusted)"
        if retirement_enabled:
            final_age = current_age + actual_years
            if current_age >= retirement_age:
                title += f" - Already Retired (Age {current_age})"
            else:
                title += f" - Retire at {retirement_age}"

            # Calculate depletion ages
            max_months = (120 - current_age) * 12
            base_depletion_age = current_age + (end_month // 12) if end_month < max_months else None
            high_depletion_age = current_age + (end_month_high // 12) if end_month_high < max_months else None
            low_depletion_age = current_age + (end_month_low // 12) if end_month_low < max_months else None

            # Show depletion info
            if yield_error_pct > 0 and (low_depletion_age or high_depletion_age):
                # Show range of depletion ages
                if low_depletion_age and high_depletion_age:
                    title += f" (Depletes: {low_depletion_age}-{high_depletion_age})"
                elif low_depletion_age:
                    title += f" (Pessimistic: depletes at {low_depletion_age})"
                elif high_depletion_age:
                    title += f" (Optimistic: depletes at {high_depletion_age})"
            elif base_depletion_age:
                title += f" (Depleted at {base_depletion_age})"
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
        # forecast_values_nominal = nominal values calculated independently (same regardless of inflation)
        # forecast_values_high/low = error margin bounds
        self.forecast_dates = dates
        if retirement_enabled and months_to_retirement < months:
            self.forecast_values = net_worth_adjusted.copy()  # Already inflation-adjusted
            # For retirement scenario, nominal is more complex - use adjusted * inflation as approximation
            self.forecast_values_nominal = net_worth_adjusted * inflation_multipliers
        else:
            self.forecast_values = total_projection_adjusted.copy()  # Already inflation-adjusted
            # Use independently calculated nominal values (same regardless of inflation setting)
            self.forecast_values_nominal = total_projection_nominal.copy()

        # Store error margin bounds
        self.forecast_values_high = total_projection_high.copy()
        self.forecast_values_low = total_projection_low.copy()
        self.yield_error_pct = yield_error_pct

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
        # For loans, only count contributions until payoff
        total_contrib = 0
        for a in self.asset_data:
            monthly_contrib = float(a['contribution_var'].get() or 0)
            if monthly_contrib == 0:
                continue

            # Get payoff month for loans (None for non-loans)
            payoff_month = projections.get(a['name'], {}).get('payoff_month')

            # Determine how many months to count contributions
            if a['type'] == 'loan' and payoff_month is not None:
                contrib_months = payoff_month  # Only count until loan is paid off
            else:
                contrib_months = months  # Count all months

            # Get extra annual payment settings
            extra_enabled = a.get('extra_enabled_var', tk.BooleanVar(value=False)).get()
            try:
                extra_count = int(a.get('extra_count_var', tk.StringVar(value="0")).get()) if extra_enabled else 0
            except ValueError:
                extra_count = 0

            if scale_contributions:
                # Contributions maintain purchasing power - simple sum
                asset_contrib = monthly_contrib * contrib_months
                # Add extra annual payments (one per year until payoff/end)
                if extra_count > 0:
                    years_contributing = (contrib_months + 11) // 12  # Ceiling division
                    asset_contrib += monthly_contrib * extra_count * years_contributing
            else:
                # Fixed nominal contributions - sum their real values
                asset_contrib = sum(
                    monthly_contrib / inflation_multipliers[i]
                    for i in range(1, contrib_months + 1)
                )
                # Add extra annual payments at year boundaries
                if extra_count > 0:
                    for year_month in range(12, contrib_months + 1, 12):
                        asset_contrib += (monthly_contrib * extra_count) / inflation_multipliers[year_month]

            total_contrib += asset_contrib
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
                net_worth_nominal = self.forecast_values_nominal[closest_idx]

                # Build tooltip text with both nominal and adjusted values
                lines = [f"{date.strftime('%b %Y')}"]
                lines.append(f"Nominal Net Worth: ${net_worth_nominal:,.0f}")
                lines.append(f"Adjusted (Today's $): ${net_worth_adjusted:,.0f}")

                # Add error margin info if enabled
                if hasattr(self, 'yield_error_pct') and self.yield_error_pct > 0:
                    high_val = self.forecast_values_high[closest_idx]
                    low_val = self.forecast_values_low[closest_idx]
                    lines.append(f"Range ({int(self.yield_error_pct*100)}% var): ${low_val:,.0f} - ${high_val:,.0f}")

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

    def _load_profile_values(self, skip_withdrawal_reload=False):
        """Load retirement settings from user profile

        Args:
            skip_withdrawal_reload: If True, don't overwrite the withdrawal entry field
                                   (used when user is actively editing the value)
        """
        profile = self.data_manager.get_user_profile()

        # Calculate current age from birthday
        birthday_str = profile.get('birthday', '')
        current_age = None
        if birthday_str:
            try:
                birthday = datetime.strptime(birthday_str, "%Y-%m-%d").date()
                today = datetime.now().date()
                current_age = today.year - birthday.year - (
                    (today.month, today.day) < (birthday.month, birthday.day)
                )
                self.profile_age_var.set(str(current_age))
            except ValueError:
                self.profile_age_var.set("--")
        else:
            self.profile_age_var.set("--")

        # Get retirement age
        retirement_age = profile.get('retirement_age', '65')
        self.profile_retire_age_var.set(retirement_age)

        # Get monthly withdrawal - either from entry field or database
        if skip_withdrawal_reload:
            # User is editing - read from entry field instead of overwriting
            withdrawal_str = self.profile_withdrawal_var.get().replace('$', '').replace(',', '').strip()
            try:
                monthly_withdrawal = str(float(withdrawal_str))
            except ValueError:
                monthly_withdrawal = profile.get('monthly_withdrawal', '4000')
        else:
            # Normal load - get from database and update entry field
            monthly_withdrawal = profile.get('monthly_withdrawal', '4000')
            try:
                withdrawal_float = float(monthly_withdrawal.replace(',', ''))
                self.profile_withdrawal_var.set(f"{withdrawal_float:,.0f}")
            except ValueError:
                self.profile_withdrawal_var.set(monthly_withdrawal)

        # Update retirement status message
        ret_age = int(retirement_age) if retirement_age else 65
        if current_age is not None and current_age >= ret_age:
            self.retirement_status_var.set(f"Already past retirement age! Simulation starts at age {current_age}.")
        else:
            self.retirement_status_var.set("")

        return {
            'current_age': current_age,
            'retirement_age': ret_age,
            'monthly_withdrawal': float(monthly_withdrawal.replace(',', '')) if monthly_withdrawal else 4000
        }

    def _on_withdrawal_changed(self, event=None):
        """Handle withdrawal entry changes - update forecast in real-time"""
        self._update_forecast(skip_withdrawal_reload=True)

    def _save_withdrawal_to_profile(self, event=None):
        """Save the monthly withdrawal value to the user profile"""
        try:
            # Get current value and clean it
            withdrawal_str = self.profile_withdrawal_var.get().replace('$', '').replace(',', '').strip()
            if not withdrawal_str:
                return

            # Validate it's a number
            withdrawal_value = float(withdrawal_str)

            # Get current profile and update monthly_withdrawal
            profile = self.data_manager.get_user_profile()
            profile['monthly_withdrawal'] = str(int(withdrawal_value))
            self.data_manager.save_user_profile(profile)

            # Trigger refresh to update other tabs
            self.refresh_callback()
        except (ValueError, Exception) as e:
            self.logger.error(f"Error saving withdrawal to profile: {e}")

    def refresh_data(self):
        """Refresh asset data and update forecast"""
        self._load_profile_values()
        self._populate_assets_list()
        self._update_forecast()
