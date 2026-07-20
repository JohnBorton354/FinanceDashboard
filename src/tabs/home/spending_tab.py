"""
Spending Analysis Tab
Interactive category and subcategory spending visualization with drill-down capability.
"""

import tkinter as tk
from tkinter import ttk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import pandas as pd
import numpy as np
from typing import Callable
from Logger import Logger
from scaling import FontSizes, get_scaled_font

AVG_WINDOW = 30
class SpendingTab:
    """Tab for interactive spending analysis by category and subcategory"""

    def __init__(self, notebook, transaction_manager, refresh_callback: Callable, skip_initial_refresh: bool = False):
        self.initialized = False
        self.notebook = notebook
        self.transaction_manager = transaction_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Selection state
        self.selected_category = None
        self.selected_subcategories = set()  # Allow multiple subcategory selection
        self.current_df = pd.DataFrame()

        # Store wedge references for click handling
        self.category_wedges = []
        self.category_names = []
        self.subcategory_wedges = []
        self.subcategory_names = []

        # Main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Spending")

        # Create controls
        self._create_controls()

        # Create charts
        self._create_charts()

        # Initial update
        if not skip_initial_refresh:
            self.update_display()
        self.initialized = True

    def _create_controls(self):
        """Create filter controls"""
        ctrl_frame = ttk.Frame(self.frame)
        ctrl_frame.pack(fill='x', padx=10, pady=5)

        # Quick date range presets
        ttk.Label(ctrl_frame, text="Date Range:").pack(side=tk.LEFT, padx=(0, 5))
        preset_options = ["All Time", "Last {} Days".format(AVG_WINDOW), "Last 90 Days",
                         "Last 6 Months", "Last Year", "YTD"]
        self.preset_var = tk.StringVar(value="All Time")
        ttk.OptionMenu(ctrl_frame, self.preset_var, preset_options[0], *preset_options,
                      command=self._apply_date_preset).pack(side=tk.LEFT, padx=(0, 15))

        # Clear selection button
        self.clear_btn = ttk.Button(
            ctrl_frame,
            text="Clear Selection",
            command=self._clear_selection,
            bootstyle="secondary-outline"
        )
        self.clear_btn.pack(side=tk.LEFT, padx=5)

        # Overall average button
        self.overall_avg_btn = ttk.Button(
            ctrl_frame,
            text="📊 Overall Average",
            command=self._show_overall_average,
            bootstyle="info-outline"
        )
        self.overall_avg_btn.pack(side=tk.LEFT, padx=5)

        # Selection indicator
        self.selection_label = ttk.Label(
            ctrl_frame,
            text="",
            font=get_scaled_font("Segoe UI", FontSizes.NORMAL, "italic"),
            foreground="#a8dadc"
        )
        self.selection_label.pack(side=tk.LEFT, padx=15)

    def _create_charts(self):
        """Create the chart layout"""
        # Create figure with subplots
        self.fig = plt.figure(figsize=(14, 10))
        self.fig.patch.set_facecolor("#1e1e1e")

        # Grid layout: 2 rows, 3 columns
        # Row 0: Category donut (larger) | Subcategory donut
        # Row 1: Trend chart (full width)
        gs = self.fig.add_gridspec(2, 3, hspace=0.3, wspace=0.3,
                                   height_ratios=[1.2, 1], width_ratios=[2, 1, 0.3])

        self.ax_category = self.fig.add_subplot(gs[0, 0])
        self.ax_subcategory = self.fig.add_subplot(gs[0, 1:])
        self.ax_trend = self.fig.add_subplot(gs[1, :])

        # Set dark backgrounds
        for ax in [self.ax_category, self.ax_subcategory, self.ax_trend]:
            ax.set_facecolor("#1e1e1e")

        # Create canvas
        self.canvas = FigureCanvasTkAgg(self.fig, self.frame)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

        # Connect click events
        self.fig.canvas.mpl_connect('button_press_event', self._on_click)

    def _apply_date_preset(self, selection):
        """Apply quick date range presets"""
        self.update_display()

    def _get_filtered_data(self):
        """Get filtered transaction data based on date preset"""
        df = self.transaction_manager.get_transactions_df()
        if df.empty:
            return df

        today = pd.Timestamp.today()
        preset = self.preset_var.get()

        if preset == "Last AVG_WINDOW Days":
            start = today - pd.Timedelta(days=AVG_WINDOW)
        elif preset == "Last 90 Days":
            start = today - pd.Timedelta(days=90)
        elif preset == "Last 6 Months":
            start = today - pd.DateOffset(months=6)
        elif preset == "Last Year":
            start = today - pd.DateOffset(years=1)
        elif preset == "YTD":
            start = pd.Timestamp(today.year, 1, 1)
        else:  # All Time
            return df

        return df[df['date'] >= start]

    def _clear_selection(self):
        """Clear category and subcategory selection"""
        self.selected_category = None
        self.selected_subcategories = set()
        self.selection_label.config(text="")
        self.update_display()

    def _show_overall_average(self):
        """Show overall rolling average of all expenses combined"""
        self.selected_category = None
        self.selected_subcategories = set()
        self.selection_label.config(text="Showing: All Expenses Combined")

        df = self._get_filtered_data()
        self.current_df = df

        # Update pie charts normally
        self._update_category_chart(df)
        self._update_subcategory_chart(df)

        # Plot overall trend in the trend chart
        self._plot_overall_trend(df)

        self.canvas.draw()

    def _plot_overall_trend(self, df):
        """Plot overall spending trend for all expenses combined"""
        self.ax_trend.clear()
        self.ax_trend.set_facecolor("#1e1e1e")

        expenses = df[df["type"] == "Expense"]

        if expenses.empty:
            self.ax_trend.text(0.5, 0.5, "No expense data available",
                              ha="center", va="center", fontsize=11, color='wheat')
            return

        expenses = expenses.sort_values('date').copy()

        # Use fixed AVG_WINDOW-day rolling window
        window_days = AVG_WINDOW

        # Create date range from first expense to today
        full_date_range = pd.date_range(
            start=expenses['date'].min(),
            end=pd.Timestamp.today().normalize(),
            freq='D'
        )

        # Create daily sum and reindex to full date range
        expenses_indexed = expenses.set_index('date')
        daily_sum = expenses_indexed['amount'].resample('D').sum()
        daily_sum = daily_sum.reindex(full_date_range, fill_value=0)
        rolling_avg = daily_sum.rolling(window=window_days, min_periods=1, center=True).mean()
        # Convert daily average to monthly average (multiply by AVG_WINDOW)
        monthly_avg = rolling_avg * AVG_WINDOW

        # Calculate true monthly average for horizontal line
        total_spending = daily_sum.sum()
        num_days = len(daily_sum)
        avg_monthly = (total_spending / num_days) * AVG_WINDOW if num_days > 0 else 0

        # Plot the trend line with gradient fill
        self.ax_trend.fill_between(
            monthly_avg.index,
            monthly_avg,
            alpha=0.3,
            color='#FF6B6B'
        )
        self.ax_trend.plot(
            monthly_avg.index,
            monthly_avg,
            linewidth=2.5,
            color='#FF6B6B',
            alpha=0.9,
            label=f'Rolling {window_days}-Day Avg'
        )

        # Add horizontal line for overall average
        if avg_monthly > 0:
            self.ax_trend.axhline(
                y=avg_monthly,
                color='#FFD700',
                linestyle='--',
                linewidth=2,
                alpha=0.8,
                label=f'Avg: ${avg_monthly:,.0f}/mo'
            )
            # Add text label on the right side
            self.ax_trend.text(
                1.02,
                avg_monthly,
                f'${avg_monthly:,.0f}/mo',
                color='#FFD700',
                fontsize=10,
                fontweight='bold',
                va='center',
                transform=self.ax_trend.get_yaxis_transform()
            )

        # Add total spending annotation
        self.ax_trend.text(
            0.02, 0.98,
            f'Total: ${total_spending:,.0f}',
            transform=self.ax_trend.transAxes,
            fontsize=11,
            fontweight='bold',
            color='#a8dadc',
            va='top'
        )

        self._style_trend_chart(f"Overall Spending Trend (Rolling {window_days}-Day Avg) - All Categories")

    def update_display(self):
        """Update all charts"""
        df = self._get_filtered_data()
        self.current_df = df

        self._update_category_chart(df)
        self._update_subcategory_chart(df)
        self._update_trend_chart(df)

        self.canvas.draw()

    def _update_category_chart(self, df):
        """Update the category donut chart"""
        self.ax_category.clear()
        self.ax_category.set_facecolor("#1e1e1e")

        expenses = df[df["type"] == "Expense"]
        if expenses.empty:
            self.ax_category.text(0.5, 0.5, "No expense data", ha="center", va="center",
                                 fontsize=12, color='wheat')
            self.category_wedges = []
            self.category_names = []
            return

        # Group by category
        cat_sums = expenses.groupby("category")["amount"].sum()
        total_amount = cat_sums.sum()

        # Separate main categories (>= 1%) and small ones
        main_categories = cat_sums[cat_sums / total_amount >= 0.01]
        small_categories = cat_sums[cat_sums / total_amount < 0.01]

        if not small_categories.empty:
            main_categories = main_categories.copy()
            main_categories["Other (<1%)"] = small_categories.sum()

        main_categories = main_categories.sort_values(ascending=False)

        # Create donut chart
        colors = plt.cm.Set3(np.linspace(0, 1, len(main_categories)))

        def autopct_format(pct):
            return f'{pct:.1f}%' if pct >= 5 else ''

        wedges, texts, autotexts = self.ax_category.pie(
            main_categories,
            labels=None,
            autopct=autopct_format,
            startangle=90,
            pctdistance=0.85,
            colors=colors,
            textprops={'fontsize': 9}
        )

        # Style percentage text
        for autotext in autotexts:
            autotext.set_color('black')
            autotext.set_fontweight('bold')
            autotext.set_fontsize(9)

        # Highlight selected category
        if self.selected_category:
            for i, cat in enumerate(main_categories.index):
                if cat == self.selected_category:
                    wedges[i].set_edgecolor('#FFD700')
                    wedges[i].set_linewidth(3)

        # Add center circle for donut effect
        centre_circle = plt.Circle((0, 0), 0.70, fc="#1e1e1e")
        self.ax_category.add_artist(centre_circle)

        # Create legend
        legend_labels = [f'{cat}: ${amt:,.0f}' for cat, amt in main_categories.items()]
        legend = self.ax_category.legend(
            wedges,
            legend_labels,
            title="Categories",
            loc="center left",
            bbox_to_anchor=(1, 0, 0.5, 1),
            fontsize=9,
            title_fontsize=10
        )
        for text in legend.get_texts():
            text.set_color('wheat')
        legend.get_title().set_color('wheat')

        self.ax_category.set_title("Expenses by Category\n(Click to drill down)",
                                  fontsize=12, fontweight='bold', color='wheat', pad=10)

        # Add total at bottom
        self.ax_category.text(0, -1.3, f"Total Expenses: ${total_amount:,.2f}",
                             ha='center', fontsize=10, fontweight='bold',
                             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

        # Store for click handling
        self.category_wedges = wedges
        self.category_names = list(main_categories.index)

    def _update_subcategory_chart(self, df):
        """Update the subcategory donut chart"""
        self.ax_subcategory.clear()
        self.ax_subcategory.set_facecolor("#1e1e1e")

        self.subcategory_wedges = []
        self.subcategory_names = []

        if not self.selected_category:
            self.ax_subcategory.text(0.5, 0.5, "<- Click a category\nto view subcategories",
                                    ha="center", va="center", fontsize=14, color="wheat", style='italic')
            self.ax_subcategory.set_title("Subcategory Breakdown",
                                         fontsize=12, fontweight='bold', color='wheat')
            return

        expenses = df[df["type"] == "Expense"]
        if self.selected_category not in expenses["category"].values:
            self.ax_subcategory.text(0.5, 0.5, "No data for selected category",
                                    ha="center", va="center", fontsize=12, color='wheat')
            return

        # Filter for selected category
        category_expenses = expenses[expenses["category"] == self.selected_category]

        if "subcategory" not in category_expenses.columns or category_expenses["subcategory"].isna().all():
            self.ax_subcategory.text(0.5, 0.5, "No subcategory data available",
                                    ha="center", va="center", fontsize=11, color='wheat')
            self.ax_subcategory.set_title(f"Subcategories - {self.selected_category}",
                                         fontsize=12, fontweight='bold', color='wheat')
            return

        # Group by subcategory
        subcategory_sums = category_expenses.groupby("subcategory")["amount"].sum()

        if subcategory_sums.empty:
            self.ax_subcategory.text(0.5, 0.5, "No subcategory data available",
                                    ha="center", va="center", fontsize=11, color='wheat')
            return

        subcategory_total = subcategory_sums.sum()

        # Apply 1% threshold
        main_subcategories = subcategory_sums[subcategory_sums / subcategory_total >= 0.01]
        small_subcategories = subcategory_sums[subcategory_sums / subcategory_total < 0.01]

        if not small_subcategories.empty:
            main_subcategories = main_subcategories.copy()
            main_subcategories["Other (<1%)"] = small_subcategories.sum()

        main_subcategories = main_subcategories.sort_values(ascending=False)

        # Create subcategory donut
        colors = plt.cm.Pastel1(np.linspace(0, 1, len(main_subcategories)))

        def autopct_format(pct):
            return f'{pct:.1f}%' if pct >= 5 else ''

        wedges, texts, autotexts = self.ax_subcategory.pie(
            main_subcategories,
            labels=None,
            autopct=autopct_format,
            startangle=90,
            pctdistance=0.85,
            colors=colors,
            textprops={'fontsize': 9}
        )

        # Style percentage text
        for autotext in autotexts:
            autotext.set_color('black')
            autotext.set_fontweight('bold')
            autotext.set_fontsize(9)

        # Highlight selected subcategories
        if self.selected_subcategories:
            for i, subcat in enumerate(main_subcategories.index):
                if subcat in self.selected_subcategories:
                    wedges[i].set_edgecolor('#FFD700')
                    wedges[i].set_linewidth(3)

        # Add center circle
        centre_circle = plt.Circle((0, 0), 0.70, fc="#1e1e1e")
        self.ax_subcategory.add_artist(centre_circle)

        # Create legend
        legend_labels = [f'{sub}: ${amt:,.0f}' for sub, amt in main_subcategories.items()]
        legend = self.ax_subcategory.legend(
            wedges,
            legend_labels,
            title="Subcategories",
            loc="center left",
            bbox_to_anchor=(1, 0, 0.5, 1),
            fontsize=9,
            title_fontsize=10
        )
        for text in legend.get_texts():
            text.set_color('wheat')
        legend.get_title().set_color('wheat')

        title = f"Subcategories - {self.selected_category}\n${subcategory_total:,.2f}"
        if self.selected_subcategories:
            title += f"\n({len(self.selected_subcategories)} selected)"
        else:
            title += "\n(Click to select)"
        self.ax_subcategory.set_title(title, fontsize=12, fontweight='bold', color='wheat', pad=10)

        # Store for click handling
        self.subcategory_wedges = wedges
        self.subcategory_names = list(main_subcategories.index)

    def _update_trend_chart(self, df):
        """Update the trend chart based on selection"""
        self.ax_trend.clear()
        self.ax_trend.set_facecolor("#1e1e1e")

        expenses = df[df["type"] == "Expense"]

        if expenses.empty:
            self.ax_trend.text(0.5, 0.5, "No expense data available",
                              ha="center", va="center", fontsize=11, color='wheat')
            return

        # Determine what to show based on selection
        if self.selected_subcategories and self.selected_category:
            # Show selected subcategories
            filtered = expenses[
                (expenses["category"] == self.selected_category) &
                (expenses["subcategory"].isin(self.selected_subcategories))
            ]
            # Get category's date range for consistent averaging across subcategories
            category_expenses = expenses[expenses["category"] == self.selected_category]
            category_date_range = pd.date_range(
                start=category_expenses['date'].min(),
                end=pd.Timestamp.today().normalize(),
                freq='D'
            )
            if len(self.selected_subcategories) == 1:
                title_prefix = f"{self.selected_category} > {list(self.selected_subcategories)[0]}"
                self._plot_single_trend(filtered, title_prefix, category_date_range)
            else:
                # Multiple subcategories - plot each separately
                self._plot_selected_subcategories(filtered, expenses, category_date_range)

        elif self.selected_category:
            # Show all subcategories for selected category
            category_expenses = expenses[expenses["category"] == self.selected_category]
            self._plot_subcategory_trends(category_expenses)

        else:
            # Show all categories
            self._plot_category_trends(expenses)

    def _plot_single_trend(self, data, title_prefix, date_range=None):
        """Plot trend for a single selection"""
        if data.empty:
            self.ax_trend.text(0.5, 0.5, "No data for selection",
                              ha="center", va="center", fontsize=11, color='wheat')
            return

        data = data.sort_values('date').copy()

        # Use fixed AVG_WINDOW-day rolling window
        window_days = AVG_WINDOW

        # Use provided date range or create from data's first date to today
        if date_range is not None:
            full_date_range = date_range
        else:
            full_date_range = pd.date_range(
                start=data['date'].min(),
                end=pd.Timestamp.today().normalize(),
                freq='D'
            )

        # Create daily sum and reindex to full date range
        data = data.set_index('date')
        daily_sum = data['amount'].resample('D').sum()
        daily_sum = daily_sum.reindex(full_date_range, fill_value=0)
        rolling_avg = daily_sum.rolling(window=window_days, min_periods=1, center=True).mean()
        # Convert daily average to monthly average (multiply by AVG_WINDOW)
        monthly_avg = rolling_avg * AVG_WINDOW

        # Calculate true monthly average for horizontal line
        total_spending = daily_sum.sum()
        num_days = len(daily_sum)
        avg_monthly = (total_spending / num_days) * AVG_WINDOW if num_days > 0 else 0

        # Plot the full line
        self.ax_trend.fill_between(
            monthly_avg.index,
            monthly_avg,
            alpha=0.3,
            color='#FF6B6B'
        )
        self.ax_trend.plot(
            monthly_avg.index,
            monthly_avg,
            linewidth=2.5,
            color='#FF6B6B',
            alpha=0.9
        )

        # Add horizontal line for overall average
        if avg_monthly > 0:
            self.ax_trend.axhline(
                y=avg_monthly,
                color='#FFD700',
                linestyle='--',
                linewidth=2,
                alpha=0.8
            )
            # Add text label on the right side of the plot (outside axes)
            self.ax_trend.text(
                1.02,
                avg_monthly,
                f'${avg_monthly:,.0f}/mo',
                color='#FFD700',
                fontsize=10,
                fontweight='bold',
                va='center',
                transform=self.ax_trend.get_yaxis_transform()
            )

        self._style_trend_chart(f"Spending Trend (Rolling {window_days}-Day Avg) - {title_prefix}")

    def _plot_selected_subcategories(self, filtered_data, all_expenses, date_range=None):
        """Plot trends for multiple selected subcategories"""
        if filtered_data.empty:
            self.ax_trend.text(0.5, 0.5, "No data for selection",
                              ha="center", va="center", fontsize=11, color='wheat')
            return

        filtered_data = filtered_data.sort_values('date').copy()

        # Use fixed AVG_WINDOW-day rolling window
        window_days = AVG_WINDOW

        # Use provided date range or create from data's first date to today
        if date_range is not None:
            full_date_range = date_range
        else:
            full_date_range = pd.date_range(
                start=filtered_data['date'].min(),
                end=pd.Timestamp.today().normalize(),
                freq='D'
            )

        # Calculate combined monthly average for selected subcategories
        combined_indexed = filtered_data.set_index('date')
        combined_daily_sum = combined_indexed['amount'].resample('D').sum().fillna(0)
        combined_daily_sum = combined_daily_sum.reindex(full_date_range, fill_value=0)
        total_spending = combined_daily_sum.sum()
        num_days = len(combined_daily_sum)
        combined_avg = (total_spending / num_days) * AVG_WINDOW if num_days > 0 else 0

        # Plot each selected subcategory
        colors = plt.cm.tab10(np.linspace(0, 1, len(self.selected_subcategories)))

        for i, subcategory in enumerate(self.selected_subcategories):
            subcategory_data = filtered_data[filtered_data['subcategory'] == subcategory].copy()

            if subcategory_data.empty:
                # Plot zeros for subcategories with no data in this range
                daily_sum = pd.Series(0, index=full_date_range)
            else:
                subcategory_data = subcategory_data.set_index('date')
                daily_sum = subcategory_data['amount'].resample('D').sum()
                # Reindex to full date range, filling missing dates with 0
                daily_sum = daily_sum.reindex(full_date_range, fill_value=0)

            rolling_avg = daily_sum.rolling(window=window_days, min_periods=1, center=True).mean()
            monthly_avg = rolling_avg * AVG_WINDOW

            # Plot the full line (including zeros after smoothing)
            self.ax_trend.plot(
                monthly_avg.index,
                monthly_avg,
                linewidth=2.5,
                label=subcategory,
                color=colors[i],
                alpha=0.9
            )

        # Add horizontal line for combined average
        if combined_avg > 0:
            self.ax_trend.axhline(
                y=combined_avg,
                color='#FFD700',
                linestyle='--',
                linewidth=2,
                alpha=0.8
            )
            # Add text label on the right side of the plot (outside axes)
            self.ax_trend.text(
                1.02,
                combined_avg,
                f'${combined_avg:,.0f}/mo',
                color='#FFD700',
                fontsize=10,
                fontweight='bold',
                va='center',
                transform=self.ax_trend.get_yaxis_transform()
            )

        self._style_trend_chart(f"Spending Trends (Rolling {window_days}-Day Avg) - {self.selected_category}")

        # Add legend
        legend = self.ax_trend.legend(
            loc='lower left',
            fontsize=9,
            framealpha=0.9,
            bbox_to_anchor=(1, 0)
        )
        for text in legend.get_texts():
            text.set_color('wheat')

    def _plot_subcategory_trends(self, category_expenses):
        """Plot trends for all subcategories in selected category"""
        if category_expenses.empty or "subcategory" not in category_expenses.columns:
            self.ax_trend.text(0.5, 0.5, "No data available",
                              ha="center", va="center", fontsize=11, color='wheat')
            return

        category_expenses = category_expenses.sort_values('date').copy()
        subcategories = category_expenses['subcategory'].dropna().unique()

        if len(subcategories) == 0:
            self.ax_trend.text(0.5, 0.5, "No subcategory data available",
                              ha="center", va="center", fontsize=11, color='wheat')
            return

        # Use fixed AVG_WINDOW-day rolling window
        window_days = AVG_WINDOW

        # Create full date range from first data point to today
        full_date_range = pd.date_range(
            start=category_expenses['date'].min(),
            end=pd.Timestamp.today().normalize(),
            freq='D'
        )

        # Calculate combined category monthly average for the horizontal line
        # True monthly average = total spending / number of days * AVG_WINDOW
        cat_indexed = category_expenses.set_index('date')
        cat_daily_sum = cat_indexed['amount'].resample('D').sum().fillna(0)
        cat_daily_sum = cat_daily_sum.reindex(full_date_range, fill_value=0)
        total_spending = cat_daily_sum.sum()
        num_days = len(cat_daily_sum)
        combined_avg = (total_spending / num_days) * AVG_WINDOW if num_days > 0 else 0

        # Plot each subcategory
        colors = plt.cm.tab10(np.linspace(0, 1, len(subcategories)))

        for i, subcategory in enumerate(subcategories):
            subcategory_data = category_expenses[category_expenses['subcategory'] == subcategory].copy()

            if subcategory_data.empty:
                # Plot zeros for subcategories with no data
                daily_sum = pd.Series(0, index=full_date_range)
            else:
                subcategory_data = subcategory_data.set_index('date')
                daily_sum = subcategory_data['amount'].resample('D').sum()
                # Reindex to full date range, filling missing dates with 0
                daily_sum = daily_sum.reindex(full_date_range, fill_value=0)

            rolling_avg = daily_sum.rolling(window=window_days, min_periods=1, center=True).mean()
            # Convert daily average to monthly average
            monthly_avg = rolling_avg * AVG_WINDOW

            # Highlight selected subcategories
            is_selected = subcategory in self.selected_subcategories
            alpha = 0.9 if is_selected else 0.7
            linewidth = 3.5 if is_selected else 2.0

            # Plot the full line (including zeros after smoothing)
            self.ax_trend.plot(
                monthly_avg.index,
                monthly_avg,
                linewidth=linewidth,
                label=subcategory,
                color=colors[i],
                alpha=alpha
            )

        # Add horizontal line for combined category average
        if combined_avg > 0:
            self.ax_trend.axhline(
                y=combined_avg,
                color='#FFD700',
                linestyle='--',
                linewidth=2,
                alpha=0.8
            )
            # Add text label on the right side of the plot (outside axes)
            self.ax_trend.text(
                1.02,
                combined_avg,
                f'${combined_avg:,.0f}/mo',
                color='#FFD700',
                fontsize=10,
                fontweight='bold',
                va='center',
                transform=self.ax_trend.get_yaxis_transform()
            )

        self._style_trend_chart(f"Spending Trends (Rolling {window_days}-Day Avg) - {self.selected_category}")

        # Add legend
        legend = self.ax_trend.legend(
            loc='lower left',
            fontsize=9,
            framealpha=0.9,
            bbox_to_anchor=(1, 0)
        )
        for text in legend.get_texts():
            text.set_color('wheat')

    def _plot_category_trends(self, expenses):
        """Plot trends for all categories"""
        expenses = expenses.sort_values('date').copy()
        categories = expenses['category'].unique()

        if len(categories) == 0:
            self.ax_trend.text(0.5, 0.5, "No category data available",
                              ha="center", va="center", fontsize=11, color='wheat')
            return

        # Use fixed 31-day rolling window
        window_days = 31

        # Get top categories by total amount
        cat_totals = expenses.groupby('category')['amount'].sum().sort_values(ascending=False)
        top_categories = cat_totals.head(8).index.tolist()

        colors = plt.cm.Set2(np.linspace(0, 1, len(top_categories)))

        for i, category in enumerate(top_categories):
            cat_data = expenses[expenses['category'] == category].copy()

            if cat_data.empty:
                continue

            cat_data = cat_data.set_index('date')
            daily_sum = cat_data['amount'].resample('D').sum().fillna(0)
            rolling_avg = daily_sum.rolling(window=window_days, min_periods=1, center=True).mean()
            # Convert daily average to monthly average
            monthly_avg = rolling_avg * AVG_WINDOW

            mask = monthly_avg > 0
            if mask.sum() > 0:
                self.ax_trend.plot(
                    monthly_avg.index[mask],
                    monthly_avg[mask],
                    linewidth=2.0,
                    label=category,
                    color=colors[i],
                    alpha=0.8
                )

        self._style_trend_chart(f"Spending Trends by Category (Rolling {window_days}-Day Avg)")

        # Add legend
        legend = self.ax_trend.legend(
            loc='lower left',
            fontsize=9,
            framealpha=0.9,
            bbox_to_anchor=(1, 0)
        )
        for text in legend.get_texts():
            text.set_color('wheat')

    def _style_trend_chart(self, title):
        """Apply consistent styling to trend chart"""
        self.ax_trend.set_title(title, fontsize=12, fontweight='bold', color='wheat', pad=10)
        self.ax_trend.set_xlabel("Date", fontsize=10, color='wheat')
        self.ax_trend.set_ylabel("Monthly Average ($)", fontsize=10, color='wheat')
        self.ax_trend.tick_params(colors='white', labelsize=9)
        self.ax_trend.grid(True, alpha=0.3, linestyle='--', color='gray')

        # Rotate x-axis labels
        plt.setp(self.ax_trend.xaxis.get_majorticklabels(), rotation=45, ha='right')

        # Style spines
        for spine in self.ax_trend.spines.values():
            spine.set_color('white')
            spine.set_linewidth(0.5)

    def _on_click(self, event):
        """Handle click events on charts"""
        # Check category chart click
        if event.inaxes == self.ax_category:
            for i, wedge in enumerate(self.category_wedges):
                contains, _ = wedge.contains(event)
                if contains:
                    clicked_category = self.category_names[i]

                    # Don't allow clicking "Other" category
                    if "Other" in clicked_category:
                        return

                    # Double-click on selected category deselects it
                    if event.dblclick and self.selected_category == clicked_category:
                        self.selected_category = None
                        self.selected_subcategories = set()
                    # Single click on same category clears subcategory selection
                    elif self.selected_category == clicked_category:
                        self.selected_subcategories = set()
                    # Click on different category selects it
                    else:
                        self.selected_category = clicked_category
                        self.selected_subcategories = set()

                    self._update_selection_label()
                    self.update_display()
                    return

        # Check subcategory chart click
        elif event.inaxes == self.ax_subcategory:
            for i, wedge in enumerate(self.subcategory_wedges):
                contains, _ = wedge.contains(event)
                if contains:
                    clicked_subcategory = self.subcategory_names[i]

                    # Don't allow clicking "Other"
                    if "Other" in clicked_subcategory:
                        return

                    # Toggle subcategory in/out of selection set
                    if clicked_subcategory in self.selected_subcategories:
                        self.selected_subcategories.remove(clicked_subcategory)
                    else:
                        self.selected_subcategories.add(clicked_subcategory)

                    self._update_selection_label()
                    self.update_display()
                    return

    def _update_selection_label(self):
        """Update the selection indicator label"""
        if self.selected_subcategories:
            subcats = ", ".join(sorted(self.selected_subcategories))
            # Truncate if too long
            if len(subcats) > 40:
                subcats = subcats[:37] + "..."
            self.selection_label.config(
                text=f"Selected: {self.selected_category} > {subcats}"
            )
        elif self.selected_category:
            self.selection_label.config(text=f"Selected: {self.selected_category}")
        else:
            self.selection_label.config(text="")
