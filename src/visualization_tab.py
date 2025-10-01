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

        # Category filter
        ttk.Label(ctrl_frame, text="Category:").pack(side=tk.LEFT, padx=(0, 5))
        self.category_var = tk.StringVar(value="All")
        self.category_menu = ttk.OptionMenu(ctrl_frame, self.category_var, "All")
        self.category_menu.pack(side=tk.LEFT, padx=(0, 15))
        self.category_var.trace('w', lambda *args: self.update_all_visualizations())

        # Subtype filter
        ttk.Label(ctrl_frame, text="Subtype:").pack(side=tk.LEFT, padx=(0, 5))
        self.subtype_var = tk.StringVar(value="All")
        self.subtype_menu = ttk.OptionMenu(ctrl_frame, self.subtype_var, "All")
        self.subtype_menu.pack(side=tk.LEFT, padx=(0, 15))
        self.subtype_var.trace('w', lambda *args: self.update_all_visualizations())

        # Date range filter
        ttk.Label(ctrl_frame, text="Date Range:").pack(side=tk.LEFT, padx=(0, 5))
        self.range_var = tk.StringVar(value="all")
        ttk.OptionMenu(ctrl_frame, self.range_var,
                       "all", "last_30d", "last_90d", "ytd").pack(side=tk.LEFT, padx=(0, 15))
        self.range_var.trace('w', lambda *args: self.update_all_visualizations())

        # Breakdown by subtype toggle
        self.breakdown_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(ctrl_frame, text="Show Subtypes",
                       variable=self.breakdown_var,
                       command=self.update_all_visualizations).pack(side=tk.LEFT, padx=15)

        # Export button
        ttk.Button(ctrl_frame, text="Export PDF",
                   command=self.export_pdf).pack(side=tk.LEFT, padx=5)

    def _refresh_category_menus(self, df):
        """Refresh category and subtype dropdowns dynamically from data"""
        categories = ["All"] + sorted(df["category"].dropna().unique().tolist())
        subtypes = ["All"] + sorted(df["subtype"].dropna().unique().tolist())

        # Update category menu
        self.category_menu["menu"].delete(0, "end")
        for cat in categories:
            self.category_menu["menu"].add_command(label=cat,
                                                   command=lambda v=cat: self.category_var.set(v))

        # Update subtype menu
        self.subtype_menu["menu"].delete(0, "end")
        for sub in subtypes:
            self.subtype_menu["menu"].add_command(label=sub,
                                                  command=lambda v=sub: self.subtype_var.set(v))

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
        
        # Create 2x2 grid for category visualizations
        self.cat_fig = plt.figure(figsize=(16, 12))
        gs = self.cat_fig.add_gridspec(2, 2, hspace=0.2, wspace=1)
        self.ax_donut = self.cat_fig.add_subplot(gs[0, :])
        self.ax_subtype = self.cat_fig.add_subplot(gs[1, 0])
        self.ax_subtype_trend = self.cat_fig.add_subplot(gs[1, 1])
        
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

        # Update dropdowns if needed
        self._refresh_category_menus(df)

        # Update plots
        self._update_categories(df)
        self._update_sankey(df)

        self.cat_canvas.draw()
        self.sankey_canvas.draw()

    def _get_filtered_data(self):
        df = self.transaction_manager.get_transactions_df()
        if df.empty:
            return df

        # Date filter
        if self.range_var.get() == "last_30d":
            df = df[df["date"] >= pd.Timestamp.today() - pd.Timedelta(days=30)]
        elif self.range_var.get() == "last_90d":
            df = df[df["date"] >= pd.Timestamp.today() - pd.Timedelta(days=90)]
        elif self.range_var.get() == "ytd":
            df = df[df["date"].dt.year == pd.Timestamp.today().year]

        # Category filter
        if self.category_var.get() != "All":
            df = df[df["category"] == self.category_var.get()]

        # Subtype filter
        if self.subtype_var.get() != "All":
            df = df[df["subtype"] == self.subtype_var.get()]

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
            main_categories["Other"] = small_categories.sum()
        
        main_categories = main_categories.sort_values(ascending=False)
        
        # Create donut chart with better colors
        colors = plt.cm.Set3(np.linspace(0, 1, len(main_categories)))
        
        # Use autopct with function to only show percentages >= 5%
        def autopct_format(pct):
            return f'{pct:.1f}%' if pct >= 2.5 else ''
        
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

        self.ax_donut.legend(
            wedges, 
            legend_labels,
            title="Categories",
            loc="center left",
            bbox_to_anchor=(1, 0, 0.5, 1),
            fontsize=9,
            title_fontsize=10,
            labelcolor="wheat"
        )
        self.ax_donut.get_legend().get_title().set_color('wheat')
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

                    self.ax_subtype.legend(
                        wedges2,
                        legend_labels2,
                        title="Subtypes",
                        loc="center left",
                        bbox_to_anchor=(1, 0, 0.5, 1),
                        fontsize=9,
                        title_fontsize=10,
                        labelcolor="wheat"
                    )
                    
                    self.ax_subtype.get_legend().get_title().set_color('wheat')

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
        """Create a trend chart for subtypes of the selected category"""
        self.ax_subtype_trend.clear()
        self.ax_subtype_trend.set_facecolor("#1e1e1e")
        
        if category_expenses.empty or "subtype" not in category_expenses.columns:
            self.ax_subtype_trend.text(0.5, 0.5, "No data available", 
                                      ha="center", va="center", fontsize=11, color='wheat')
            return
        
        # Group by month and subtype
        category_expenses = category_expenses.copy()
        category_expenses['month'] = category_expenses['date'].dt.to_period('M')
        
        monthly_subtypes = category_expenses.groupby(['month', 'subtype'])['amount'].sum().unstack(fill_value=0)
        
        if monthly_subtypes.empty:
            self.ax_subtype_trend.text(0.5, 0.5, "No monthly data available", 
                                      ha="center", va="center", fontsize=11, color='wheat')
            return
        
        # Convert period index to timestamp for plotting
        monthly_subtypes.index = monthly_subtypes.index.to_timestamp()
        
        # Plot each subtype
        colors = plt.cm.tab10(np.linspace(0, 1, len(monthly_subtypes.columns)))
        for i, subtype in enumerate(monthly_subtypes.columns):
            self.ax_subtype_trend.plot(
                monthly_subtypes.index, 
                monthly_subtypes[subtype],
                marker='o',
                linewidth=2,
                label=subtype,
                color=colors[i],
                alpha=0.8
            )
        
        # Styling
        self.ax_subtype_trend.set_title(
            f"Monthly Spending Trends - {self.selected_category}", 
            fontsize=12, 
            fontweight='bold', 
            color='wheat',
            pad=10
        )
        self.ax_subtype_trend.set_xlabel("Month", fontsize=10, color='wheat')
        self.ax_subtype_trend.set_ylabel("Amount ($)", fontsize=10, color='wheat')
        self.ax_subtype_trend.tick_params(colors='white', labelsize=9)
        self.ax_subtype_trend.grid(True, alpha=0.3, linestyle='--', color='gray')
        
        # Rotate x-axis labels
        plt.setp(self.ax_subtype_trend.xaxis.get_majorticklabels(), rotation=45, ha='right')
        
        # Legend
        self.ax_subtype_trend.legend(
            loc='upper left',
            fontsize=9,
            framealpha=0.9
        )
        
        self.ax_subtype_trend.get_legend().get_title().set_color('wheat')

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