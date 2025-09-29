import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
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

        # Tab 4: Flow (Enhanced Sankey)
        sankey_frame = ttk.Frame(self.viz_notebook, style='Dark.TFrame')
        self.viz_notebook.add(sankey_frame, text="Flow")
        self.sankey_fig, self.ax_sankey = plt.subplots(1, 1, figsize=(14, 10))
        self.sankey_canvas = FigureCanvasTkAgg(self.sankey_fig, sankey_frame)
        self.sankey_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Tab 1: Trends
        trends_frame = ttk.Frame(self.viz_notebook)
        self.viz_notebook.add(trends_frame, text="Trends")
        self.trends_fig, (self.ax_income_expense, self.ax_balance) = plt.subplots(2, 1, figsize=(12, 10))
        self.trends_canvas = FigureCanvasTkAgg(self.trends_fig, trends_frame)
        self.trends_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Tab 2: Categories
        cat_frame = ttk.Frame(self.viz_notebook)
        self.viz_notebook.add(cat_frame, text="Categories")
        self.cat_fig, (self.ax_donut, self.ax_avg) = plt.subplots(1, 2, figsize=(12, 6))
        self.cat_canvas = FigureCanvasTkAgg(self.cat_fig, cat_frame)
        self.cat_canvas.get_tk_widget().pack(fill='both', expand=True)

        # Tab 3: Analysis
        analysis_frame = ttk.Frame(self.viz_notebook)
        self.viz_notebook.add(analysis_frame, text="Analysis")
        self.analysis_fig, self.ax_dayofweek = plt.subplots(1, 1, figsize=(10, 6))
        self.analysis_canvas = FigureCanvasTkAgg(self.analysis_fig, analysis_frame)
        self.analysis_canvas.get_tk_widget().pack(fill='both', expand=True)


    # ---------------- UPDATE ---------------- #
    def update_all_visualizations(self):
        df = self._get_filtered_data()
        if df.empty:
            self._clear_charts()
            return

        # Update dropdowns if needed
        self._refresh_category_menus(df)

        # Update plots
        self._update_trends(df)
        self._update_categories(df)
        self._update_analysis(df)
        self._update_sankey(df)

        self.trends_canvas.draw()
        self.cat_canvas.draw()
        self.analysis_canvas.draw()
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

    # ---------------- TRENDS ---------------- #
    def _update_trends(self, df):
        self.ax_income_expense.clear()
        self.ax_balance.clear()

        monthly = df.groupby([df["date"].dt.to_period("M"), "type"])["amount"].sum().unstack(fill_value=0)
        monthly.index = monthly.index.to_timestamp()

        # Income vs Expenses
        monthly.plot(ax=self.ax_income_expense, marker="o")
        self.ax_income_expense.set_title("Monthly Income vs Expenses")
        self.ax_income_expense.set_ylabel("Amount")

        # Running Balance
        balance = df.groupby("date").apply(
            lambda x: x.apply(lambda row: row["amount"] if row["type"] == "Income" else -row["amount"], axis=1).sum()
        ).cumsum()
        balance.plot(ax=self.ax_balance, color="blue")
        self.ax_balance.set_title("Running Balance")
        self.ax_balance.set_ylabel("Balance")

    # ---------------- CATEGORIES ---------------- #
    def _update_categories(self, df):
        self.ax_donut.clear()
        self.ax_avg.clear()

        expenses = df[df["type"] == "Expense"]
        if expenses.empty:
            self.ax_donut.text(0.5, 0.5, "No expenses data", ha="center", va="center")
            self.ax_avg.text(0.5, 0.5, "No expenses data", ha="center", va="center")
            return

        # Donut chart
        cat_sums = expenses.groupby("category")["amount"].sum().sort_values(ascending=False)
        wedges, texts, autotexts = self.ax_donut.pie(cat_sums, labels=cat_sums.index,
                                                     autopct="%1.1f%%", startangle=90, pctdistance=0.85)
        centre_circle = plt.Circle((0, 0), 0.70, fc="white")
        self.ax_donut.add_artist(centre_circle)
        self.ax_donut.set_title("Expenses by Category")

        # Avg transaction per category
        sns.barplot(data=expenses, x="category", y="amount",
                    estimator=lambda x: sum(x) / len(x), ax=self.ax_avg)
        self.ax_avg.set_title("Average Transaction per Category")
        self.ax_avg.tick_params(axis="x", rotation=45)

    # ---------------- ANALYSIS ---------------- #
    def _update_analysis(self, df):
        self.ax_dayofweek.clear()
        df["day"] = df["date"].dt.day_name()
        sns.boxplot(data=df, x="day", y="amount", ax=self.ax_dayofweek)
        self.ax_dayofweek.set_title("Spending by Day of Week")
        self.ax_dayofweek.tick_params(axis="x", rotation=45)

    # ---------------- ENHANCED SANKEY DIAGRAM ---------------- #
    def _update_sankey(self, df):
        self.ax_sankey.clear()

        income = df[df["type"] == "Income"].groupby("category")["amount"].sum().sort_values(ascending=False)
        expense = df[df["type"] == "Expense"].groupby("category")["amount"].sum().sort_values(ascending=False)

        if income.empty or expense.empty:
            self.ax_sankey.text(0.5, 0.5, "Need income and expense data", ha="center", va="center")
            return

        # Calculate totals and proportions
        total_income = income.sum()
        total_expense = expense.sum()

        evener = 0.05
        
        # Vertical spacing calculation
        income_heights = (income / total_income + evener)
        income_heights = income_heights/income_heights.sum()
        expense_heights = (expense / total_expense + evener)
        expense_heights = expense_heights/expense_heights.sum()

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

        def getFontSize(percValue):
            if percValue < 0.1:
                return 8
            elif percValue < 0.25:
                return 10
            elif percValue < 0.5:
                return 12
            elif percValue < 0.75:
                return 14
            elif percValue <= 1:
                return 16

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
                fontsize=getFontSize(height), fontweight='bold',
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
                fontsize=getFontSize(height), fontweight='bold',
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
                flow_height = flow_proportion * 0.3  # Scale for visibility
                
                # if flow_height < 0.01:
                #     continue
                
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
        flow_color = 'green' if net_flow >= 0 else 'red'
        summary_text = f"Total Income: ${total_income:,.2f}\nTotal Expenses: ${total_expense:,.2f}\nNet: ${net_flow:,.2f}"
        
        self.ax_sankey.text(
            0.5, 0.95,
            summary_text,
            ha='center', va='top',
            fontsize=11,
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8),
            fontweight='bold'
        )

        # Final layout
        self.ax_sankey.set_xlim(0, 1)
        self.ax_sankey.set_ylim(0, 1)
        self.ax_sankey.axis("off")
        self.ax_sankey.set_title(
            "Income → Expense Flow",
            fontsize=16, fontweight="bold", pad=20
        )

    # ---------------- UTILITIES ---------------- #
    def _clear_charts(self):
        for ax in [self.ax_income_expense, self.ax_balance, self.ax_donut,
                   self.ax_avg, self.ax_dayofweek, self.ax_sankey]:
            ax.clear()
            ax.text(0.5, 0.5, "No data available", ha="center", va="center")

        self.trends_canvas.draw()
        self.cat_canvas.draw()
        self.analysis_canvas.draw()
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
                self.trends_fig.savefig(pdf, bbox_inches="tight")
                self.cat_fig.savefig(pdf, bbox_inches="tight")
                self.analysis_fig.savefig(pdf, bbox_inches="tight")
                self.sankey_fig.savefig(pdf, bbox_inches="tight")
            messagebox.showinfo("Export Successful", f"Charts exported to {file_path}")
        except Exception as e:
            messagebox.showerror("Export Failed", str(e))