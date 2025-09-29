"""
Visualization Tab
Provides interactive Seaborn-based financial visualizations.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import pandas as pd
from datetime import datetime

from constants import DATE_RANGES, SEABORN_STYLES, COLOR_PALETTES, EXPORT_FORMATS


class VisualizationTab:
    """Handles interactive visualizations interface"""
    
    def __init__(self, parent_notebook, data_manager):
        self.parent_notebook = parent_notebook
        self.data_manager = data_manager
        
        # Create the tab frame
        self.frame = ttk.Frame(parent_notebook)
        parent_notebook.add(self.frame, text="Interactive Visualizations")
        
        # Initialize variables
        self.date_range_var = tk.StringVar(value="All Time")
        self.style_var = tk.StringVar(value="whitegrid")
        self.palette_var = tk.StringVar(value="husl")
        self.filtered_df = pd.DataFrame()
        
        # Create the interface
        self.create_controls()
        self.create_visualization_tabs()
        
        # Update display
        self.update_display()
    
    def create_controls(self):
        """Create visualization controls"""
        control_frame = ttk.LabelFrame(self.frame, text="Interactive Controls", padding="10")
        control_frame.pack(fill='x', padx=10, pady=5)
        
        # Left controls
        left_controls = ttk.Frame(control_frame)
        left_controls.pack(side='left', fill='x', expand=True)
        
        # Date range selector
        date_frame = ttk.Frame(left_controls)
        date_frame.pack(side='left', padx=5)
        
        ttk.Label(date_frame, text="Date Range:").pack(side='top')
        date_combo = ttk.Combobox(date_frame, textvariable=self.date_range_var,
                                 values=DATE_RANGES, width=12, state="readonly")
        date_combo.pack(side='top')
        date_combo.bind('<<ComboboxSelected>>', lambda e: self.update_display())
        
        # Chart style selector
        style_frame = ttk.Frame(left_controls)
        style_frame.pack(side='left', padx=15)
        
        ttk.Label(style_frame, text="Chart Style:").pack(side='top')
        style_combo = ttk.Combobox(style_frame, textvariable=self.style_var,
                                  values=SEABORN_STYLES, width=12, state="readonly")
        style_combo.pack(side='top')
        style_combo.bind('<<ComboboxSelected>>', lambda e: self.update_display())
        
        # Color palette selector
        palette_frame = ttk.Frame(left_controls)
        palette_frame.pack(side='left', padx=15)
        
        ttk.Label(palette_frame, text="Color Palette:").pack(side='top')
        palette_combo = ttk.Combobox(palette_frame, textvariable=self.palette_var,
                                    values=COLOR_PALETTES, width=12, state="readonly")
        palette_combo.pack(side='top')
        palette_combo.bind('<<ComboboxSelected>>', lambda e: self.update_display())
        
        # Right controls
        right_controls = ttk.Frame(control_frame)
        right_controls.pack(side='right')
        
        ttk.Button(right_controls, text="Reset Filters",
                  command=self.reset_filters).pack(side='left', padx=5)
        ttk.Button(right_controls, text="Save Chart",
                  command=self.save_chart).pack(side='left', padx=5)
        ttk.Button(right_controls, text="Export All",
                  command=self.export_all_charts).pack(side='left', padx=5)
    
    def create_visualization_tabs(self):
        """Create visualization tabs"""
        self.viz_notebook = ttk.Notebook(self.frame)
        self.viz_notebook.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Create different visualization tabs
        self.create_trends_tab()
        self.create_categories_tab()
        self.create_analysis_tab()
        self.create_timeline_tab()
    
    def create_trends_tab(self):
        """Create the trends visualization tab"""
        trends_frame = ttk.Frame(self.viz_notebook)
        self.viz_notebook.add(trends_frame, text="Trends & Patterns")
        
        self.trends_fig, ((self.trends_ax1, self.trends_ax2), 
                         (self.trends_ax3, self.trends_ax4)) = plt.subplots(2, 2, figsize=(14, 10))
        self.trends_fig.tight_layout(pad=3.0)
        
        self.trends_canvas = FigureCanvasTkAgg(self.trends_fig, trends_frame)
        self.trends_canvas.get_tk_widget().pack(fill='both', expand=True)
    
    def create_categories_tab(self):
        """Create the categories visualization tab"""
        categories_frame = ttk.Frame(self.viz_notebook)
        self.viz_notebook.add(categories_frame, text="Category Analysis")
        
        self.cat_fig, ((self.cat_ax1, self.cat_ax2), 
                      (self.cat_ax3, self.cat_ax4)) = plt.subplots(2, 2, figsize=(14, 10))
        self.cat_fig.tight_layout(pad=3.0)
        
        self.cat_canvas = FigureCanvasTkAgg(self.cat_fig, categories_frame)
        self.cat_canvas.get_tk_widget().pack(fill='both', expand=True)
    
    def create_analysis_tab(self):
        """Create the detailed analysis tab"""
        analysis_frame = ttk.Frame(self.viz_notebook)
        self.viz_notebook.add(analysis_frame, text="Statistical Analysis")
        
        self.analysis_fig, ((self.analysis_ax1, self.analysis_ax2), 
                           (self.analysis_ax3, self.analysis_ax4)) = plt.subplots(2, 2, figsize=(14, 10))
        self.analysis_fig.tight_layout(pad=3.0)
        
        self.analysis_canvas = FigureCanvasTkAgg(self.analysis_fig, analysis_frame)
        self.analysis_canvas.get_tk_widget().pack(fill='both', expand=True)
    
    def create_timeline_tab(self):
        """Create the timeline visualization tab"""
        timeline_frame = ttk.Frame(self.viz_notebook)
        self.viz_notebook.add(timeline_frame, text="Timeline & Flow")
        
        self.timeline_fig, (self.timeline_ax1, self.timeline_ax2, 
                           self.timeline_ax3) = plt.subplots(3, 1, figsize=(14, 12))
        self.timeline_fig.tight_layout(pad=3.0)
        
        self.timeline_canvas = FigureCanvasTkAgg(self.timeline_fig, timeline_frame)
        self.timeline_canvas.get_tk_widget().pack(fill='both', expand=True)
    
    def update_display(self):
        """Update all visualizations with current filters"""
        if not self.data_manager.transactions:
            self._clear_all_charts()
            return
        
        try:
            # Prepare data
            df = self.data_manager.get_transactions_df()
            self.filtered_df = self.data_manager.filter_by_date_range(df, self.date_range_var.get())
            
            if self.filtered_df.empty:
                self._clear_all_charts()
                return
            
            # Apply seaborn style
            sns.set_style(self.style_var.get())
            sns.set_palette(self.palette_var.get())
            
            # Update all tabs
            self._update_trends_charts()
            self._update_categories_charts()
            self._update_analysis_charts()
            self._update_timeline_charts()
            
        except Exception as e:
            print(f"Error updating visualizations: {e}")
            self._clear_all_charts()
    
    def _clear_all_charts(self):
        """Clear all charts when no data"""
        all_axes = [
            [self.trends_ax1, self.trends_ax2, self.trends_ax3, self.trends_ax4],
            [self.cat_ax1, self.cat_ax2, self.cat_ax3, self.cat_ax4],
            [self.analysis_ax1, self.analysis_ax2, self.analysis_ax3, self.analysis_ax4],
            [self.timeline_ax1, self.timeline_ax2, self.timeline_ax3]
        ]
        
        canvases = [self.trends_canvas, self.cat_canvas, self.analysis_canvas, self.timeline_canvas]
        
        for axes_group in all_axes:
            for ax in axes_group:
                ax.clear()
                ax.text(0.5, 0.5, 'No data available\nAdd transactions to see visualizations',
                       ha='center', va='center', transform=ax.transAxes, fontsize=12,
                       bbox=dict(boxstyle="round,pad=0.3", facecolor="lightgray", alpha=0.8))
        
        for canvas in canvases:
            canvas.draw()
    
    def _update_trends_charts(self):
        """Update the trends tab charts"""
        if self.filtered_df.empty:
            return
        
        # Clear axes
        for ax in [self.trends_ax1, self.trends_ax2, self.trends_ax3, self.trends_ax4]:
            ax.clear()
        
        df = self.filtered_df.copy()
        df['month_year'] = df['date'].dt.to_period('M').astype(str)
        
        # 1. Monthly Income vs Expenses (simple bar chart)
        monthly_data = df.groupby(['month_year', 'type'])['amount'].sum().unstack(fill_value=0)
        if not monthly_data.empty:
            monthly_data.plot(kind='bar', ax=self.trends_ax1, width=0.8, alpha=0.8, color=['#2E8B57', '#CD5C5C'])
            
            self.trends_ax1.set_title('Monthly Income vs Expenses', fontsize=14, fontweight='bold')
            self.trends_ax1.set_xlabel('Month')
            self.trends_ax1.set_ylabel('Amount ($)')
            self.trends_ax1.legend()
            self.trends_ax1.tick_params(axis='x', rotation=45)
        
        # 2. Sankey Diagram for Financial Flow
        self._create_sankey_diagram(df, self.trends_ax2)
        
        # 3. Category spending over time
        expense_categories = df[df['type'] == 'Expense'].groupby(['month_year', 'category'])['amount'].sum().unstack(fill_value=0)
        if not expense_categories.empty and len(expense_categories) > 1:
            top_categories = expense_categories.sum().nlargest(5).index
            expense_categories[top_categories].plot(ax=self.trends_ax3, marker='o', linewidth=2, markersize=6)
            
            self.trends_ax3.set_title('Top 5 Expense Categories Over Time', fontsize=14, fontweight='bold')
            self.trends_ax3.set_xlabel('Month')
            self.trends_ax3.set_ylabel('Amount ($)')
            self.trends_ax3.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
            self.trends_ax3.tick_params(axis='x', rotation=45)
        
        # 4. Daily balance flow
        df_sorted = df.sort_values('date').copy()
        df_sorted['daily_net'] = df_sorted.apply(lambda x: x['amount'] if x['type'] == 'Income' else -x['amount'], axis=1)
        df_sorted['cumulative'] = df_sorted['daily_net'].cumsum()
        
        self.trends_ax4.plot(df_sorted['date'], df_sorted['cumulative'], linewidth=3, color='navy', alpha=0.8)
        self.trends_ax4.fill_between(df_sorted['date'], df_sorted['cumulative'], alpha=0.3, color='lightblue')
        self.trends_ax4.axhline(y=0, color='red', linestyle='--', alpha=0.7)
        
        self.trends_ax4.set_title('Cumulative Balance Flow', fontsize=14, fontweight='bold')
        self.trends_ax4.set_xlabel('Date')
        self.trends_ax4.set_ylabel('Cumulative Balance ($)')
        self.trends_ax4.tick_params(axis='x', rotation=45)
        
        self.trends_fig.tight_layout()
        self.trends_canvas.draw()
    
    def _create_sankey_diagram(self, df, ax):
        """Create a Sankey-style diagram showing money flow from income to expenses"""
        try:
            # Get income and expense data
            income_data = df[df['type'] == 'Income'].groupby('category')['amount'].sum()
            expense_data = df[df['type'] == 'Expense'].groupby('category')['amount'].sum()
            
            if income_data.empty or expense_data.empty:
                ax.text(0.5, 0.5, 'Need both income and expense data\nfor flow diagram', 
                       ha='center', va='center', transform=ax.transAxes, fontsize=12,
                       bbox=dict(boxstyle="round,pad=0.3", facecolor="lightgray", alpha=0.8))
                return
            
            # Calculate total income and expenses
            total_income = income_data.sum()
            total_expenses = expense_data.sum()
            
            # Create flow visualization
            ax.set_xlim(0, 10)
            ax.set_ylim(0, 10)
            
            # Draw income sources (left side)
            income_colors = sns.color_palette("Greens", len(income_data))
            y_income = np.linspace(8, 2, len(income_data))
            
            income_positions = {}
            for i, (category, amount) in enumerate(income_data.items()):
                # Bar size proportional to amount
                bar_height = (amount / total_income) * 4
                
                # Draw income bar
                rect = plt.Rectangle((0.5, y_income[i] - bar_height/2), 2, bar_height,
                                   facecolor=income_colors[i], alpha=0.8, edgecolor='darkgreen')
                ax.add_patch(rect)
                
                # Add label
                ax.text(0.3, y_income[i], f'{category}\n${amount:,.0f}', 
                       ha='right', va='center', fontsize=9, fontweight='bold')
                
                income_positions[category] = (2.5, y_income[i])
            
            # Draw expense categories (right side)
            expense_colors = sns.color_palette("Reds", len(expense_data))
            y_expense = np.linspace(8, 2, len(expense_data))
            
            expense_positions = {}
            for i, (category, amount) in enumerate(expense_data.items()):
                # Bar size proportional to amount
                bar_height = (amount / total_expenses) * 4
                
                # Draw expense bar
                rect = plt.Rectangle((7.5, y_expense[i] - bar_height/2), 2, bar_height,
                                   facecolor=expense_colors[i], alpha=0.8, edgecolor='darkred')
                ax.add_patch(rect)
                
                # Add label
                ax.text(9.7, y_expense[i], f'{category}\n${amount:,.0f}', 
                       ha='left', va='center', fontsize=9, fontweight='bold')
                
                expense_positions[category] = (7.5, y_expense[i])
            
            # Draw flow lines from income to expenses
            # Simplified: draw proportional flows
            total_flow = min(total_income, total_expenses)
            
            # Calculate flow from each income source to expense categories
            for inc_cat, inc_amount in income_data.items():
                inc_x, inc_y = income_positions[inc_cat]
                inc_proportion = inc_amount / total_income
                
                for exp_cat, exp_amount in expense_data.items():
                    exp_x, exp_y = expense_positions[exp_cat]
                    exp_proportion = exp_amount / total_expenses
                    
                    # Flow amount is proportional to both income and expense
                    flow_amount = total_flow * inc_proportion * exp_proportion
                    
                    # Draw curved flow line
                    if flow_amount > total_flow * 0.01:  # Only draw significant flows
                        # Create bezier curve points
                        x_points = [inc_x, inc_x + 1, exp_x - 1, exp_x]
                        y_points = [inc_y, inc_y, exp_y, exp_y]
                        
                        # Line width proportional to flow
                        line_width = max(1, (flow_amount / total_flow) * 20)
                        
                        # Draw the curve
                        t = np.linspace(0, 1, 100)
                        
                        # Bezier curve calculation
                        x_curve = ((1-t)**3 * x_points[0] + 
                                  3*(1-t)**2*t * x_points[1] + 
                                  3*(1-t)*t**2 * x_points[2] + 
                                  t**3 * x_points[3])
                        
                        y_curve = ((1-t)**3 * y_points[0] + 
                                  3*(1-t)**2*t * y_points[1] + 
                                  3*(1-t)*t**2 * y_points[2] + 
                                  t**3 * y_points[3])
                        
                        ax.plot(x_curve, y_curve, color='gray', alpha=0.3, 
                               linewidth=line_width, solid_capstyle='round')
            
            # Add title and labels
            ax.set_title('Financial Flow: Income → Expenses', fontsize=14, fontweight='bold', pad=20)
            ax.text(1.5, 9, 'INCOME SOURCES', ha='center', fontsize=12, fontweight='bold', color='green')
            ax.text(8.5, 9, 'EXPENSE CATEGORIES', ha='center', fontsize=12, fontweight='bold', color='red')
            
            # Add net flow indicator
            net_flow = total_income - total_expenses
            net_color = 'green' if net_flow >= 0 else 'red'
            net_text = 'SURPLUS' if net_flow >= 0 else 'DEFICIT'
            
            ax.text(5, 1, f'Net Flow: ${net_flow:,.0f} ({net_text})', 
                   ha='center', fontsize=12, fontweight='bold', color=net_color,
                   bbox=dict(boxstyle="round,pad=0.5", facecolor='white', alpha=0.8))
            
            # Remove axes
            ax.set_xticks([])
            ax.set_yticks([])
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['bottom'].set_visible(False)
            ax.spines['left'].set_visible(False)
            
        except Exception as e:
            print(f"Error creating Sankey diagram: {e}")
            ax.text(0.5, 0.5, f'Error creating flow diagram:\n{str(e)}', 
                   ha='center', va='center', transform=ax.transAxes, fontsize=10,
                   bbox=dict(boxstyle="round,pad=0.3", facecolor="lightyellow", alpha=0.8))
    
    def _update_categories_charts(self):
        """Update the categories tab charts"""
        if self.filtered_df.empty:
            return
        
        # Clear axes
        for ax in [self.cat_ax1, self.cat_ax2, self.cat_ax3, self.cat_ax4]:
            ax.clear()
        
        df = self.filtered_df.copy()
        
        # 1. Expense categories donut chart
        expense_df = df[df['type'] == 'Expense']
        if not expense_df.empty:
            cat_totals = expense_df.groupby('category')['amount'].sum()
            colors_outer = sns.color_palette("Set2", len(cat_totals))
            
            wedges, texts, autotexts = self.cat_ax1.pie(cat_totals.values, labels=cat_totals.index,
                                                       autopct='%1.1f%%', colors=colors_outer,
                                                       radius=1, wedgeprops=dict(width=0.3))
            
            # Inner ring - subtypes (if available)
            if 'subtype' in df.columns:
                subtype_totals = expense_df[expense_df['subtype'] != ''].groupby('subtype')['amount'].sum()
                if not subtype_totals.empty:
                    colors_inner = sns.color_palette("Set3", len(subtype_totals))
                    self.cat_ax1.pie(subtype_totals.values, labels=subtype_totals.index,
                                   autopct='', colors=colors_inner,
                                   radius=0.7, wedgeprops=dict(width=0.3))
            
            self.cat_ax1.set_title('Expense Categories (Outer) & Subtypes (Inner)', fontsize=14, fontweight='bold')
        
        # 2. Income vs Expense by category
        cat_comparison = df.groupby(['category', 'type'])['amount'].sum().unstack(fill_value=0)
        if not cat_comparison.empty:
            cat_comparison.plot(kind='barh', ax=self.cat_ax2, width=0.8)
            self.cat_ax2.set_title('Income vs Expenses by Category', fontsize=14, fontweight='bold')
            self.cat_ax2.set_xlabel('Amount ($)')
            self.cat_ax2.legend()
        
        # 3. Category spending distribution
        expense_df = df[df['type'] == 'Expense']
        if not expense_df.empty and len(expense_df['category'].unique()) > 1:
            category_counts = expense_df['category'].value_counts()
            categories_with_data = category_counts[category_counts >= 3].index[:8]
            
            if len(categories_with_data) > 0:
                filtered_expenses = expense_df[expense_df['category'].isin(categories_with_data)]
                sns.violinplot(data=filtered_expenses, x='category', y='amount', ax=self.cat_ax3)
                self.cat_ax3.set_title('Spending Distribution by Category', fontsize=14, fontweight='bold')
                self.cat_ax3.set_xlabel('Category')
                self.cat_ax3.set_ylabel('Amount ($)')
                self.cat_ax3.tick_params(axis='x', rotation=45)
        
        # 4. Average transaction size by category
        avg_by_category = df.groupby(['category', 'type'])['amount'].agg(['mean', 'count']).round(2)
        avg_by_category = avg_by_category[avg_by_category['count'] >= 2]
        
        if not avg_by_category.empty:
            avg_by_category['mean'].unstack(fill_value=0).plot(kind='bar', ax=self.cat_ax4, width=0.8)
            self.cat_ax4.set_title('Average Transaction Amount by Category', fontsize=14, fontweight='bold')
            self.cat_ax4.set_xlabel('Category')
            self.cat_ax4.set_ylabel('Average Amount ($)')
            self.cat_ax4.legend()
            self.cat_ax4.tick_params(axis='x', rotation=45)
        
        self.cat_fig.tight_layout()
        self.cat_canvas.draw()
    
    def _update_analysis_charts(self):
        """Update the statistical analysis charts"""
        if self.filtered_df.empty:
            return
        
        # Clear axes
        for ax in [self.analysis_ax1, self.analysis_ax2, self.analysis_ax3, self.analysis_ax4]:
            ax.clear()
        
        df = self.filtered_df.copy()
        
        # 1. Transaction amount distribution
        expense_amounts = df[df['type'] == 'Expense']['amount']
        income_amounts = df[df['type'] == 'Income']['amount']
        
        if not expense_amounts.empty:
            sns.histplot(expense_amounts, ax=self.analysis_ax1, alpha=0.7, label='Expenses', color='red')
        if not income_amounts.empty:
            sns.histplot(income_amounts, ax=self.analysis_ax1, alpha=0.7, label='Income', color='green')
        
        self.analysis_ax1.set_title('Transaction Amount Distribution', fontsize=14, fontweight='bold')
        self.analysis_ax1.set_xlabel('Amount ($)')
        self.analysis_ax1.set_ylabel('Frequency')
        self.analysis_ax1.legend()
        
        # 2. Monthly savings rate
        df['month_year'] = df['date'].dt.to_period('M').astype(str)
        monthly_summary = df.groupby(['month_year', 'type'])['amount'].sum().unstack(fill_value=0)
        
        if not monthly_summary.empty and 'Income' in monthly_summary.columns and 'Expense' in monthly_summary.columns:
            monthly_summary['Savings'] = monthly_summary['Income'] - monthly_summary['Expense']
            monthly_summary['Savings_Rate'] = (monthly_summary['Savings'] / monthly_summary['Income'] * 100).fillna(0)
            
            bars = self.analysis_ax2.bar(range(len(monthly_summary)), monthly_summary['Savings_Rate'])
            
            # Color bars based on positive/negative
            for i, bar in enumerate(bars):
                if monthly_summary['Savings_Rate'].iloc[i] >= 0:
                    bar.set_color('green')
                else:
                    bar.set_color('red')
            
            self.analysis_ax2.axhline(y=0, color='black', linestyle='-', alpha=0.3)
            self.analysis_ax2.set_title('Monthly Savings Rate (%)', fontsize=14, fontweight='bold')
            self.analysis_ax2.set_xlabel('Month')
            self.analysis_ax2.set_ylabel('Savings Rate (%)')
            self.analysis_ax2.set_xticks(range(len(monthly_summary)))
            self.analysis_ax2.set_xticklabels(monthly_summary.index, rotation=45)
        
        # 3. Expense correlation matrix
        if 'subtype' in df.columns:
            expense_pivot = df[df['type'] == 'Expense'].pivot_table(
                index='date', columns='subtype', values='amount', fill_value=0, aggfunc='sum'
            )
            
            if expense_pivot.shape[1] > 1:
                correlation_matrix = expense_pivot.corr()
                sns.heatmap(correlation_matrix, ax=self.analysis_ax3, annot=True, cmap='coolwarm',
                          center=0, square=True, cbar_kws={'label': 'Correlation'})
                self.analysis_ax3.set_title('Expense Subtype Correlations', fontsize=14, fontweight='bold')
        
        # 4. Day of week spending pattern
        df['day_of_week'] = df['date'].dt.day_name()
        day_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        
        daily_spending = df[df['type'] == 'Expense'].groupby('day_of_week')['amount'].agg(['sum', 'mean'])
        daily_spending = daily_spending.reindex(day_order).fillna(0)
        
        if not daily_spending.empty:
            daily_spending['sum'].plot(kind='bar', ax=self.analysis_ax4, color='skyblue', alpha=0.8)
            
            # Add average line
            ax2 = self.analysis_ax4.twinx()
            daily_spending['mean'].plot(ax=ax2, color='red', marker='o', linewidth=2, label='Average')
            ax2.set_ylabel('Average Amount ($)', color='red')
            ax2.tick_params(axis='y', labelcolor='red')
            
            self.analysis_ax4.set_title('Spending by Day of Week', fontsize=14, fontweight='bold')
            self.analysis_ax4.set_xlabel('Day of Week')
            self.analysis_ax4.set_ylabel('Total Amount ($)')
            self.analysis_ax4.tick_params(axis='x', rotation=45)
        
        self.analysis_fig.tight_layout()
        self.analysis_canvas.draw()
    
    def _update_timeline_charts(self):
        """Update the timeline tab charts"""
        if self.filtered_df.empty:
            return
        
        # Clear axes
        for ax in [self.timeline_ax1, self.timeline_ax2, self.timeline_ax3]:
            ax.clear()
        
        df = self.filtered_df.copy()
        df_sorted = df.sort_values('date')
        
        # 1. Transaction timeline scatter
        income_df = df_sorted[df_sorted['type'] == 'Income']
        expense_df = df_sorted[df_sorted['type'] == 'Expense']
        
        if not income_df.empty:
            self.timeline_ax1.scatter(income_df['date'], income_df['amount'],
                                    c='green', alpha=0.7, s=60, label='Income', edgecolors='darkgreen')
        
        if not expense_df.empty:
            self.timeline_ax1.scatter(expense_df['date'], expense_df['amount'],
                                    c='red', alpha=0.7, s=60, label='Expenses', edgecolors='darkred')
        
        self.timeline_ax1.set_title('Transaction Timeline', fontsize=14, fontweight='bold')
        self.timeline_ax1.set_xlabel('Date')
        self.timeline_ax1.set_ylabel('Amount ($)')
        self.timeline_ax1.legend()
        self.timeline_ax1.grid(True, alpha=0.3)
        
        # 2. Running balance with cash flow areas
        df_sorted['daily_net'] = df_sorted.apply(lambda x: x['amount'] if x['type'] == 'Income' else -x['amount'], axis=1)
        df_sorted['running_balance'] = df_sorted['daily_net'].cumsum()
        
        self.timeline_ax2.plot(df_sorted['date'], df_sorted['running_balance'],
                             linewidth=3, color='navy', label='Running Balance')
        
        # Fill areas for positive/negative balance
        self.timeline_ax2.fill_between(df_sorted['date'], df_sorted['running_balance'], 0,
                                     where=(df_sorted['running_balance'] >= 0), alpha=0.3,
                                     color='green', label='Positive Balance')
        self.timeline_ax2.fill_between(df_sorted['date'], df_sorted['running_balance'], 0,
                                     where=(df_sorted['running_balance'] < 0), alpha=0.3,
                                     color='red', label='Negative Balance')
        
        self.timeline_ax2.axhline(y=0, color='black', linestyle='--', alpha=0.7)
        self.timeline_ax2.set_title('Running Balance Over Time', fontsize=14, fontweight='bold')
        self.timeline_ax2.set_xlabel('Date')
        self.timeline_ax2.set_ylabel('Balance ($)')
        self.timeline_ax2.legend()
        self.timeline_ax2.grid(True, alpha=0.3)
        
        # 3. Monthly cash flow waterfall
        df['month_year'] = df['date'].dt.to_period('M').astype(str)
        monthly_flow = df.groupby(['month_year', 'type'])['amount'].sum().unstack(fill_value=0)
        
        if not monthly_flow.empty:
            months = monthly_flow.index
            
            if 'Income' in monthly_flow.columns:
                self.timeline_ax3.bar(months, monthly_flow['Income'], color='green',
                                    alpha=0.8, label='Income', width=0.6)
            
            if 'Expense' in monthly_flow.columns:
                self.timeline_ax3.bar(months, -monthly_flow['Expense'], color='red',
                                    alpha=0.8, label='Expenses', width=0.6)
            
            # Net flow line
            if 'Income' in monthly_flow.columns and 'Expense' in monthly_flow.columns:
                net_flow = monthly_flow['Income'] - monthly_flow['Expense']
                self.timeline_ax3.plot(range(len(months)), net_flow.values,
                                     color='navy', linewidth=3, marker='o', markersize=8,
                                     label='Net Flow', alpha=0.8)
            
            self.timeline_ax3.axhline(y=0, color='black', linestyle='-', alpha=0.5)
            self.timeline_ax3.set_title('Monthly Cash Flow Analysis', fontsize=14, fontweight='bold')
            self.timeline_ax3.set_xlabel('Month')
            self.timeline_ax3.set_ylabel('Amount ($)')
            self.timeline_ax3.legend()
            self.timeline_ax3.tick_params(axis='x', rotation=45)
            self.timeline_ax3.grid(True, alpha=0.3)
        
        self.timeline_fig.tight_layout()
        self.timeline_canvas.draw()
    
    def reset_filters(self):
        """Reset all filters to default"""
        self.date_range_var.set("All Time")
        self.style_var.set("whitegrid")
        self.palette_var.set("husl")
        self.update_display()
    
    def save_chart(self):
        """Save the current active chart"""
        filename = filedialog.asksaveasfilename(
            title="Save Chart",
            defaultextension=".png",
            filetypes=EXPORT_FORMATS
        )
        
        if not filename:
            return
        
        try:
            # Get current active tab
            current_tab = self.viz_notebook.tab(self.viz_notebook.select(), "text")
            
            if current_tab == "Trends & Patterns":
                self.trends_fig.savefig(filename, dpi=300, bbox_inches='tight', facecolor='white')
            elif current_tab == "Category Analysis":
                self.cat_fig.savefig(filename, dpi=300, bbox_inches='tight', facecolor='white')
            elif current_tab == "Statistical Analysis":
                self.analysis_fig.savefig(filename, dpi=300, bbox_inches='tight', facecolor='white')
            elif current_tab == "Timeline & Flow":
                self.timeline_fig.savefig(filename, dpi=300, bbox_inches='tight', facecolor='white')
            
            messagebox.showinfo("Success", f"Chart saved to:\n{filename}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save chart: {str(e)}")
    
    def export_all_charts(self):
        """Export all charts as a combined PDF report"""
        filename = filedialog.asksaveasfilename(
            title="Save Charts Report",
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")]
        )
        
        if not filename:
            return
        
        try:
            from matplotlib.backends.backend_pdf import PdfPages
            
            with PdfPages(filename) as pdf:
                # Save all chart tabs
                pdf.savefig(self.trends_fig, bbox_inches='tight', facecolor='white')
                pdf.savefig(self.cat_fig, bbox_inches='tight', facecolor='white')
                pdf.savefig(self.analysis_fig, bbox_inches='tight', facecolor='white')
                pdf.savefig(self.timeline_fig, bbox_inches='tight', facecolor='white')
            
            messagebox.showinfo("Export Complete", f"Charts report saved to:\n{filename}")
            
        except ImportError:
            messagebox.showerror("Error", "PDF export requires additional packages. Saving as PNG instead.")
            # Fallback to PNG
            base_filename = filename.replace('.pdf', '')
            self.trends_fig.savefig(f"{base_filename}_trends.png", dpi=300, bbox_inches='tight')
            self.cat_fig.savefig(f"{base_filename}_categories.png", dpi=300, bbox_inches='tight')
            self.analysis_fig.savefig(f"{base_filename}_analysis.png", dpi=300, bbox_inches='tight')
            self.timeline_fig.savefig(f"{base_filename}_timeline.png", dpi=300, bbox_inches='tight')
            messagebox.showinfo("Export Complete", f"Charts saved as PNG files:\n{base_filename}_*.png")
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export charts: {str(e)}")