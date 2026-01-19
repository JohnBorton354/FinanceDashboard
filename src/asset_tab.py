"""
Asset Management Tab
Tracks possessions, investments, savings accounts with interest/amortization calculations
"""

import tkinter as tk
from tkinter import ttk, messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.ticker import FuncFormatter
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import os


class AssetManager:
    """Manages asset data persistence"""
    
    def __init__(self, filepath='assets.json'):
        self.filepath = filepath
        self.assets = self.load_assets()
    
    def load_assets(self):
        """Load assets from file"""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, 'r') as f:
                    return json.load(f)
            except:
                return {'possessions': [], 'investments': [], 'savings': [], 'loans': []}
        return {'possessions': [], 'investments': [], 'savings': [], 'loans': []}
    
    def save_assets(self):
        """Save assets to file"""
        try:
            with open(self.filepath, 'w') as f:
                json.dump(self.assets, f, indent=2)
            return True
        except Exception as e:
            print(f"Error saving assets: {e}")
            return False
    
    def add_asset(self, asset_type, asset_data):
        """Add a new asset"""
        if asset_type in self.assets:
            self.assets[asset_type].append(asset_data)
            return self.save_assets()
        return False
    
    def update_asset(self, asset_type, index, asset_data):
        """Update an existing asset"""
        if asset_type in self.assets and 0 <= index < len(self.assets[asset_type]):
            self.assets[asset_type][index] = asset_data
            return self.save_assets()
        return False
    
    def delete_asset(self, asset_type, index):
        """Delete an asset"""
        if asset_type in self.assets and 0 <= index < len(self.assets[asset_type]):
            self.assets[asset_type].pop(index)
            return self.save_assets()
        return False
    
    def get_total_value(self):
        """Calculate total asset value"""
        total = 0
        for possession in self.assets['possessions']:
            total += float(possession.get('current_value', 0))
        for investment in self.assets['investments']:
            total += float(investment.get('current_value', 0))
        for savings in self.assets['savings']:
            total += float(savings.get('balance', 0))
        return total
    
    def get_total_debt(self):
        """Calculate total debt"""
        total = 0
        for loan in self.assets['loans']:
            total += float(loan.get('remaining_balance', 0))
        return total


