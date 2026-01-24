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
import tkinter as tk
from tkcalendar import Calendar, DateEntry
import datetime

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

        # Create calendar window
        cal_window = tk.Toplevel(self.frame)
        cal_window.title(f"Select {'Start' if date_type == 'start' else 'End'} Date")
        cal_window.geometry("300x320")

        # Get current date from entry or use today
        current_year = datetime.date.today().year
        current_month = datetime.date.today().month
        current_day = datetime.date.today().day

        try:
            date_str = self.start_date_var.get() if date_type == 'start' else self.end_date_var.get()
            if date_str:
                parsed_date = pd.to_datetime(date_str)
                current_year = parsed_date.year
                current_month = parsed_date.month
                current_day = parsed_date.day
        except:
            pass

        # Create calendar widget - minimal parameters for compatibility
        try:
            cal = Calendar(cal_window,
                          selectmode='day',
                          year=current_year,
                          month=current_month,
                          day=current_day)
            cal.pack(fill="both", expand=True, padx=10, pady=10)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to create calendar widget: {str(e)}\n\n"
                               "You can still enter dates manually in YYYY-MM-DD format.")
            cal_window.destroy()
            return

        def select_date():
            try:
                # Get date and format it properly
                selected_date = cal.get_date()
                # Parse the date string and reformat to YYYY-MM-DD
                try:
                    # Try to parse the date (format may vary by tkcalendar version)
                    if isinstance(selected_date, str):
                        # Try different common formats
                        for fmt in ['%m/%d/%y', '%m/%d/%Y', '%Y-%m-%d', '%d/%m/%Y', '%d/%m/%y']:
                            try:
                                parsed = datetime.datetime.strptime(selected_date, fmt)
                                formatted_date = parsed.strftime('%Y-%m-%d')
                                break
                            except ValueError:
                                continue
                        else:
                            # If no format worked, use the string as-is
                            formatted_date = selected_date
                    else:
                        formatted_date = selected_date.strftime('%Y-%m-%d')
                except:
                    formatted_date = str(selected_date)

                if date_type == 'start':
                    self.start_date_var.set(formatted_date)
                else:
                    self.end_date_var.set(formatted_date)
                self.preset_var.set("Custom")
                cal_window.destroy()
            except Exception as e:
                messagebox.showerror("Error", f"Error selecting date: {str(e)}")

        def cancel():
            cal_window.destroy()

        # Add buttons
        button_frame = ttk.Frame(cal_window)
        button_frame.pack(pady=5)
        ttk.Button(button_frame, text="Select", command=select_date).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=cancel).pack(side=tk.LEFT, padx=5)

        # Center the window
        try:
            cal_window.transient(self.frame)
            cal_window.grab_set()
        except:
            pass

        # Center on screen
        try:
            cal_window.update_idletasks()
            x = (cal_window.winfo_screenwidth() // 2) - (cal_window.winfo_width() // 2)
            y = (cal_window.winfo_screenheight() // 2) - (cal_window.winfo_height() // 2)
            cal_window.geometry(f"+{x}+{y}")
        except:
            pass

    def _refresh_category_menus(self, df):
        """No longer needed - removed category/subcategory filters"""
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
        self.sankey_fig, self.ax_sankey = plt.subplots(1, 1, figsize=(18, 14))
        self.sankey_canvas = FigureCanvasTkAgg(self.sankey_fig, sankey_frame)
        self.sankey_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Tab 2: Categories (with subcategory breakdown)
        cat_frame = ttk.Frame(self.viz_notebook)
        self.viz_notebook.add(cat_frame, text="Categories")

        # Create layout with larger category donut
        self.cat_fig = plt.figure(figsize=(14, 10))
        gs = self.cat_fig.add_gridspec(2, 3, hspace=0.3, wspace=0.3,
                                       height_ratios=[1.2, 1], width_ratios=[2, 1, 0.3])
        self.ax_donut = self.cat_fig.add_subplot(gs[0, 0])
        self.ax_subcategory = self.cat_fig.add_subplot(gs[0, 1:])
        self.ax_subcategory_trend = self.cat_fig.add_subplot(gs[1, :])

        self.cat_canvas = FigureCanvasTkAgg(self.cat_fig, cat_frame)
        self.cat_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Connect click event for interactive pie chart
        self.cat_fig.canvas.mpl_connect('button_press_event', self._on_pie_click)

        # Tab 3: Timeline (Monthly/Yearly breakdown)
        timeline_frame = ttk.Frame(self.viz_notebook)
        self.viz_notebook.add(timeline_frame, text="Timeline")

        # Timeline controls
        timeline_ctrl_frame = ttk.Frame(timeline_frame)
        timeline_ctrl_frame.pack(fill='x', padx=10, pady=5)

        # View mode (Monthly/Yearly)
        ttk.Label(timeline_ctrl_frame, text="View:").pack(side=tk.LEFT, padx=(0, 5))
        self.timeline_mode_var = tk.StringVar(value="Monthly")
        ttk.Radiobutton(timeline_ctrl_frame, text="Monthly", variable=self.timeline_mode_var,
                       value="Monthly", command=self._update_timeline_period_selector).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(timeline_ctrl_frame, text="Yearly", variable=self.timeline_mode_var,
                       value="Yearly", command=self._update_timeline_period_selector).pack(side=tk.LEFT, padx=5)

        # Period selector
        ttk.Label(timeline_ctrl_frame, text="Period:").pack(side=tk.LEFT, padx=(20, 5))
        self.timeline_period_var = tk.StringVar()
        self.timeline_period_menu = ttk.OptionMenu(timeline_ctrl_frame, self.timeline_period_var, "")
        self.timeline_period_menu.pack(side=tk.LEFT, padx=5)

        # Create paned window for table and chart
        timeline_paned = ttk.PanedWindow(timeline_frame, orient=tk.VERTICAL)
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

        # Initialize period selector
        self._update_timeline_period_selector()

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
        self.ax_subcategory.clear()
        self.ax_subcategory_trend.clear()

        # Dark background
        self.cat_fig.patch.set_facecolor("#1e1e1e")
        self.ax_donut.set_facecolor("#1e1e1e")
        self.ax_subcategory.set_facecolor("#1e1e1e")
        self.ax_subcategory_trend.set_facecolor("#1e1e1e")

        expenses = df[df["type"] == "Expense"]
        if expenses.empty:
            self.ax_donut.text(0.5, 0.5, "No expenses data", ha="center", va="center")
            self.ax_subcategory.text(0.5, 0.5, "No expenses data", ha="center", va="center")
            self.ax_subcategory_trend.text(0.5, 0.5, "No expenses data", ha="center", va="center")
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
        
        self.ax_donut.set_title("Expenses by Category\n(Click to view subcategories)", 
                               fontsize=12, fontweight='bold', color='wheat', pad=10)
        
        # Store category data for click handling
        self.category_wedges = wedges
        self.category_names = list(main_categories.index)
        
        # Second pie chart - subcategories for selected category
        if self.selected_category and self.selected_category in expenses["category"].values:
            # Filter expenses for selected category
            category_expenses = expenses[expenses["category"] == self.selected_category]
            
            if "subcategory" in category_expenses.columns and not category_expenses["subcategory"].isna().all():
                subcategory_sums = category_expenses.groupby("subcategory")["amount"].sum()
                
                if not subcategory_sums.empty:
                    subcategory_total = subcategory_sums.sum()
                    
                    # Apply same 1% threshold for subcategories
                    main_subcategories = subcategory_sums[subcategory_sums / subcategory_total >= 0.01]
                    small_subcategories = subcategory_sums[subcategory_sums / subcategory_total < 0.01]
                    
                    if not small_subcategories.empty:
                        main_subcategories = main_subcategories.copy()
                        main_subcategories["Other (<1%)"] = small_subcategories.sum()
                    
                    main_subcategories = main_subcategories.sort_values(ascending=False)
                    
                    # Create subcategory donut chart
                    colors2 = plt.cm.Pastel1(np.linspace(0, 1, len(main_subcategories)))
                    wedges2, texts2, autotexts2 = self.ax_subcategory.pie(
                        main_subcategories,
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
                    self.ax_subcategory.add_artist(centre_circle2)
                    
                    # Create legend for subcategories
                    legend_labels2 = [f'{sub}: ${amt:,.0f}' for sub, amt in main_subcategories.items()]
                    legend2 = self.ax_subcategory.legend(
                        wedges2,
                        legend_labels2,
                        title="subcategories",
                        loc="center left",
                        bbox_to_anchor=(1, 0, 0.5, 1),
                        fontsize=9,
                        title_fontsize=10
                    )
                    # Set legend text color to wheat
                    for text in legend2.get_texts():
                        text.set_color('wheat')
                    legend2.get_title().set_color('wheat')
                    
                    self.ax_subcategory.set_title(f"subcategories - {self.selected_category}\n${subcategory_total:,.2f}", 
                                             fontsize=12, fontweight='bold', color='wheat', pad=10)
                    
                    # Update trend chart
                    self._update_subcategory_trend(category_expenses)
                else:
                    self.ax_subcategory.text(0.5, 0.5, "No subcategory data available", 
                                        ha="center", va="center", fontsize=11, color='wheat')
                    self.ax_subcategory.set_title(f"subcategories - {self.selected_category}", 
                                             fontsize=12, fontweight='bold', color='wheat')
                    self.ax_subcategory_trend.text(0.5, 0.5, "No subcategory data available", 
                                              ha="center", va="center", fontsize=11, color='wheat')
            else:
                self.ax_subcategory.text(0.5, 0.5, "No subcategory data available", 
                                    ha="center", va="center", fontsize=11, color='wheat')
                self.ax_subcategory.set_title(f"subcategories - {self.selected_category}", 
                                         fontsize=12, fontweight='bold', color='wheat')
                self.ax_subcategory_trend.text(0.5, 0.5, "No subcategory data available", 
                                          ha="center", va="center", fontsize=11, color='wheat')
        else:
            # Show instruction message
            self.ax_subcategory.text(0.5, 0.5, "<- Click a category\nto view subcategories", 
                        ha="center", va="center", fontsize=14, color="wheat", style='italic')
            self.ax_subcategory.set_title("Subcategory Breakdown", fontsize=12, fontweight='bold', color='wheat')
            
            self.ax_subcategory_trend.text(0.5, 0.5, "Select a category to view trends", 
                        ha="center", va="center", fontsize=14, color="wheat", style='italic')
            self.ax_subcategory_trend.set_title("Subcategory Trends Over Time", fontsize=12, fontweight='bold', color='wheat')
        
        # Add total at bottom of category chart
        self.ax_donut.text(0, -1.3, f"Total Expenses: ${total_amount:,.2f}", 
                          ha='center', fontsize=10, fontweight='bold',
                          bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    def _update_subcategory_trend(self, category_expenses):
        """Create a rolling average trend chart for subcategories of the selected category"""
        self.ax_subcategory_trend.clear()
        self.ax_subcategory_trend.set_facecolor("#1e1e1e")
        
        if category_expenses.empty or "subcategory" not in category_expenses.columns:
            self.ax_subcategory_trend.text(0.5, 0.5, "No data available", 
                                      ha="center", va="center", fontsize=11, color='wheat')
            return
        
        # Sort by date
        category_expenses = category_expenses.sort_values('date').copy()
        
        # Get unique subcategories
        subcategories = category_expenses['subcategory'].dropna().unique()
        
        if len(subcategories) == 0:
            self.ax_subcategory_trend.text(0.5, 0.5, "No subcategory data available", 
                                      ha="center", va="center", fontsize=11, color='wheat')
            return
        
        # Calculate rolling window size (30 days or 10% of data, whichever is smaller)
        total_days = (category_expenses['date'].max() - category_expenses['date'].min()).days
        window_days = min(30, max(7, total_days // 10))
        
        # Plot each subcategory with rolling average
        colors = plt.cm.tab10(np.linspace(0, 1, len(subcategories)))
        
        for i, subcategory in enumerate(subcategories):
            subcategory_data = category_expenses[category_expenses['subcategory'] == subcategory].copy()
            
            if subcategory_data.empty:
                continue
            
            # Create daily cumulative sum
            subcategory_data = subcategory_data.set_index('date')
            daily_sum = subcategory_data['amount'].resample('D').sum().fillna(0)
            
            # Calculate rolling average
            rolling_avg = daily_sum.rolling(window=window_days, min_periods=1, center=True).mean()
            
            # Plot only non-zero values for cleaner visualization
            mask = rolling_avg > 0
            if mask.sum() > 0:
                self.ax_subcategory_trend.plot(
                    rolling_avg.index[mask], 
                    rolling_avg[mask],
                    linewidth=2.5,
                    label=subcategory,
                    color=colors[i],
                    alpha=0.85
                )
        
        # Styling
        self.ax_subcategory_trend.set_title(
            f"Spending Trends (Rolling {window_days}-Day Average) - {self.selected_category}", 
            fontsize=12, 
            fontweight='bold', 
            color='wheat',
            pad=10
        )
        self.ax_subcategory_trend.set_xlabel("Date", fontsize=10, color='wheat')
        self.ax_subcategory_trend.set_ylabel("Daily Average ($)", fontsize=10, color='wheat')
        self.ax_subcategory_trend.tick_params(colors='white', labelsize=9)
        self.ax_subcategory_trend.grid(True, alpha=0.3, linestyle='--', color='gray')
        
        # Rotate x-axis labels
        plt.setp(self.ax_subcategory_trend.xaxis.get_majorticklabels(), rotation=45, ha='right')
        
        # Legend with wheat colored text
        legend = self.ax_subcategory_trend.legend(
            loc='upper left',
            fontsize=9,
            framealpha=0.9,
            bbox_to_anchor=(1, 0, 0.5, 1)
        )
        for text in legend.get_texts():
            text.set_color('wheat')
        
        # Style spines
        for spine in self.ax_subcategory_trend.spines.values():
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

    # ---------------- TIMELINE TAB ---------------- #
    def _update_timeline_period_selector(self):
        """Update the period selector options based on view mode"""
        df = self.transaction_manager.get_transactions_df()

        if df.empty:
            return

        mode = self.timeline_mode_var.get()

        # Get available periods from data
        if mode == "Monthly":
            # Generate list of available months
            df['year_month'] = df['date'].dt.to_period('M')
            periods = df['year_month'].unique()
            periods = sorted(periods, reverse=True)
            period_options = [str(p) for p in periods]
        else:  # Yearly
            # Generate list of available years
            years = df['date'].dt.year.unique()
            years = sorted(years, reverse=True)
            period_options = [str(y) for y in years]

        # Update the OptionMenu
        menu = self.timeline_period_menu["menu"]
        menu.delete(0, "end")

        if period_options:
            for option in period_options:
                menu.add_command(label=option,
                               command=lambda value=option: self._on_period_selected(value))

            # Set default to last year if in Yearly mode, otherwise most recent period
            if mode == "Yearly" and len(period_options) > 0:
                # Try to find the most recent complete year, or just use the first option
                self.timeline_period_var.set(period_options[0])
            else:
                self.timeline_period_var.set(period_options[0])

            # Auto-update the timeline view
            self._update_timeline()
        else:
            self.timeline_period_var.set("No data")

    def _on_period_selected(self, value):
        """Handle period selection change"""
        self.timeline_period_var.set(value)
        self._update_timeline()

    def _update_timeline(self):
        """Update the timeline breakdown table and chart"""
        df = self.transaction_manager.get_transactions_df()

        if df.empty:
            self._clear_timeline()
            return

        mode = self.timeline_mode_var.get()
        period = self.timeline_period_var.get()

        if not period or period == "No data":
            self._clear_timeline()
            return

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
        """Update timeline for monthly view (week-by-week breakdown)"""
        # Clear existing data
        self.timeline_tree.delete(*self.timeline_tree.get_children())

        # Group by week and category
        df['week_start'] = df['date'] - pd.to_timedelta(df['date'].dt.dayofweek, unit='d')
        week_category_data = df.groupby(['week_start', 'category', 'type'])['amount'].sum().reset_index()

        # Get all unique categories
        all_categories = sorted(df['category'].unique())

        # Get all unique weeks
        weeks = sorted(df['week_start'].unique())

        # Configure treeview columns
        columns = ['Week'] + all_categories + ['Total']
        self.timeline_tree['columns'] = columns
        self.timeline_tree['show'] = 'headings'

        for col in columns:
            self.timeline_tree.heading(col, text=col)
            self.timeline_tree.column(col, width=100, anchor='center')

        # Prepare data for chart
        chart_data = {cat: [] for cat in all_categories}
        week_labels = []

        # Populate table and prepare chart data
        for week in weeks:
            week_data = week_category_data[week_category_data['week_start'] == week]
            week_str = week.strftime('%Y-%m-%d')
            week_labels.append(week_str)

            row_values = [week_str]
            week_total = 0

            for cat in all_categories:
                cat_data = week_data[week_data['category'] == cat]

                # Sum all transaction types for this category
                amount = cat_data['amount'].sum()

                chart_data[cat].append(amount)
                row_values.append(f"${amount:,.2f}" if amount > 0 else "-")
                week_total += amount

            row_values.append(f"${week_total:,.2f}")
            self.timeline_tree.insert('', 'end', values=row_values)

        # Create stacked bar chart
        self._create_stacked_bar_chart(week_labels, chart_data, "Weekly Breakdown")

    def _update_timeline_yearly(self, df):
        """Update timeline for yearly view (month-by-month breakdown)"""
        # Clear existing data
        self.timeline_tree.delete(*self.timeline_tree.get_children())

        # Group by month and category
        df['month'] = df['date'].dt.to_period('M')
        month_category_data = df.groupby(['month', 'category', 'type'])['amount'].sum().reset_index()

        # Get all unique categories
        all_categories = sorted(df['category'].unique())

        # Get all unique months
        months = sorted(df['month'].unique())

        # Configure treeview columns
        columns = ['Month'] + all_categories + ['Total']
        self.timeline_tree['columns'] = columns
        self.timeline_tree['show'] = 'headings'

        for col in columns:
            self.timeline_tree.heading(col, text=col)
            self.timeline_tree.column(col, width=100, anchor='center')

        # Prepare data for chart
        chart_data = {cat: [] for cat in all_categories}
        month_labels = []

        # Populate table and prepare chart data
        for month in months:
            month_data = month_category_data[month_category_data['month'] == month]
            month_str = str(month)
            month_labels.append(month_str)

            row_values = [month_str]
            month_total = 0

            for cat in all_categories:
                cat_data = month_data[month_data['category'] == cat]

                # Sum all transaction types for this category
                amount = cat_data['amount'].sum()

                chart_data[cat].append(amount)
                row_values.append(f"${amount:,.2f}" if amount > 0 else "-")
                month_total += amount

            row_values.append(f"${month_total:,.2f}")
            self.timeline_tree.insert('', 'end', values=row_values)

        # Create stacked bar chart
        self._create_stacked_bar_chart(month_labels, chart_data, "Monthly Breakdown")

    def _create_stacked_bar_chart(self, labels, data, title):
        """Create a stacked bar chart from the provided data"""
        self.ax_timeline.clear()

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

        # Color palette
        colors = plt.cm.Set3(np.linspace(0, 1, len(categories)))

        # Create stacked bars
        bottom = np.zeros(len(labels))

        for i, cat in enumerate(categories):
            values = data[cat]
            self.ax_timeline.bar(x, values, width, label=cat, bottom=bottom,
                               color=colors[i], edgecolor='white', linewidth=0.5)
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
        """Clear timeline tab when no data is available"""
        self.timeline_tree.delete(*self.timeline_tree.get_children())
        self.ax_timeline.clear()
        self.ax_timeline.set_facecolor("#1e1e1e")
        self.ax_timeline.text(0.5, 0.5, "No data available for selected period",
                             ha="center", va="center", fontsize=14, color='wheat')
        self.timeline_canvas.draw()

  # ============================================================
# PART 1: Updated Sankey Visualization Method
# ============================================================

    def _update_sankey(self, df):
        """Updated Sankey: Sum of savings in layer 2, breakdown in layer 3"""
        self.ax_sankey.clear()

        self.sankey_fig.patch.set_facecolor("#1e1e1e")
        self.ax_sankey.set_facecolor("#1e1e1e")

        # Layer 1: Income sources ONLY (by category)
        income_raw = df[df["type"] == "Income"].groupby("category")["amount"].sum().sort_values(ascending=True)
        
        # Layer 4: Expense categories ONLY
        expense_raw = df[df["type"] == "Expense"].groupby("category")["amount"].sum().sort_values(ascending=True)
        
        # Retirement/Savings for layers 2 & 3
        savings_raw = df[df["type"] == "Retirement/Savings"].groupby("category")["amount"].sum().sort_values(ascending=True)

        # Calculate totals
        total_income = income_raw.sum()
        total_expense = expense_raw.sum() if not expense_raw.empty else 0
        total_savings = savings_raw.sum() if not savings_raw.empty else 0
        net_savings = total_income - total_expense - total_savings

        def aggregate_small_categories(data, total, threshold=0.05):
            """Combine categories less than threshold into 'Other'"""
            if total == 0 or data.empty:
                return data
            main_cats = data[data / total >= threshold]
            small_cats = data[data / total < threshold]
            
            if not small_cats.empty:
                result = main_cats.copy()
                result["Other"] = small_cats.sum()
                return result.sort_values(ascending=True)
            return data.sort_values(ascending=True)

        income = aggregate_small_categories(income_raw, total_income)
        expense = aggregate_small_categories(expense_raw, total_expense) if not expense_raw.empty else pd.Series()

        if income.empty:
            self.ax_sankey.text(0.5, 0.5, "Need income data", ha="center", va="center", color='wheat')
            return

        # Layer 2: Combined income + Total Retirement/Savings
        combined_layer = pd.Series({
            'Total Income': total_income,
            'Retirement/Savings': total_savings
        })
        combined_layer = combined_layer[combined_layer > 0].sort_values(ascending=True)
        
        # Layer 3: Allocation split with retirement/savings breakdown
        allocation_layer = pd.Series({
            'Expenses': total_expense,
            'Net Savings': net_savings
        })
        
        # Add individual retirement/savings categories to layer 3
        if not savings_raw.empty:
            for cat, amount in savings_raw.items():
                allocation_layer[f"Savings: {cat}"] = amount
        
        allocation_layer = allocation_layer[allocation_layer >= 0].sort_values(ascending=True)

        def get_font_size(height):
            """Dynamic font sizing based on box height"""
            
            if height < 0.1:
                return 7
            elif height < 0.25:
                return 10
            elif height < 0.5:
                return 12
            else:
                return 14

        def create_node_positions(data, total, evener=0.06, buffer=0.025):
            """Calculate normalized heights and positions for nodes"""
            heights = (data / total + evener)
            heights = heights / heights.sum() * (0.85 - (buffer * (len(heights)-1)))
            
            positions = []
            y_start = 0.05
            current_y = y_start
            
            for height in heights:
                positions.append(current_y + height / 2)
                current_y += height + buffer
            
            return heights, positions

        def draw_flow(x_start, y_start, h_start, x_end, y_end, h_end, color, alpha=0.2):
            """Draw a curved flow between two nodes"""
            y_start_top = y_start + h_start * 0.4
            y_start_bot = y_start - h_start * 0.4
            y_end_top = y_end + h_end * 0.4
            y_end_bot = y_end - h_end * 0.4
            
            ctrl_x = (x_start + x_end) / 2
            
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
                facecolor=color,
                alpha=alpha,
                edgecolor='wheat',
                zorder=1
            )
            self.ax_sankey.add_patch(patch)

        # Calculate positions for all layers
        income_heights, income_positions = create_node_positions(income, total_income)
        
        # Layer 2: Income + Retirement/Savings nodes
        total_layer2 = total_income + total_savings
        combined_heights, combined_positions = create_node_positions(combined_layer, total_layer2)
        
        # Layer 3: Allocation split (includes retirement/savings breakdown)
        allocation_heights, allocation_positions = create_node_positions(allocation_layer, total_income)
        
        # Layer 4: Expense categories ONLY
        if not expense.empty:
            expense_heights, expense_positions = create_node_positions(expense, total_expense)
        else:
            expense_heights, expense_positions = pd.Series(), []

        # Color schemes
        income_colors = plt.cm.Greens(np.linspace(0.5, 0.85, len(income)))
        
        # Layer 2 colors
        combined_colors_map = {
            'Total Income': '#2E7D32',
            'Retirement/Savings': '#2196F3'
        }
        
        # Allocation layer colors
        allocation_colors_map = {}
        for label in allocation_layer.index:
            if label.startswith('Savings:'):
                allocation_colors_map[label] = '#2196F3'  # Blue for savings
            elif label == 'Net Savings':
                allocation_colors_map[label] = '#4CAF50'  # Green for net
            else:
                allocation_colors_map[label] = '#FF6B6B'  # Red for expenses
        
        expense_colors = plt.cm.Reds(np.linspace(0.5, 0.85, len(expense))) if not expense.empty else []

        box_width = 0.12
        box_gap = 0.15333
        layer_diff = box_width + box_gap

        # === LAYER 1: Income Sources ONLY (Far Left) ===
        x_layer1 = 0.03
        for i, (cat, amount) in enumerate(income.items()):
            height = income_heights.iloc[i]
            y_bottom = income_positions[i] - height / 2
            
            rect = FancyBboxPatch(
                (x_layer1, y_bottom), box_width, height,
                boxstyle="round,pad=0.01",
                facecolor=income_colors[i],
                edgecolor='wheat',
                linewidth=2.5,
                alpha=0.85,
                zorder=10
            )
            self.ax_sankey.add_patch(rect)
            
            self.ax_sankey.text(
                x_layer1 + box_width/2, income_positions[i],
                f"{cat}\n${amount:,.0f}",
                ha='center', va='center',
                fontsize=get_font_size(height), 
                fontweight='bold',
                color='white',
                zorder=11
            )

        # === LAYER 2: Total Income + Total Retirement/Savings ===
        x_layer2 = x_layer1 + layer_diff
        combined_data = list(combined_layer.items())
        
        for i, (label, amount) in enumerate(combined_data):
            height = combined_heights.iloc[i]
            y_bottom = combined_positions[i] - height / 2
            
            color = combined_colors_map.get(label, '#808080')
            
            rect = FancyBboxPatch(
                (x_layer2, y_bottom), box_width, height,
                boxstyle="round,pad=0.01",
                facecolor=color,
                edgecolor='wheat',
                linewidth=2.5,
                alpha=0.9,
                zorder=10
            )
            self.ax_sankey.add_patch(rect)
            
            self.ax_sankey.text(
                x_layer2 + box_width/2, combined_positions[i],
                f"{label}\n${amount:,.0f}",
                ha='center', va='center',
                fontsize=get_font_size(height),
                fontweight='bold',
                color='white',
                zorder=11
            )

        # === LAYER 3: Allocation Split (includes Retirement/Savings breakdown) ===
        x_layer3 = x_layer2 + layer_diff
        allocation_data = list(allocation_layer.items())
        
        for i, (label, amount) in enumerate(allocation_data):
            height = allocation_heights.iloc[i]
            y_bottom = allocation_positions[i] - height / 2
            
            color = allocation_colors_map.get(label, '#808080')
            
            rect = FancyBboxPatch(
                (x_layer3, y_bottom), box_width, height,
                boxstyle="round,pad=0.01",
                facecolor=color,
                edgecolor='wheat',
                linewidth=2.5,
                alpha=0.9,
                zorder=10
            )
            self.ax_sankey.add_patch(rect)
            
            percentage = (amount / total_income * 100) if total_income > 0 else 0
            
            # Clean label for display
            display_label = label.replace("Savings: ", "")
            
            self.ax_sankey.text(
                x_layer3 + box_width/2, allocation_positions[i],
                f"{display_label}\n${amount:,.0f}\n({percentage:.1f}%)",
                ha='center', va='center',
                fontsize=get_font_size(height) + 1,
                fontweight='bold',
                color='white',
                zorder=11
            )

        # === LAYER 4: Expense Categories ONLY ===
        x_layer4 = x_layer3 + layer_diff
        
        if not expense.empty:
            for i, (cat, amount) in enumerate(expense.items()):
                height = expense_heights.iloc[i]
                y_bottom = expense_positions[i] - height / 2
                
                rect = FancyBboxPatch(
                    (x_layer4, y_bottom), box_width, height,
                    boxstyle="round,pad=0.008",
                    facecolor=expense_colors[i],
                    edgecolor='wheat',
                    linewidth=2.5,
                    alpha=0.85,
                    zorder=10
                )
                self.ax_sankey.add_patch(rect)
                
                perc_amount = amount/total_income * 100
                self.ax_sankey.text(
                    x_layer4 + box_width/2, expense_positions[i],
                    f"{cat}\n${amount:,.0f}\n({perc_amount:.1f}%)",
                    ha='center', va='center',
                    fontsize=get_font_size(height),
                    fontweight='bold',
                    color='white',
                    zorder=11
                )

        # === FLOWS: Layer 1 → Layer 2 (Income to Total Income node) ===
        # Find Total Income node index in layer 2
        total_income_idx = [i for i, (label, _) in enumerate(combined_data) if label == 'Total Income']
        if total_income_idx:
            total_income_idx = total_income_idx[0]
            for i, (inc_cat, inc_amount) in enumerate(income.items()):
                draw_flow(
                    x_layer1 + box_width, income_positions[i], income_heights.iloc[i],
                    x_layer2, combined_positions[total_income_idx], combined_heights.iloc[total_income_idx],
                    color='#66BB6A',
                    alpha=0.12
                )

        # === FLOWS: Layer 2 → Layer 3 ===
        # Total Income flows to Expenses and Net Savings
        if total_income_idx:
            for j, (label, amount) in enumerate(allocation_data):
                if label == 'Expenses' or label == 'Net Savings':
                    flow_color = '#FFA726' if label == 'Expenses' else '#4CAF50'
                    draw_flow(
                        x_layer2 + box_width, combined_positions[total_income_idx], combined_heights.iloc[total_income_idx],
                        x_layer3, allocation_positions[j], allocation_heights.iloc[j],
                        color=flow_color,
                        alpha=0.18
                    )
        
        # Retirement/Savings flows to individual savings categories
        savings_idx = [i for i, (label, _) in enumerate(combined_data) if label == 'Retirement/Savings']
        if savings_idx and not savings_raw.empty:
            savings_idx = savings_idx[0]
            for j, (label, amount) in enumerate(allocation_data):
                if label.startswith('Savings:'):
                    draw_flow(
                        x_layer2 + box_width, combined_positions[savings_idx], combined_heights.iloc[savings_idx],
                        x_layer3, allocation_positions[j], allocation_heights.iloc[j],
                        color='#42A5F5',
                        alpha=0.18
                    )

        # === FLOWS: Layer 3 → Layer 4 (Expenses ONLY) ===
        if not expense.empty:
            exp_idx = [i for i, (label, _) in enumerate(allocation_data) if label == 'Expenses']
            if exp_idx:
                exp_idx = exp_idx[0]
                for j, (exp_cat, exp_amount) in enumerate(expense.items()):
                    draw_flow(
                        x_layer3 + box_width, allocation_positions[exp_idx], allocation_heights.iloc[exp_idx],
                        x_layer4, expense_positions[j], expense_heights.iloc[j],
                        color='#EF5350',
                        alpha=0.16
                    )

        # === Layer Labels ===
        label_y = 0.98
        self.ax_sankey.text(x_layer1 + box_width/2, label_y, "Income\nSources", ha='center', va='top',
                        fontsize=10, fontweight='bold', color='black',
                        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8, pad=0.4))
        
        self.ax_sankey.text(x_layer2 + box_width/2, label_y, "Combined\nTotals", ha='center', va='top',
                        fontsize=10, fontweight='bold', color='black',
                        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8, pad=0.4))
        
        self.ax_sankey.text(x_layer3 + box_width/2, label_y, "Budget\nAllocation", ha='center', va='top',
                        fontsize=10, fontweight='bold', color='black',
                        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8, pad=0.4))
        
        if not expense.empty:
            self.ax_sankey.text(x_layer4 + box_width/2, label_y, "Expense\nCategories", ha='center', va='top',
                            fontsize=10, fontweight='bold', color='black',
                            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8, pad=0.4))

        # === Summary Stats ===
        savings_rate = (total_savings / total_income * 100) if total_income > 0 else 0

        # Final layout
        self.ax_sankey.set_xlim(0, 1)
        self.ax_sankey.set_ylim(0, 1)
        self.ax_sankey.axis("off")
        self.ax_sankey.set_title(
            f"Income Flow (Savings Rate: {savings_rate:.1f}%)",
            fontsize=14, fontweight="bold", pad=10, color="wheat"
        )
        
        self.ax_sankey.text(x_layer2 + box_width/2, label_y, "Combined\nIncome", ha='center', va='top',
                        fontsize=10, fontweight='bold', color='black',
                        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8, pad=0.4))
        
        self.ax_sankey.text(x_layer3 + box_width/2, label_y, "Budget\nAllocation", ha='center', va='top',
                        fontsize=10, fontweight='bold', color='black',
                        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8, pad=0.4))
        
        if not expense.empty:
            self.ax_sankey.text(x_layer4 + box_width/2, label_y, "Expense\nCategories", ha='center', va='top',
                            fontsize=10, fontweight='bold', color='black',
                            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8, pad=0.4))

        # === Summary Stats ===
        savings_rate = (total_savings / total_income * 100) if total_income > 0 else 0

        # Final layout
        self.ax_sankey.set_xlim(0, 1)
        self.ax_sankey.set_ylim(0, 1)
        self.ax_sankey.axis("off")
        self.ax_sankey.set_title(
            f"Income Flow (Savings Rate: {savings_rate:.1f}%)",
            fontsize=14, fontweight="bold", pad=10, color="wheat"
        )
        
        self.ax_sankey.text(x_layer2 + box_width/2, label_y, "Combined\nIncome", ha='center', va='top',
                        fontsize=10, fontweight='bold', color='black',
                        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8, pad=0.4))
        
        self.ax_sankey.text(x_layer3 + box_width/2, label_y, "Budget\nAllocation", ha='center', va='top',
                        fontsize=10, fontweight='bold', color='black',
                        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8, pad=0.4))

        # === Summary Stats ===
        savings_rate = (total_savings / total_income * 100) if total_income > 0 else 0

        # Final layout
        self.ax_sankey.set_xlim(0, 1)
        self.ax_sankey.set_ylim(0, 1)
        self.ax_sankey.axis("off")
        self.ax_sankey.set_title(
            f"Income Flow (Savings Rate: {savings_rate:.1f}%)",
            fontsize=14, fontweight="bold", pad=10, color="wheat"
        )

    # ---------------- UTILITIES ---------------- #
    def _clear_charts(self):
        for ax in [self.ax_donut, self.ax_subcategory, self.ax_subcategory_trend, self.ax_sankey]:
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