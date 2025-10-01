import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import FancyBboxPatch
from matplotlib.path import Path
import matplotlib.patches as mpatches
import seaborn as sns
import pandas as pd
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages


class VisualizationTab:
    def __init__(self, notebook, transaction_manager):
        self.notebook = notebook
        self.transaction_manager = transaction_manager
        self.selected_category = None

        # Main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Visualization")

        # Controls
        self._create_controls()

        # Visualization tabs
        self._create_visualization_tabs()

        # Initial update
        self.update_all_visualizations()

    # ---------------- UI CONTROLS ---------------- #
    def _create_controls(self):
        ctrl_frame = ttk.Frame(self.frame)
        ctrl_frame.pack(fill='x', padx=10, pady=5)

        # Date range - Start date
        ttk.Label(ctrl_frame, text="From:").pack(side=tk.LEFT, padx=(0, 5))
        self.start_date_var = tk.StringVar()
        start_date_frame = ttk.Frame(ctrl_frame)
        start_date_frame.pack(side=tk.LEFT, padx=(0, 5))
        self.start_date_entry = ttk.Entry(start_date_frame, textvariable=self.start_date_var, width=12)
        self.start_date_entry.pack(side=tk.LEFT)
        ttk.Button(start_date_frame, text="📅", width=3, 
                  command=lambda: self._open_calendar('start')).pack(side=tk.LEFT, padx=(2, 0))
        
        # Date range - End date
        ttk.Label(ctrl_frame, text="To:").pack(side=tk.LEFT, padx=(10, 5))
        self.end_date_var = tk.StringVar()
        end_date_frame = ttk.Frame(ctrl_frame)
        end_date_frame.pack(side=tk.LEFT, padx=(0, 15))
        self.end_date_entry = ttk.Entry(end_date_frame, textvariable=self.end_date_var, width=12)
        self.end_date_entry.pack(side=tk.LEFT)
        ttk.Button(end_date_frame, text="📅", width=3,
                  command=lambda: self._open_calendar('end')).pack(side=tk.LEFT, padx=(2, 0))
        
        # Quick date range presets
        ttk.Label(ctrl_frame, text="Quick Range:").pack(side=tk.LEFT, padx=(0, 5))
        preset_options = ["Custom", "Last 7 Days", "Last 30 Days", "Last 90 Days", 
                         "Last 6 Months", "Last Year", "YTD", "All Time"]
        self.preset_var = tk.StringVar(value="All Time")
        ttk.OptionMenu(ctrl_frame, self.preset_var, preset_options[0], *preset_options,
                      command=self._apply_date_preset).pack(side=tk.LEFT, padx=(0, 15))

        # Apply button
        ttk.Button(ctrl_frame, text="Apply Filter",
                  command=self.update_all_visualizations).pack(side=tk.LEFT, padx=5)

        # Export button
        ttk.Button(ctrl_frame, text="Export PDF",
                   command=self.export_pdf).pack(side=tk.LEFT, padx=5)
    
    def _open_calendar(self, date_type):
        """Open a calendar dialog for date selection"""
        try:
            from tkcalendar import Calendar
        except ImportError:
            messagebox.showerror("Missing Package", 
                               "tkcalendar package is required for calendar picker.\n"
                               "Install with: pip install tkcalendar\n\n"
                               "You can still enter dates manually in YYYY-MM-DD format.")
            return
        
        # Create calendar window
        cal_window = tk.Toplevel(self.frame)
        cal_window.title(f"Select {'Start' if date_type == 'start' else 'End'} Date")
        cal_window.geometry("300x320")
        
        # Get current date from entry or use today
        current_date = None
        try:
            date_str = self.start_date_var.get() if date_type == 'start' else self.end_date_var.get()
            if date_str:
                current_date = pd.to_datetime(date_str)
        except:
            pass
        
        if current_date is None:
            current_date = pd.Timestamp.today()
        
        # Create calendar widget with proper datetime object
        cal = Calendar(cal_window, 
                      selectmode='day', 
                      year=current_date.year, 
                      month=current_date.month, 
                      day=current_date.day,
                      date_pattern='yyyy-mm-dd',
                      showweeknumbers=False)
        cal.pack(fill="both", expand=True, padx=10, pady=10)
        
        def select_date():
            selected = cal.get_date()
            if date_type == 'start':
                self.start_date_var.set(selected)
            else:
                self.end_date_var.set(selected)
            cal_window.destroy()
            self.preset_var.set("Custom")
        
        def cancel():
            cal_window.destroy()
        
        # Add buttons
        button_frame = ttk.Frame(cal_window)
        button_frame.pack(pady=5)
        ttk.Button(button_frame, text="Select", command=select_date).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=cancel).pack(side=tk.LEFT, padx=5)
        
        # Center the window
        cal_window.transient(self.frame)
        cal_window.grab_set()
        
        # Center on screen
        cal_window.update_idletasks()
        x = (cal_window.winfo_screenwidth() // 2) - (cal_window.winfo_width() // 2)
        y = (cal_window.winfo_screenheight() // 2) - (cal_window.winfo_height() // 2)
        cal_window.geometry(f"+{x}+{y}")

    def _refresh_category_menus(self, df):
        """No longer needed - removed category/subtype filters"""
        pass
    
    def _apply_date_preset(self, selection):
        """Apply quick date range presets"""
        today = pd.Timestamp.today()
        
        if selection == "Last 7 Days":
            start = today - pd.Timedelta(days=7)
            end = today
        elif selection == "Last 30 Days":
            start = today - pd.Timedelta(days=30)
            end = today
        elif selection == "Last 90 Days":
            start = today - pd.Timedelta(days=90)
            end = today
        elif selection == "Last 6 Months":
            start = today - pd.DateOffset(months=6)
            end = today
        elif selection == "Last Year":
            start = today - pd.DateOffset(years=1)
            end = today
        elif selection == "YTD":
            start = pd.Timestamp(today.year, 1, 1)
            end = today
        elif selection == "All Time":
            # Get date range from data
            df = self.transaction_manager.get_transactions_df()
            if not df.empty:
                start = df['date'].min()
                end = df['date'].max()
            else:
                start = today - pd.DateOffset(years=1)
                end = today
        else:  # Custom
            return
        
        self.start_date_var.set(start.strftime("%Y-%m-%d"))
        self.end_date_var.set(end.strftime("%Y-%m-%d"))
        self.update_all_visualizations()

    # ---------------- VISUALIZATION TABS ---------------- #
    def _create_visualization_tabs(self):
        self.viz_notebook = ttk.Notebook(self.frame)
        self.viz_notebook.pack(fill='both', expand=True, padx=10, pady=5)
        style = ttk.Style()
        style.configure('Dark.TFrame', background='#333333')

        # Tab 1: Flow (Enhanced Sankey)
        sankey_frame = ttk.Frame(self.viz_notebook, style='Dark.TFrame')
        self.viz_notebook.add(sankey_frame, text="Flow")
        self.sankey_fig, self.ax_sankey = plt.subplots(1, 1, figsize=(14, 10))
        self.sankey_canvas = FigureCanvasTkAgg(self.sankey_fig, sankey_frame)
        self.sankey_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Tab 2: Categories (with subtype breakdown)
        cat_frame = ttk.Frame(self.viz_notebook)
        self.viz_notebook.add(cat_frame, text="Categories")
        
        # Create layout with larger category donut
        self.cat_fig = plt.figure(figsize=(14, 10))
        gs = self.cat_fig.add_gridspec(2, 3, hspace=0.3, wspace=0.3, 
                                       height_ratios=[1.2, 1], width_ratios=[2, 1, 0.3])
        self.ax_donut = self.cat_fig.add_subplot(gs[0, 0])
        self.ax_subtype = self.cat_fig.add_subplot(gs[0, 1:])
        self.ax_subtype_trend = self.cat_fig.add_subplot(gs[1, :])
        
        self.cat_canvas = FigureCanvasTkAgg(self.cat_fig, cat_frame)
        self.cat_canvas.get_tk_widget().pack(fill='both', expand=True)
        
        # Connect click event for interactive pie chart
        self.cat_fig.canvas.mpl_connect('button_press_event', self._on_pie_click)

    # ---------------- UPDATE ---------------- #
    def update_all_visualizations(self):
        df = self._get_filtered_data()
        if df.empty:
            self._clear_charts()
            return

        # Store df for click handler
        self.current_df = df

        # Update plots
        self._update_categories(df)
        self._update_sankey(df)

        self.cat_canvas.draw()
        self.sankey_canvas.draw()

    def _get_filtered_data(self):
        df = self.transaction_manager.get_transactions_df()
        if df.empty:
            return df

        # Date filter - custom range
        start_str = self.start_date_var.get().strip()
        end_str = self.end_date_var.get().strip()
        
        try:
            if start_str:
                start_date = pd.to_datetime(start_str)
                df = df[df["date"] >= start_date]
            
            if end_str:
                end_date = pd.to_datetime(end_str)
                df = df[df["date"] <= end_date]
        except Exception as e:
            messagebox.showwarning("Invalid Date", 
                                  f"Invalid date format. Please use YYYY-MM-DD format.\n{str(e)}")
            return pd.DataFrame()

        return df

    # ---------------- CATEGORIES (INTERACTIVE) ---------------- #
    def _update_categories(self, df):
        self.ax_donut.clear()
        self.ax_subtype.clear()
        self.ax_subtype_trend.clear()

        # Dark background
        self.cat_fig.patch.set_facecolor("#1e1e1e")
        self.ax_donut.set_facecolor("#1e1e1e")
        self.ax_subtype.set_facecolor("#1e1e1e")
        self.ax_subtype_trend.set_facecolor("#1e1e1e")

        expenses = df[df["type"] == "Expense"]
        if expenses.empty:
            self.ax_donut.text(0.5, 0.5, "No expenses data", ha="center", va="center")
            self.ax_subtype.text(0.5, 0.5, "No expenses data", ha="center", va="center")
            self.ax_subtype_trend.text(0.5, 0.5, "No expenses data", ha="center", va="center")
            return

        # First pie chart - Categories with <1% combined into "Other"
        cat_sums = expenses.groupby("category")["amount"].sum()
        total_amount = cat_sums.sum()
        
        # Separate categories >= 1% and < 1%
        main_categories = cat_sums[cat_sums / total_amount >= 0.01]
        small_categories = cat_sums[cat_sums / total_amount < 0.01]
        
        # Combine small categories into "Other"
        if not small_categories.empty:
            main_categories = main_categories.copy()
            main_categories["Other (<1%)"] = small_categories.sum()
        
        main_categories = main_categories.sort_values(ascending=False)
        
        # Create donut chart with better colors
        colors = plt.cm.Set3(np.linspace(0, 1, len(main_categories)))
        
        # Use autopct with function to only show percentages >= 5%
        def autopct_format(pct):
            return f'{pct:.1f}%' if pct >= 5 else ''
        
        wedges, texts, autotexts = self.ax_donut.pie(
            main_categories, 
            labels=None,  # Don't show labels on pie
            autopct=autopct_format, 
            startangle=90, 
            pctdistance=0.85,
            colors=colors,
            textprops={'fontsize': 9}
        )
        
        # Make percentage text bold and black
        for autotext in autotexts:
            autotext.set_color('black')
            autotext.set_fontweight('bold')
            autotext.set_fontsize(9)
        
        # Add center circle for donut effect
        centre_circle = plt.Circle((0, 0), 0.70, fc="white")
        self.ax_donut.add_artist(centre_circle)
        
        # Create legend with better positioning
        legend_labels = [f'{cat}: ${amt:,.0f}' for cat, amt in main_categories.items()]
        legend = self.ax_donut.legend(
            wedges, 
            legend_labels,
            title="Categories",
            loc="center left",
            bbox_to_anchor=(1, 0, 0.5, 1),
            fontsize=9,
            title_fontsize=10
        )
        # Set legend text color to wheat
        for text in legend.get_texts():
            text.set_color('wheat')
        legend.get_title().set_color('wheat')
        
        self.ax_donut.set_title("Expenses by Category\n(Click to view subtypes)", 
                               fontsize=12, fontweight='bold', color='wheat', pad=10)
        
        # Store category data for click handling
        self.category_wedges = wedges
        self.category_names = list(main_categories.index)
        
        # Second pie chart - Subtypes for selected category
        if self.selected_category and self.selected_category in expenses["category"].values:
            # Filter expenses for selected category
            category_expenses = expenses[expenses["category"] == self.selected_category]
            
            if "subtype" in category_expenses.columns and not category_expenses["subtype"].isna().all():
                subtype_sums = category_expenses.groupby("subtype")["amount"].sum()
                
                if not subtype_sums.empty:
                    subtype_total = subtype_sums.sum()
                    
                    # Apply same 1% threshold for subtypes
                    main_subtypes = subtype_sums[subtype_sums / subtype_total >= 0.01]
                    small_subtypes = subtype_sums[subtype_sums / subtype_total < 0.01]
                    
                    if not small_subtypes.empty:
                        main_subtypes = main_subtypes.copy()
                        main_subtypes["Other (<1%)"] = small_subtypes.sum()
                    
                    main_subtypes = main_subtypes.sort_values(ascending=False)
                    
                    # Create subtype donut chart
                    colors2 = plt.cm.Pastel1(np.linspace(0, 1, len(main_subtypes)))
                    wedges2, texts2, autotexts2 = self.ax_subtype.pie(
                        main_subtypes,
                        labels=None,
                        autopct=autopct_format,
                        startangle=90,
                        pctdistance=0.85,
                        colors=colors2,
                        textprops={'fontsize': 9}
                    )
                    
                    # Make percentage text bold and black
                    for autotext in autotexts2:
                        autotext.set_color('black')
                        autotext.set_fontweight('bold')
                        autotext.set_fontsize(9)
                    
                    # Add center circle
                    centre_circle2 = plt.Circle((0, 0), 0.70, fc="white")
                    self.ax_subtype.add_artist(centre_circle2)
                    
                    # Create legend for subtypes
                    legend_labels2 = [f'{sub}: ${amt:,.0f}' for sub, amt in main_subtypes.items()]
                    legend2 = self.ax_subtype.legend(
                        wedges2,
                        legend_labels2,
                        title="Subtypes",
                        loc="center left",
                        bbox_to_anchor=(1, 0, 0.5, 1),
                        fontsize=9,
                        title_fontsize=10
                    )
                    # Set legend text color to wheat
                    for text in legend2.get_texts():
                        text.set_color('wheat')
                    legend2.get_title().set_color('wheat')
                    
                    self.ax_subtype.set_title(f"Subtypes - {self.selected_category}\n${subtype_total:,.2f}", 
                                             fontsize=12, fontweight='bold', color='wheat', pad=10)
                    
                    # Update trend chart
                    self._update_subtype_trend(category_expenses)
                else:
                    self.ax_subtype.text(0.5, 0.5, "No subtype data available", 
                                        ha="center", va="center", fontsize=11, color='wheat')
                    self.ax_subtype.set_title(f"Subtypes - {self.selected_category}", 
                                             fontsize=12, fontweight='bold', color='wheat')
                    self.ax_subtype_trend.text(0.5, 0.5, "No subtype data available", 
                                              ha="center", va="center", fontsize=11, color='wheat')
            else:
                self.ax_subtype.text(0.5, 0.5, "No subtype data available", 
                                    ha="center", va="center", fontsize=11, color='wheat')
                self.ax_subtype.set_title(f"Subtypes - {self.selected_category}", 
                                         fontsize=12, fontweight='bold', color='wheat')
                self.ax_subtype_trend.text(0.5, 0.5, "No subtype data available", 
                                          ha="center", va="center", fontsize=11, color='wheat')
        else:
            # Show instruction message
            self.ax_subtype.text(0.5, 0.5, "<- Click a category\nto view subtypes", 
                        ha="center", va="center", fontsize=14, color="wheat", style='italic')
            self.ax_subtype.set_title("Subtype Breakdown", fontsize=12, fontweight='bold', color='wheat')
            
            self.ax_subtype_trend.text(0.5, 0.5, "Select a category to view trends", 
                        ha="center", va="center", fontsize=14, color="wheat", style='italic')
            self.ax_subtype_trend.set_title("Subtype Trends Over Time", fontsize=12, fontweight='bold', color='wheat')
        
        # Add total at bottom of category chart
        self.ax_donut.text(0, -1.3, f"Total Expenses: ${total_amount:,.2f}", 
                          ha='center', fontsize=10, fontweight='bold',
                          bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    def _update_subtype_trend(self, category_expenses):
        """Create a rolling average trend chart for subtypes of the selected category"""
        self.ax_subtype_trend.clear()
        self.ax_subtype_trend.set_facecolor("#1e1e1e")
        
        if category_expenses.empty or "subtype" not in category_expenses.columns:
            self.ax_subtype_trend.text(0.5, 0.5, "No data available", 
                                      ha="center", va="center", fontsize=11, color='wheat')
            return
        
        # Sort by date
        category_expenses = category_expenses.sort_values('date').copy()
        
        # Get unique subtypes
        subtypes = category_expenses['subtype'].dropna().unique()
        
        if len(subtypes) == 0:
            self.ax_subtype_trend.text(0.5, 0.5, "No subtype data available", 
                                      ha="center", va="center", fontsize=11, color='wheat')
            return
        
        # Calculate rolling window size (30 days or 10% of data, whichever is smaller)
        total_days = (category_expenses['date'].max() - category_expenses['date'].min()).days
        window_days = min(30, max(7, total_days // 10))
        
        # Plot each subtype with rolling average
        colors = plt.cm.tab10(np.linspace(0, 1, len(subtypes)))
        
        for i, subtype in enumerate(subtypes):
            subtype_data = category_expenses[category_expenses['subtype'] == subtype].copy()
            
            if subtype_data.empty:
                continue
            
            # Create daily cumulative sum
            subtype_data = subtype_data.set_index('date')
            daily_sum = subtype_data['amount'].resample('D').sum().fillna(0)
            
            # Calculate rolling average
            rolling_avg = daily_sum.rolling(window=window_days, min_periods=1, center=True).mean()
            
            # Plot only non-zero values for cleaner visualization
            mask = rolling_avg > 0
            if mask.sum() > 0:
                self.ax_subtype_trend.plot(
                    rolling_avg.index[mask], 
                    rolling_avg[mask],
                    linewidth=2.5,
                    label=subtype,
                    color=colors[i],
                    alpha=0.85
                )
        
        # Styling
        self.ax_subtype_trend.set_title(
            f"Spending Trends (Rolling {window_days}-Day Average) - {self.selected_category}", 
            fontsize=12, 
            fontweight='bold', 
            color='wheat',
            pad=10
        )
        self.ax_subtype_trend.set_xlabel("Date", fontsize=10, color='wheat')
        self.ax_subtype_trend.set_ylabel("Daily Average ($)", fontsize=10, color='wheat')
        self.ax_subtype_trend.tick_params(colors='white', labelsize=9)
        self.ax_subtype_trend.grid(True, alpha=0.3, linestyle='--', color='gray')
        
        # Rotate x-axis labels
        plt.setp(self.ax_subtype_trend.xaxis.get_majorticklabels(), rotation=45, ha='right')
        
        # Legend with wheat colored text
        legend = self.ax_subtype_trend.legend(
            loc='upper left',
            fontsize=9,
            framealpha=0.9
        )
        for text in legend.get_texts():
            text.set_color('wheat')
        
        # Style spines
        for spine in self.ax_subtype_trend.spines.values():
            spine.set_color('white')
            spine.set_linewidth(0.5)

    def _on_pie_click(self, event):
        """Handle clicks on the category pie chart"""
        if event.inaxes != self.ax_donut:
            return
        
        # Check if click is on a wedge
        for i, wedge in enumerate(self.category_wedges):
            contains, _ = wedge.contains(event)
            if contains:
                clicked_category = self.category_names[i]
                
                # Don't allow clicking on "Other" category
                if "Other" in clicked_category:
                    return
                
                self.selected_category = clicked_category
                
                # Re-render with the selected category
                self._update_categories(self.current_df)
                self.cat_canvas.draw()
                break

    # ---------------- ENHANCED SANKEY DIAGRAM ---------------- #
    def _update_sankey(self, df):
        self.ax_sankey.clear()

        self.sankey_fig.patch.set_facecolor("#1e1e1e")
        self.ax_sankey.set_facecolor("#1e1e1e")

        income = df[df["type"] == "Income"].groupby("category")["amount"].sum().sort_values(ascending=True)
        expense = df[df["type"] == "Expense"].groupby("category")["amount"].sum().sort_values(ascending=True)

        if income.empty or expense.empty:
            self.ax_sankey.text(0.5, 0.5, "Need income and expense data", ha="center", va="center", color='wheat')
            return

        # Calculate totals and proportions
        total_income = income.sum()
        total_expense = expense.sum()
        
        # Add small offset to prevent zero-height boxes
        evener = 0.05
        
        # Vertical spacing calculation
        income_heights = (income / total_income + evener)
        income_heights = income_heights / income_heights.sum()
        expense_heights = (expense / total_expense + evener)
        expense_heights = expense_heights / expense_heights.sum()
        
        # Calculate positions (centered vertically)
        income_positions = []
        expense_positions = []
        
        y_start_income = 0.5 - income_heights.sum() / 2
        y_start_expense = 0.5 - expense_heights.sum() / 2
        
        current_y = y_start_income
        for height in income_heights:
            income_positions.append(current_y + height / 2)
            current_y += height
        
        current_y = y_start_expense
        for height in expense_heights:
            expense_positions.append(current_y + height / 2)
            current_y += height

        # Color schemes
        income_colors = plt.cm.Greens(np.linspace(0.4, 0.8, len(income)))
        expense_colors = plt.cm.Reds(np.linspace(0.4, 0.8, len(expense)))

        def get_font_size(height):
            """Dynamic font sizing based on box height"""
            if height < 0.1:
                return 8
            elif height < 0.25:
                return 10
            elif height < 0.5:
                return 12
            else:
                return 14

        # Draw income nodes (left side)
        for i, (cat, amount) in enumerate(income.items()):
            height = income_heights.iloc[i]
            y_bottom = income_positions[i] - height / 2
            
            rect = FancyBboxPatch(
                (0.05, y_bottom), 0.15, height,
                boxstyle="round,pad=0.01",
                facecolor=income_colors[i],
                edgecolor='darkgreen',
                linewidth=2,
                alpha=0.8,
                zorder=10
            )
            self.ax_sankey.add_patch(rect)
            
            # Label with amount
            self.ax_sankey.text(
                0.125, income_positions[i],
                f"{cat}\n${amount:,.0f}",
                ha='center', va='center',
                fontsize=get_font_size(height), fontweight='bold',
                color='white',
                zorder=11
            )

        # Draw expense nodes (right side)
        for j, (cat, amount) in enumerate(expense.items()):
            height = expense_heights.iloc[j]
            y_bottom = expense_positions[j] - height / 2
            
            rect = FancyBboxPatch(
                (0.80, y_bottom), 0.15, height,
                boxstyle="round,pad=0.01",
                facecolor=expense_colors[j],
                edgecolor='darkred',
                linewidth=2,
                alpha=0.8,
                zorder=10
            )
            self.ax_sankey.add_patch(rect)
            
            # Label with amount
            self.ax_sankey.text(
                0.875, expense_positions[j],
                f"{cat}\n${amount:,.0f}",
                ha='center', va='center',
                fontsize=get_font_size(height), fontweight='bold',
                color='white',
                zorder=11
            )

        # Draw flows between income and expense
        for i, (inc_cat, inc_amount) in enumerate(income.items()):
            inc_height = income_heights.iloc[i]
            inc_y = income_positions[i]
            
            for j, (exp_cat, exp_amount) in enumerate(expense.items()):
                exp_height = expense_heights.iloc[j]
                exp_y = expense_positions[j]
                
                # Flow proportional to smaller of the two
                flow_proportion = min(inc_amount / total_income, exp_amount / total_expense)
                
                # Create curved path for flow
                x_start, x_end = 0.20, 0.80
                y_start_top = inc_y + inc_height * 0.3
                y_start_bot = inc_y - inc_height * 0.3
                y_end_top = exp_y + exp_height * 0.3
                y_end_bot = exp_y - exp_height * 0.3
                
                # Bezier curve control points
                ctrl_x = 0.5
                
                verts = [
                    (x_start, y_start_top),
                    (ctrl_x, y_start_top),
                    (ctrl_x, y_end_top),
                    (x_end, y_end_top),
                    (x_end, y_end_bot),
                    (ctrl_x, y_end_bot),
                    (ctrl_x, y_start_bot),
                    (x_start, y_start_bot),
                    (x_start, y_start_top)
                ]
                
                codes = [
                    Path.MOVETO,
                    Path.CURVE4, Path.CURVE4, Path.CURVE4,
                    Path.LINETO,
                    Path.CURVE4, Path.CURVE4, Path.CURVE4,
                    Path.CLOSEPOLY
                ]
                
                path = Path(verts, codes)
                patch = mpatches.PathPatch(
                    path,
                    facecolor='steelblue',
                    alpha=0.15,
                    edgecolor='none',
                    zorder=1
                )
                self.ax_sankey.add_patch(patch)

        # Add summary text
        net_flow = total_income - total_expense
        summary_text = f"Total Income: ${total_income:,.2f}\nTotal Expenses: ${total_expense:,.2f}\nNet: ${net_flow:,.2f}"
        
        self.ax_sankey.text(
            0.5, 0.05,
            summary_text,
            ha='center', va='bottom',
            fontsize=12,
            bbox=dict(boxstyle='round', facecolor='white', alpha=0.8),
            fontweight='bold'
        )

        # Final layout
        self.ax_sankey.set_xlim(0, 1)
        self.ax_sankey.set_ylim(0, 1)
        self.ax_sankey.axis("off")
        self.ax_sankey.set_title(
            "Income → Expense Flow",
            fontsize=16, fontweight="bold", pad=20, color="wheat"
        )

    # ---------------- UTILITIES ---------------- #
    def _clear_charts(self):
        for ax in [self.ax_donut, self.ax_subtype, self.ax_subtype_trend, self.ax_sankey]:
            ax.clear()
            ax.set_facecolor("#1e1e1e")
            ax.text(0.5, 0.5, "No data available", ha="center", va="center", color='wheat')

        self.cat_canvas.draw()
        self.sankey_canvas.draw()

    def export_pdf(self):
        df = self._get_filtered_data()
        if df.empty:
            messagebox.showinfo("No Data", "No transactions to export.")
            return

        file_path = filedialog.asksaveasfilename(defaultextension=".pdf",
                                                 filetypes=[("PDF files", "*.pdf")])
        if not file_path:
            return

        try:
            with PdfPages(file_path) as pdf:
                self.sankey_fig.savefig(pdf, bbox_inches="tight")
                self.cat_fig.savefig(pdf, bbox_inches="tight")
            messagebox.showinfo("Export Successful", f"Charts exported to {file_path}")
        except Exception as e:
            messagebox.showerror("Export Failed", str(e))