class AssetTab:
    """Asset Management Tab"""
    
    def __init__(self, notebook, transaction_manager):
        self.notebook = notebook
        self.transaction_manager = transaction_manager
        self.asset_manager = AssetManager()
        
        # Main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Assets")
        
        # Create interface
        self._create_layout()
        
        # Initial update
        self.update_display()
    
    def _create_layout(self):
        """Create the main layout"""
        # Top summary frame
        summary_frame = ttk.LabelFrame(self.frame, text="Asset Summary", padding=10)
        summary_frame.pack(fill='x', padx=10, pady=5)
        
        summary_grid = ttk.Frame(summary_frame)
        summary_grid.pack(fill='x')
        
        self.total_assets_label = ttk.Label(summary_grid, text="Total Assets: $0.00", 
                                           font=('Arial', 12, 'bold'), foreground='green')
        self.total_assets_label.grid(row=0, column=0, padx=20, pady=5)
        
        self.total_debt_label = ttk.Label(summary_grid, text="Total Debt: $0.00", 
                                         font=('Arial', 12, 'bold'), foreground='red')
        self.total_debt_label.grid(row=0, column=1, padx=20, pady=5)
        
        self.net_worth_label = ttk.Label(summary_grid, text="Net Worth: $0.00", 
                                        font=('Arial', 12, 'bold'), foreground='blue')
        self.net_worth_label.grid(row=0, column=2, padx=20, pady=5)
        
        # Notebook for different asset types
        self.asset_notebook = ttk.Notebook(self.frame)
        self.asset_notebook.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Create tabs
        self._create_possessions_tab()
        self._create_investments_tab()
        self._create_savings_tab()
        self._create_loans_tab()
        self._create_calculator_tab()
    
    def _create_possessions_tab(self):
        """Create possessions management tab"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Possessions")
        
        # Control buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(btn_frame, text="Add Possession", 
                  command=self._add_possession).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Edit Selected", 
                  command=lambda: self._edit_asset('possessions')).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Selected", 
                  command=lambda: self._delete_asset('possessions')).pack(side='left', padx=5)
        
        # Possessions table
        columns = ('name', 'category', 'purchase_date', 'purchase_price', 'current_value', 'notes')
        self.possessions_tree = ttk.Treeview(frame, columns=columns, show='headings', height=10)
        
        self.possessions_tree.heading('name', text='Name')
        self.possessions_tree.heading('category', text='Category')
        self.possessions_tree.heading('purchase_date', text='Purchase Date')
        self.possessions_tree.heading('purchase_price', text='Purchase Price')
        self.possessions_tree.heading('current_value', text='Current Value')
        self.possessions_tree.heading('notes', text='Notes')
        
        self.possessions_tree.column('name', width=150)
        self.possessions_tree.column('category', width=120)
        self.possessions_tree.column('purchase_date', width=100)
        self.possessions_tree.column('purchase_price', width=120, anchor='e')
        self.possessions_tree.column('current_value', width=120, anchor='e')
        self.possessions_tree.column('notes', width=200)
        
        scrollbar = ttk.Scrollbar(frame, orient='vertical', command=self.possessions_tree.yview)
        self.possessions_tree.configure(yscrollcommand=scrollbar.set)
        
        self.possessions_tree.pack(side='left', fill='both', expand=True, padx=(10, 0), pady=5)
        scrollbar.pack(side='right', fill='y', padx=(0, 10), pady=5)
    
    def _create_investments_tab(self):
        """Create investments management tab"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Investments")
        
        # Control buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(btn_frame, text="Add Investment", 
                  command=self._add_investment).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Edit Selected", 
                  command=lambda: self._edit_asset('investments')).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Selected", 
                  command=lambda: self._delete_asset('investments')).pack(side='left', padx=5)
        
        # Investments table
        columns = ('name', 'type', 'initial_investment', 'current_value', 'return_rate', 'notes')
        self.investments_tree = ttk.Treeview(frame, columns=columns, show='headings', height=10)
        
        self.investments_tree.heading('name', text='Account Name')
        self.investments_tree.heading('type', text='Type')
        self.investments_tree.heading('initial_investment', text='Initial Investment')
        self.investments_tree.heading('current_value', text='Current Value')
        self.investments_tree.heading('return_rate', text='Return Rate %')
        self.investments_tree.heading('notes', text='Notes')
        
        self.investments_tree.column('name', width=150)
        self.investments_tree.column('type', width=120)
        self.investments_tree.column('initial_investment', width=120, anchor='e')
        self.investments_tree.column('current_value', width=120, anchor='e')
        self.investments_tree.column('return_rate', width=100, anchor='e')
        self.investments_tree.column('notes', width=200)
        
        scrollbar = ttk.Scrollbar(frame, orient='vertical', command=self.investments_tree.yview)
        self.investments_tree.configure(yscrollcommand=scrollbar.set)
        
        self.investments_tree.pack(side='left', fill='both', expand=True, padx=(10, 0), pady=5)
        scrollbar.pack(side='right', fill='y', padx=(0, 10), pady=5)
    
    def _create_savings_tab(self):
        """Create savings accounts management tab"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Savings")
        
        # Control buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(btn_frame, text="Add Savings Account", 
                  command=self._add_savings).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Edit Selected", 
                  command=lambda: self._edit_asset('savings')).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Selected", 
                  command=lambda: self._delete_asset('savings')).pack(side='left', padx=5)
        
        # Savings table
        columns = ('name', 'bank', 'balance', 'interest_rate', 'type', 'notes')
        self.savings_tree = ttk.Treeview(frame, columns=columns, show='headings', height=10)
        
        self.savings_tree.heading('name', text='Account Name')
        self.savings_tree.heading('bank', text='Bank')
        self.savings_tree.heading('balance', text='Balance')
        self.savings_tree.heading('interest_rate', text='Interest Rate %')
        self.savings_tree.heading('type', text='Account Type')
        self.savings_tree.heading('notes', text='Notes')
        
        self.savings_tree.column('name', width=150)
        self.savings_tree.column('bank', width=120)
        self.savings_tree.column('balance', width=120, anchor='e')
        self.savings_tree.column('interest_rate', width=100, anchor='e')
        self.savings_tree.column('type', width=120)
        self.savings_tree.column('notes', width=200)
        
        scrollbar = ttk.Scrollbar(frame, orient='vertical', command=self.savings_tree.yview)
        self.savings_tree.configure(yscrollcommand=scrollbar.set)
        
        self.savings_tree.pack(side='left', fill='both', expand=True, padx=(10, 0), pady=5)
        scrollbar.pack(side='right', fill='y', padx=(0, 10), pady=5)
    
    def _create_loans_tab(self):
        """Create loans/debt management tab"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Loans/Debt")
        
        # Control buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(btn_frame, text="Add Loan", 
                  command=self._add_loan).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Edit Selected", 
                  command=lambda: self._edit_asset('loans')).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Selected", 
                  command=lambda: self._delete_asset('loans')).pack(side='left', padx=5)
        
        # Loans table
        columns = ('name', 'type', 'original_amount', 'remaining_balance', 'interest_rate', 
                  'monthly_payment', 'notes')
        self.loans_tree = ttk.Treeview(frame, columns=columns, show='headings', height=10)
        
        self.loans_tree.heading('name', text='Loan Name')
        self.loans_tree.heading('type', text='Type')
        self.loans_tree.heading('original_amount', text='Original Amount')
        self.loans_tree.heading('remaining_balance', text='Remaining Balance')
        self.loans_tree.heading('interest_rate', text='Interest Rate %')
        self.loans_tree.heading('monthly_payment', text='Monthly Payment')
        self.loans_tree.heading('notes', text='Notes')
        
        self.loans_tree.column('name', width=120)
        self.loans_tree.column('type', width=100)
        self.loans_tree.column('original_amount', width=120, anchor='e')
        self.loans_tree.column('remaining_balance', width=120, anchor='e')
        self.loans_tree.column('interest_rate', width=100, anchor='e')
        self.loans_tree.column('monthly_payment', width=120, anchor='e')
        self.loans_tree.column('notes', width=150)
        
        scrollbar = ttk.Scrollbar(frame, orient='vertical', command=self.loans_tree.yview)
        self.loans_tree.configure(yscrollcommand=scrollbar.set)
        
        self.loans_tree.pack(side='left', fill='both', expand=True, padx=(10, 0), pady=5)
        scrollbar.pack(side='right', fill='y', padx=(0, 10), pady=5)
    
    def _create_calculator_tab(self):
        """Create interest/amortization calculator tab"""
        frame = ttk.Frame(self.asset_notebook)
        self.asset_notebook.add(frame, text="Calculator")
        
        # Split into input and output
        input_frame = ttk.LabelFrame(frame, text="Calculator Input", padding=10)
        input_frame.pack(fill='x', padx=10, pady=5)
        
        # Calculator type selection
        calc_frame = ttk.Frame(input_frame)
        calc_frame.grid(row=0, column=0, columnspan=4, pady=10)
        
        ttk.Label(calc_frame, text="Calculator Type:").pack(side='left', padx=5)
        self.calc_type_var = tk.StringVar(value="loan")
        ttk.Radiobutton(calc_frame, text="Loan Amortization", variable=self.calc_type_var, 
                       value="loan").pack(side='left', padx=10)
        ttk.Radiobutton(calc_frame, text="Investment Growth", variable=self.calc_type_var, 
                       value="investment").pack(side='left', padx=10)
        ttk.Radiobutton(calc_frame, text="Savings Growth", variable=self.calc_type_var, 
                       value="savings").pack(side='left', padx=10)
        
        # Input fields
        ttk.Label(input_frame, text="Principal Amount:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        self.calc_principal = ttk.Entry(input_frame, width=15)
        self.calc_principal.grid(row=1, column=1, padx=5, pady=5)
        self.calc_principal.insert(0, "10000")
        
        ttk.Label(input_frame, text="Interest Rate (%):").grid(row=1, column=2, sticky='e', padx=5, pady=5)
        self.calc_rate = ttk.Entry(input_frame, width=15)
        self.calc_rate.grid(row=1, column=3, padx=5, pady=5)
        self.calc_rate.insert(0, "5.0")
        
        ttk.Label(input_frame, text="Time Period (years):").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        self.calc_years = ttk.Entry(input_frame, width=15)
        self.calc_years.grid(row=2, column=1, padx=5, pady=5)
        self.calc_years.insert(0, "10")
        
        ttk.Label(input_frame, text="Monthly Payment:").grid(row=2, column=2, sticky='e', padx=5, pady=5)
        self.calc_payment = ttk.Entry(input_frame, width=15)
        self.calc_payment.grid(row=2, column=3, padx=5, pady=5)
        self.calc_payment.insert(0, "0")
        
        ttk.Button(input_frame, text="Calculate", 
                  command=self._calculate).grid(row=3, column=1, columnspan=2, pady=10)
        
        # Results display
        results_frame = ttk.LabelFrame(frame, text="Results", padding=10)
        results_frame.pack(fill='x', padx=10, pady=5)
        
        self.calc_results_text = tk.Text(results_frame, height=6, width=80)
        self.calc_results_text.pack(fill='x', padx=5, pady=5)
        
        # Graph
        graph_frame = ttk.LabelFrame(frame, text="Visualization", padding=10)
        graph_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        self.calc_fig, self.calc_ax = plt.subplots(figsize=(10, 5))
        self.calc_fig.patch.set_facecolor("#1e1e1e")
        self.calc_ax.set_facecolor("#1e1e1e")
        
        self.calc_canvas = FigureCanvasTkAgg(self.calc_fig, graph_frame)
        self.calc_canvas.get_tk_widget().pack(fill='both', expand=True)
    
    def _calculate(self):
        """Perform financial calculations"""
        try:
            principal = float(self.calc_principal.get())
            rate = float(self.calc_rate.get()) / 100 / 12  # Monthly rate
            years = float(self.calc_years.get())
            months = int(years * 12)
            monthly_payment = float(self.calc_payment.get())
            
            calc_type = self.calc_type_var.get()
            
            if calc_type == "loan":
                self._calculate_loan_amortization(principal, rate, months, monthly_payment)
            elif calc_type == "investment":
                self._calculate_investment_growth(principal, rate, months, monthly_payment)
            else:  # savings
                self._calculate_savings_growth(principal, rate, months, monthly_payment)
                
        except Exception as e:
            messagebox.showerror("Calculation Error", f"Error in calculation: {str(e)}")
    
    def _calculate_loan_amortization(self, principal, monthly_rate, months, payment):
        """Calculate loan amortization schedule"""
        self.calc_ax.clear()
        self.calc_ax.set_facecolor("#1e1e1e")
        
        # Calculate monthly payment if not provided
        if payment == 0:
            if monthly_rate > 0:
                payment = principal * (monthly_rate * (1 + monthly_rate)**months) / ((1 + monthly_rate)**months - 1)
            else:
                payment = principal / months
        
        # Generate amortization schedule
        balance = principal
        balances = [balance]
        principal_paid = []
        interest_paid = []
        
        for month in range(months):
            interest = balance * monthly_rate
            principal_payment = payment - interest
            balance -= principal_payment
            
            balances.append(max(0, balance))
            principal_paid.append(principal_payment)
            interest_paid.append(interest)
            
            if balance <= 0:
                break
        
        # Plot
        months_range = range(len(balances))
        self.calc_ax.plot(months_range, balances, 'cyan', linewidth=2, label='Remaining Balance')
        self.calc_ax.fill_between(months_range, balances, alpha=0.3, color='cyan')
        
        self.calc_ax.set_title("Loan Amortization Schedule", fontsize=12, fontweight='bold', color='wheat')
        self.calc_ax.set_xlabel("Month", color='wheat')
        self.calc_ax.set_ylabel("Amount ($)", color='wheat')
        self.calc_ax.tick_params(colors='wheat')
        self.calc_ax.legend(facecolor='#2e2e2e', edgecolor='wheat', labelcolor='wheat')
        self.calc_ax.grid(True, alpha=0.3, color='gray')
        
        for spine in self.calc_ax.spines.values():
            spine.set_color('wheat')
        
        self.calc_canvas.draw()
        
        # Display results
        total_paid = payment * len(principal_paid)
        total_interest = sum(interest_paid)
        
        results = f"""Loan Amortization Results:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Monthly Payment: ${payment:,.2f}
Total Amount Paid: ${total_paid:,.2f}
Total Interest Paid: ${total_interest:,.2f}
Payoff Time: {len(principal_paid)} months ({len(principal_paid)/12:.1f} years)"""
        
        self.calc_results_text.delete(1.0, tk.END)
        self.calc_results_text.insert(1.0, results)
    
    def _calculate_investment_growth(self, principal, monthly_rate, months, monthly_contribution):
        """Calculate investment growth with compound interest"""
        self.calc_ax.clear()
        self.calc_ax.set_facecolor("#1e1e1e")
        
        balances = [principal]
        contributions_total = [principal]
        
        balance = principal
        total_contributions = principal
        
        for month in range(months):
            balance = balance * (1 + monthly_rate) + monthly_contribution
            total_contributions += monthly_contribution
            
            balances.append(balance)
            contributions_total.append(total_contributions)
        
        # Plot
        months_range = range(len(balances))
        self.calc_ax.plot(months_range, balances, 'lime', linewidth=2, label='Investment Value')
        self.calc_ax.plot(months_range, contributions_total, 'orange', linewidth=2, 
                         linestyle='--', label='Total Contributions')
        self.calc_ax.fill_between(months_range, balances, contributions_total, 
                                 alpha=0.3, color='lime', label='Gains')
        
        self.calc_ax.set_title("Investment Growth Projection", fontsize=12, fontweight='bold', color='wheat')
        self.calc_ax.set_xlabel("Month", color='wheat')
        self.calc_ax.set_ylabel("Amount ($)", color='wheat')
        self.calc_ax.tick_params(colors='wheat')
        self.calc_ax.legend(facecolor='#2e2e2e', edgecolor='wheat', labelcolor='wheat')
        self.calc_ax.grid(True, alpha=0.3, color='gray')
        
        for spine in self.calc_ax.spines.values():
            spine.set_color('wheat')
        
        self.calc_canvas.draw()
        
        # Display results
        final_value = balances[-1]
        total_contrib = contributions_total[-1]
        gains = final_value - total_contrib
        roi = (gains / total_contrib) * 100 if total_contrib > 0 else 0
        
        results = f"""Investment Growth Results:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Final Value: ${final_value:,.2f}
Total Contributions: ${total_contrib:,.2f}
Total Gains: ${gains:,.2f}
Return on Investment: {roi:.2f}%"""
        
        self.calc_results_text.delete(1.0, tk.END)
        self.calc_results_text.insert(1.0, results)
    
    def _calculate_savings_growth(self, principal, monthly_rate, months, monthly_deposit):
        """Calculate savings growth (similar to investment but typically lower rates)"""
        self._calculate_investment_growth(principal, monthly_rate, months, monthly_deposit)
        
        # Update title for savings context
        self.calc_ax.set_title("Savings Growth Projection", fontsize=12, fontweight='bold', color='wheat')
        self.calc_canvas.draw()
    
    def _add_possession(self):
        """Add new possession dialog"""
        dialog = tk.Toplevel(self.frame)
        dialog.title("Add Possession")
        dialog.geometry("400x350")
        
        ttk.Label(dialog, text="Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Category:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        category_var = tk.StringVar()
        category_combo = ttk.Combobox(dialog, textvariable=category_var, width=27,
                                     values=['Vehicle', 'Real Estate', 'Electronics', 
                                            'Jewelry', 'Furniture', 'Collectibles', 'Other'])
        category_combo.grid(row=1, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Purchase Date:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        date_entry = ttk.Entry(dialog, width=30)
        date_entry.grid(row=2, column=1, padx=5, pady=5)
        date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
        
        ttk.Label(dialog, text="Purchase Price:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        purchase_entry = ttk.Entry(dialog, width=30)
        purchase_entry.grid(row=3, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Current Value:").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        value_entry = ttk.Entry(dialog, width=30)
        value_entry.grid(row=4, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Notes:").grid(row=5, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=4)
        notes_text.grid(row=5, column=1, padx=5, pady=5)
        
        def save():
            asset_data = {
                'name': name_entry.get(),
                'category': category_var.get(),
                'purchase_date': date_entry.get(),
                'purchase_price': float(purchase_entry.get() or 0),
                'current_value': float(value_entry.get() or 0),
                'notes': notes_text.get(1.0, tk.END).strip()
            }
            
            if self.asset_manager.add_asset('possessions', asset_data):
                self.update_display()
                dialog.destroy()
            else:
                messagebox.showerror("Error", "Failed to save possession")
        
        ttk.Button(dialog, text="Save", command=save).grid(row=6, column=0, columnspan=2, pady=10)
    
    def _add_investment(self):
        """Add new investment dialog"""
        dialog = tk.Toplevel(self.frame)
        dialog.title("Add Investment")
        dialog.geometry("400x320")
        
        ttk.Label(dialog, text="Account Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Type:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar()
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                 values=['401k', 'IRA', 'Roth IRA', 'Brokerage', 
                                        'Stocks', 'Bonds', 'Mutual Funds', 'ETF', 'Crypto', 'Other'])
        type_combo.grid(row=1, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Initial Investment:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        initial_entry = ttk.Entry(dialog, width=30)
        initial_entry.grid(row=2, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Current Value:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        value_entry = ttk.Entry(dialog, width=30)
        value_entry.grid(row=3, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Return Rate (%):").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=4, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Notes:").grid(row=5, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=5, column=1, padx=5, pady=5)
        
        def save():
            asset_data = {
                'name': name_entry.get(),
                'type': type_var.get(),
                'initial_investment': float(initial_entry.get() or 0),
                'current_value': float(value_entry.get() or 0),
                'return_rate': float(rate_entry.get() or 0),
                'notes': notes_text.get(1.0, tk.END).strip()
            }
            
            if self.asset_manager.add_asset('investments', asset_data):
                self.update_display()
                dialog.destroy()
            else:
                messagebox.showerror("Error", "Failed to save investment")
        
        ttk.Button(dialog, text="Save", command=save).grid(row=6, column=0, columnspan=2, pady=10)
    
    def _add_savings(self):
        """Add new savings account dialog"""
        dialog = tk.Toplevel(self.frame)
        dialog.title("Add Savings Account")
        dialog.geometry("400x320")
        
        ttk.Label(dialog, text="Account Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Bank:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        bank_entry = ttk.Entry(dialog, width=30)
        bank_entry.grid(row=1, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Balance:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        balance_entry = ttk.Entry(dialog, width=30)
        balance_entry.grid(row=2, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Interest Rate (%):").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=3, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Account Type:").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar()
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                 values=['Savings', 'High-Yield Savings', 'Money Market', 
                                        'CD', 'Checking', 'Other'])
        type_combo.grid(row=4, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Notes:").grid(row=5, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=5, column=1, padx=5, pady=5)
        
        def save():
            asset_data = {
                'name': name_entry.get(),
                'bank': bank_entry.get(),
                'balance': float(balance_entry.get() or 0),
                'interest_rate': float(rate_entry.get() or 0),
                'type': type_var.get(),
                'notes': notes_text.get(1.0, tk.END).strip()
            }
            
            if self.asset_manager.add_asset('savings', asset_data):
                self.update_display()
                dialog.destroy()
            else:
                messagebox.showerror("Error", "Failed to save savings account")
        
        ttk.Button(dialog, text="Save", command=save).grid(row=6, column=0, columnspan=2, pady=10)
    
    def _add_loan(self):
        """Add new loan dialog"""
        dialog = tk.Toplevel(self.frame)
        dialog.title("Add Loan")
        dialog.geometry("400x350")
        
        ttk.Label(dialog, text="Loan Name:").grid(row=0, column=0, sticky='e', padx=5, pady=5)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Type:").grid(row=1, column=0, sticky='e', padx=5, pady=5)
        type_var = tk.StringVar()
        type_combo = ttk.Combobox(dialog, textvariable=type_var, width=27,
                                 values=['Mortgage', 'Auto Loan', 'Student Loan', 
                                        'Personal Loan', 'Credit Card', 'Other'])
        type_combo.grid(row=1, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Original Amount:").grid(row=2, column=0, sticky='e', padx=5, pady=5)
        original_entry = ttk.Entry(dialog, width=30)
        original_entry.grid(row=2, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Remaining Balance:").grid(row=3, column=0, sticky='e', padx=5, pady=5)
        balance_entry = ttk.Entry(dialog, width=30)
        balance_entry.grid(row=3, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Interest Rate (%):").grid(row=4, column=0, sticky='e', padx=5, pady=5)
        rate_entry = ttk.Entry(dialog, width=30)
        rate_entry.grid(row=4, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Monthly Payment:").grid(row=5, column=0, sticky='e', padx=5, pady=5)
        payment_entry = ttk.Entry(dialog, width=30)
        payment_entry.grid(row=5, column=1, padx=5, pady=5)
        
        ttk.Label(dialog, text="Notes:").grid(row=6, column=0, sticky='ne', padx=5, pady=5)
        notes_text = tk.Text(dialog, width=30, height=3)
        notes_text.grid(row=6, column=1, padx=5, pady=5)
        
        def save():
            asset_data = {
                'name': name_entry.get(),
                'type': type_var.get(),
                'original_amount': float(original_entry.get() or 0),
                'remaining_balance': float(balance_entry.get() or 0),
                'interest_rate': float(rate_entry.get() or 0),
                'monthly_payment': float(payment_entry.get() or 0),
                'notes': notes_text.get(1.0, tk.END).strip()
            }
            
            if self.asset_manager.add_asset('loans', asset_data):
                self.update_display()
                dialog.destroy()
            else:
                messagebox.showerror("Error", "Failed to save loan")
        
        ttk.Button(dialog, text="Save", command=save).grid(row=7, column=0, columnspan=2, pady=10)
    
    def _edit_asset(self, asset_type):
        """Edit selected asset"""
        tree_map = {
            'possessions': self.possessions_tree,
            'investments': self.investments_tree,
            'savings': self.savings_tree,
            'loans': self.loans_tree
        }
        
        tree = tree_map.get(asset_type)
        if not tree:
            return
        
        selection = tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select an item to edit")
            return
        
        index = tree.index(selection[0])
        messagebox.showinfo("Edit", "Edit functionality coming soon - delete and re-add for now")
    
    def _delete_asset(self, asset_type):
        """Delete selected asset"""
        tree_map = {
            'possessions': self.possessions_tree,
            'investments': self.investments_tree,
            'savings': self.savings_tree,
            'loans': self.loans_tree
        }
        
        tree = tree_map.get(asset_type)
        if not tree:
            return
        
        selection = tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select an item to delete")
            return
        
        if not messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this item?"):
            return
        
        index = tree.index(selection[0])
        if self.asset_manager.delete_asset(asset_type, index):
            self.update_display()
        else:
            messagebox.showerror("Error", "Failed to delete item")
    
    def update_display(self):
        """Update all displays"""
        # Update summary
        total_assets = self.asset_manager.get_total_value()
        total_debt = self.asset_manager.get_total_debt()
        net_worth = total_assets - total_debt
        
        self.total_assets_label.config(text=f"Total Assets: ${total_assets:,.2f}")
        self.total_debt_label.config(text=f"Total Debt: ${total_debt:,.2f}")
        
        net_color = 'green' if net_worth >= 0 else 'red'
        self.net_worth_label.config(text=f"Net Worth: ${net_worth:,.2f}", foreground=net_color)
        
        # Update possessions
        for item in self.possessions_tree.get_children():
            self.possessions_tree.delete(item)
        
        for possession in self.asset_manager.assets['possessions']:
            self.possessions_tree.insert('', 'end', values=(
                possession['name'],
                possession['category'],
                possession['purchase_date'],
                f"${possession['purchase_price']:,.2f}",
                f"${possession['current_value']:,.2f}",
                possession['notes']
            ))
        
        # Update investments
        for item in self.investments_tree.get_children():
            self.investments_tree.delete(item)
        
        for investment in self.asset_manager.assets['investments']:
            self.investments_tree.insert('', 'end', values=(
                investment['name'],
                investment['type'],
                f"${investment['initial_investment']:,.2f}",
                f"${investment['current_value']:,.2f}",
                f"{investment['return_rate']:.2f}%",
                investment['notes']
            ))
        
        # Update savings
        for item in self.savings_tree.get_children():
            self.savings_tree.delete(item)
        
        for savings in self.asset_manager.assets['savings']:
            self.savings_tree.insert('', 'end', values=(
                savings['name'],
                savings['bank'],
                f"${savings['balance']:,.2f}",
                f"{savings['interest_rate']:.2f}%",
                savings['type'],
                savings['notes']
            ))
        
        # Update loans
        for item in self.loans_tree.get_children():
            self.loans_tree.delete(item)
        
        for loan in self.asset_manager.assets['loans']:
            self.loans_tree.insert('', 'end', values=(
                loan['name'],
                loan['type'],
                f"${loan['original_amount']:,.2f}",
                f"${loan['remaining_balance']:,.2f}",
                f"{loan['interest_rate']:.2f}%",
                f"${loan['monthly_payment']:,.2f}",
                loan['notes']
            ))