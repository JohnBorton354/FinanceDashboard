"""
Categories Tab
Manages custom and default categories with visibility controls.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Callable
import threading
from Logger import Logger
from constants import (
    VALID_TRANSACTION_TYPES,
    INCOME_CATEGORIES, EXPENSE_CATEGORIES, CONTRIBUTION_CATEGORIES,
    INCOME_SUBCATEGORIES, EXPENSE_SUBCATEGORIES, CONTRIBUTION_SUBCATEGORIES
)
from scaling import FontSizes, get_scaled_font


class CategoriesTab:
    """Tab for managing categories and subcategories"""

    def __init__(self, notebook: ttk.Notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Categories")

        # Variables
        self.selected_type_var = tk.StringVar(value="Expense")
        self.new_category_var = tk.StringVar()
        self.new_subcategory_var = tk.StringVar()
        self.selected_category_var = tk.StringVar()
        self.budget_period_var = tk.StringVar(value="monthly")

        # Create layout
        self._create_layout()

        # Initial load
        self._load_all_data()
        self.initialized = True
        
    def _create_layout(self):
        """Create the main layout"""
        # Main container
        main_container = ttk.Frame(self.frame)
        main_container.pack(fill="both", expand=True, padx=10, pady=10)

        # Top controls
        controls_frame = ttk.Frame(main_container)
        controls_frame.pack(fill="x", pady=(0, 10))

        ttk.Label(controls_frame, text="Transaction Type:", font=get_scaled_font("Segoe UI", FontSizes.NORMAL, "bold")).pack(side="left")
        type_combo = ttk.Combobox(
            controls_frame,
            textvariable=self.selected_type_var,
            values=VALID_TRANSACTION_TYPES,
            state="readonly",
            width=15
        )
        type_combo.pack(side="left", padx=10)
        type_combo.bind("<<ComboboxSelected>>", lambda e: self._load_all_data())

        # Action buttons on the right
        btn_frame = ttk.Frame(controls_frame)
        btn_frame.pack(side="right")

        ttk.Button(
            btn_frame,
            text="Restore All Defaults",
            command=self._restore_defaults,
            bootstyle="warning"
        ).pack(side="left", padx=5)

        # Main content - split into left (default) and right (custom)
        content_paned = ttk.PanedWindow(main_container, orient="horizontal")
        content_paned.pack(fill="both", expand=True)

        # Left panel - Default Categories
        self._create_default_panel(content_paned)

        # Right panel - Custom Categories
        self._create_custom_panel(content_paned)

    def _create_default_panel(self, parent):
        """Create panel for default categories"""
        left_frame = ttk.LabelFrame(parent, text="Default Categories")
        parent.add(left_frame, weight=1)

        # Instructions
        ttk.Label(
            left_frame,
            text="Default categories can be hidden but not deleted.",
            foreground="gray",
            font=get_scaled_font("TkDefaultFont", FontSizes.SMALL)
        ).pack(pady=5, padx=10, anchor="w")

        # Categories section
        cat_frame = ttk.LabelFrame(left_frame, text="Categories")
        cat_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # Treeview for default categories with visibility toggle
        columns = ('category', 'status')
        self.default_cat_tree = ttk.Treeview(cat_frame, columns=columns, show='headings', height=8)
        self.default_cat_tree.heading('category', text='Category')
        self.default_cat_tree.heading('status', text='Status')
        self.default_cat_tree.column('category', width=200)
        self.default_cat_tree.column('status', width=80, anchor='center')

        scrollbar = ttk.Scrollbar(cat_frame, orient="vertical", command=self.default_cat_tree.yview)
        self.default_cat_tree.configure(yscrollcommand=scrollbar.set)

        self.default_cat_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.default_cat_tree.bind("<<TreeviewSelect>>", self._on_default_category_selected)

        # Toggle visibility button
        btn_frame = ttk.Frame(cat_frame)
        btn_frame.pack(fill="x", pady=5)
        ttk.Button(btn_frame, text="Toggle Visibility", command=self._toggle_default_category,
                  bootstyle="info-outline").pack(side="left", padx=5)

        # Subcategories section
        subcat_frame = ttk.LabelFrame(left_frame, text="Subcategories (for selected category)")
        subcat_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # Treeview for default subcategories
        columns = ('subcategory', 'status')
        self.default_subcat_tree = ttk.Treeview(subcat_frame, columns=columns, show='headings', height=6)
        self.default_subcat_tree.heading('subcategory', text='Subcategory')
        self.default_subcat_tree.heading('status', text='Status')
        self.default_subcat_tree.column('subcategory', width=200)
        self.default_subcat_tree.column('status', width=80, anchor='center')

        scrollbar2 = ttk.Scrollbar(subcat_frame, orient="vertical", command=self.default_subcat_tree.yview)
        self.default_subcat_tree.configure(yscrollcommand=scrollbar2.set)

        self.default_subcat_tree.pack(side="left", fill="both", expand=True)
        scrollbar2.pack(side="right", fill="y")

        # Toggle subcategory visibility button
        btn_frame2 = ttk.Frame(subcat_frame)
        btn_frame2.pack(fill="x", pady=5)
        ttk.Button(btn_frame2, text="Toggle Visibility", command=self._toggle_default_subcategory,
                  bootstyle="info-outline").pack(side="left", padx=5)

    def _create_custom_panel(self, parent):
        """Create panel for custom categories"""
        right_frame = ttk.LabelFrame(parent, text="Custom Categories")
        parent.add(right_frame, weight=1)

        # Instructions
        ttk.Label(
            right_frame,
            text="Custom categories can be added and removed.",
            foreground="gray",
            font=get_scaled_font("TkDefaultFont", FontSizes.SMALL)
        ).pack(pady=5, padx=10, anchor="w")

        # Categories section
        cat_frame = ttk.LabelFrame(right_frame, text="Custom Categories")
        cat_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # Treeview for custom categories
        columns = ('category', 'budget')
        self.custom_cat_tree = ttk.Treeview(cat_frame, columns=columns, show='headings', height=6)
        self.custom_cat_tree.heading('category', text='Category')
        self.custom_cat_tree.heading('budget', text='Budget Period')
        self.custom_cat_tree.column('category', width=180)
        self.custom_cat_tree.column('budget', width=100, anchor='center')

        scrollbar = ttk.Scrollbar(cat_frame, orient="vertical", command=self.custom_cat_tree.yview)
        self.custom_cat_tree.configure(yscrollcommand=scrollbar.set)

        self.custom_cat_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.custom_cat_tree.bind("<<TreeviewSelect>>", self._on_custom_category_selected)

        # Add/remove controls
        add_frame = ttk.Frame(cat_frame)
        add_frame.pack(fill="x", pady=5)

        self.new_cat_entry = ttk.Entry(add_frame, textvariable=self.new_category_var, width=15)
        self.new_cat_entry.pack(side="left", padx=5)

        # Budget period selector
        self.budget_frame = ttk.Frame(add_frame)
        self.budget_frame.pack(side="left", padx=5)
        ttk.Label(self.budget_frame, text="Budget:").pack(side="left")
        self.budget_combo = ttk.Combobox(
            self.budget_frame,
            textvariable=self.budget_period_var,
            values=["monthly", "annual"],
            state="readonly",
            width=8
        )
        self.budget_combo.pack(side="left", padx=2)

        ttk.Button(add_frame, text="Add", command=self._add_custom_category,
                  bootstyle="success-outline").pack(side="left", padx=5)
        ttk.Button(add_frame, text="Remove", command=self._remove_custom_category,
                  bootstyle="danger-outline").pack(side="left", padx=5)

        # Subcategories section
        subcat_frame = ttk.LabelFrame(right_frame, text="Custom Subcategories")
        subcat_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # Treeview for custom subcategories
        columns = ('subcategory',)
        self.custom_subcat_tree = ttk.Treeview(subcat_frame, columns=columns, show='headings', height=6)
        self.custom_subcat_tree.heading('subcategory', text='Subcategory')
        self.custom_subcat_tree.column('subcategory', width=280)

        scrollbar2 = ttk.Scrollbar(subcat_frame, orient="vertical", command=self.custom_subcat_tree.yview)
        self.custom_subcat_tree.configure(yscrollcommand=scrollbar2.set)

        self.custom_subcat_tree.pack(side="left", fill="both", expand=True)
        scrollbar2.pack(side="right", fill="y")

        # Add/remove controls for subcategories
        add_subframe = ttk.Frame(subcat_frame)
        add_subframe.pack(fill="x", pady=5)

        self.new_subcat_entry = ttk.Entry(add_subframe, textvariable=self.new_subcategory_var, width=20)
        self.new_subcat_entry.pack(side="left", padx=5)

        ttk.Button(add_subframe, text="Add", command=self._add_custom_subcategory,
                  bootstyle="success-outline").pack(side="left", padx=5)
        ttk.Button(add_subframe, text="Remove", command=self._remove_custom_subcategory,
                  bootstyle="danger-outline").pack(side="left", padx=5)

    def _get_default_categories(self):
        """Get default categories for current type"""
        trans_type = self.selected_type_var.get()
        if trans_type == "Income":
            return INCOME_CATEGORIES
        elif trans_type == "Expense":
            return EXPENSE_CATEGORIES
        else:
            return CONTRIBUTION_CATEGORIES

    def _get_default_subcategories(self, category: str):
        """Get default subcategories for a category"""
        trans_type = self.selected_type_var.get()
        if trans_type == "Income":
            return INCOME_SUBCATEGORIES.get(category, [])
        elif trans_type == "Expense":
            return EXPENSE_SUBCATEGORIES.get(category, [])
        else:
            return CONTRIBUTION_SUBCATEGORIES.get(category, [])

    def _load_all_data(self):
        """Load all category data"""
        self._load_default_categories()
        self._load_custom_categories()
        self._update_budget_visibility()

    def _update_budget_visibility(self):
        """Show/hide budget period selector based on transaction type"""
        if self.selected_type_var.get() == "Expense":
            self.budget_frame.pack(side="left", padx=5)
        else:
            self.budget_frame.pack_forget()

    def _load_default_categories(self):
        """Load default categories into treeview"""
        # Save current selection before clearing
        selected_category = None
        selection = self.default_cat_tree.selection()
        if selection:
            item = self.default_cat_tree.item(selection[0])
            selected_category = item['values'][0]

        # Clear existing
        for item in self.default_cat_tree.get_children():
            self.default_cat_tree.delete(item)
        for item in self.default_subcat_tree.get_children():
            self.default_subcat_tree.delete(item)

        trans_type = self.selected_type_var.get()
        default_cats = self._get_default_categories()
        hidden_cats = self.data_manager.get_hidden_categories(trans_type)

        for cat in default_cats:
            status = "Hidden" if cat in hidden_cats else "Visible"
            self.default_cat_tree.insert('', 'end', values=(cat, status))

        # Restore selection if the category still exists
        if selected_category:
            for item_id in self.default_cat_tree.get_children():
                item = self.default_cat_tree.item(item_id)
                if item['values'][0] == selected_category:
                    self.default_cat_tree.selection_set(item_id)
                    self.default_cat_tree.see(item_id)
                    self._load_default_subcategories(selected_category)
                    break

    def _load_default_subcategories(self, category: str):
        """Load default subcategories for selected category"""
        # Save current selection before clearing
        selected_subcategory = None
        selection = self.default_subcat_tree.selection()
        if selection:
            item = self.default_subcat_tree.item(selection[0])
            selected_subcategory = item['values'][0]

        for item in self.default_subcat_tree.get_children():
            self.default_subcat_tree.delete(item)

        trans_type = self.selected_type_var.get()
        subcats = self._get_default_subcategories(category)
        hidden_subcats = self.data_manager.get_hidden_subcategories(trans_type, category)

        for subcat in subcats:
            status = "Hidden" if subcat in hidden_subcats else "Visible"
            self.default_subcat_tree.insert('', 'end', values=(subcat, status))

        # Restore selection if the subcategory still exists
        if selected_subcategory:
            for item_id in self.default_subcat_tree.get_children():
                item = self.default_subcat_tree.item(item_id)
                if item['values'][0] == selected_subcategory:
                    self.default_subcat_tree.selection_set(item_id)
                    self.default_subcat_tree.see(item_id)
                    break

    def _load_custom_categories(self):
        """Load custom categories into treeview"""
        # Save current selection before clearing
        selected_category = None
        selection = self.custom_cat_tree.selection()
        if selection:
            item = self.custom_cat_tree.item(selection[0])
            selected_category = item['values'][0]

        for item in self.custom_cat_tree.get_children():
            self.custom_cat_tree.delete(item)
        for item in self.custom_subcat_tree.get_children():
            self.custom_subcat_tree.delete(item)

        trans_type = self.selected_type_var.get()

        if trans_type == "Expense":
            custom_cats = self.data_manager.get_custom_categories_with_budget_period(trans_type)
            for cat_item in custom_cats:
                budget = cat_item.get('budget_period', 'monthly').title()
                self.custom_cat_tree.insert('', 'end', values=(cat_item['category'], budget))
        else:
            custom_cats = self.data_manager.get_custom_categories(trans_type)
            for cat in custom_cats:
                self.custom_cat_tree.insert('', 'end', values=(cat, "N/A"))

        # Restore selection if the category still exists
        if selected_category:
            for item_id in self.custom_cat_tree.get_children():
                item = self.custom_cat_tree.item(item_id)
                if item['values'][0] == selected_category:
                    self.custom_cat_tree.selection_set(item_id)
                    self.custom_cat_tree.see(item_id)
                    self.selected_category_var.set(selected_category)
                    self._load_custom_subcategories(selected_category)
                    break

    def _load_custom_subcategories(self, category: str):
        """Load custom subcategories for selected category"""
        # Save current selection before clearing
        selected_subcategory = None
        selection = self.custom_subcat_tree.selection()
        if selection:
            item = self.custom_subcat_tree.item(selection[0])
            selected_subcategory = item['values'][0]

        for item in self.custom_subcat_tree.get_children():
            self.custom_subcat_tree.delete(item)

        trans_type = self.selected_type_var.get()
        subcats = self.data_manager.get_custom_subcategories(trans_type, category)

        for subcat in subcats:
            self.custom_subcat_tree.insert('', 'end', values=(subcat,))

        # Restore selection if the subcategory still exists
        if selected_subcategory:
            for item_id in self.custom_subcat_tree.get_children():
                item = self.custom_subcat_tree.item(item_id)
                if item['values'][0] == selected_subcategory:
                    self.custom_subcat_tree.selection_set(item_id)
                    self.custom_subcat_tree.see(item_id)
                    break

    def _on_default_category_selected(self, event=None):
        """Handle default category selection"""
        selection = self.default_cat_tree.selection()
        if selection:
            item = self.default_cat_tree.item(selection[0])
            category = item['values'][0]
            self._load_default_subcategories(category)

    def _on_custom_category_selected(self, event=None):
        """Handle custom category selection"""
        selection = self.custom_cat_tree.selection()
        if selection:
            item = self.custom_cat_tree.item(selection[0])
            category = item['values'][0]
            self.selected_category_var.set(category)
            self._load_custom_subcategories(category)

    def _toggle_default_category(self):
        """Toggle visibility of selected default category"""
        selection = self.default_cat_tree.selection()
        if not selection:
            messagebox.showwarning("Selection Required", "Please select a category to toggle.")
            return

        item = self.default_cat_tree.item(selection[0])
        category = item['values'][0]
        current_status = item['values'][1]
        trans_type = self.selected_type_var.get()

        if current_status == "Visible":
            self.data_manager.hide_category(trans_type, category)
        else:
            self.data_manager.show_category(trans_type, category)

        self._load_default_categories()
        self.refresh_callback()

    def _toggle_default_subcategory(self):
        """Toggle visibility of selected default subcategory"""
        # Get selected category first
        cat_selection = self.default_cat_tree.selection()
        if not cat_selection:
            messagebox.showwarning("Selection Required", "Please select a category first.")
            return

        cat_item = self.default_cat_tree.item(cat_selection[0])
        category = cat_item['values'][0]

        # Get selected subcategory
        selection = self.default_subcat_tree.selection()
        if not selection:
            messagebox.showwarning("Selection Required", "Please select a subcategory to toggle.")
            return

        item = self.default_subcat_tree.item(selection[0])
        subcategory = item['values'][0]
        current_status = item['values'][1]
        trans_type = self.selected_type_var.get()

        if current_status == "Visible":
            self.data_manager.hide_subcategory(trans_type, category, subcategory)
        else:
            self.data_manager.show_subcategory(trans_type, category, subcategory)

        self._load_default_subcategories(category)
        self.refresh_callback()

    def _add_custom_category(self):
        """Add a new custom category"""
        new_category = self.new_category_var.get().strip()
        if not new_category:
            messagebox.showwarning("Input Required", "Please enter a category name.")
            return

        trans_type = self.selected_type_var.get()
        default_cats = self._get_default_categories()
        existing_custom = self.data_manager.get_custom_categories(trans_type)

        if new_category in default_cats or new_category in existing_custom:
            messagebox.showwarning("Duplicate", f"Category '{new_category}' already exists.")
            return

        budget_period = self.budget_period_var.get() if trans_type == "Expense" else "monthly"
        self.data_manager.add_custom_category(trans_type, new_category, budget_period)

        self._load_custom_categories()
        self.new_category_var.set("")
        self.refresh_callback()

        messagebox.showinfo("Success", f"Category '{new_category}' added successfully.")

    def _remove_custom_category(self):
        """Remove selected custom category"""
        selection = self.custom_cat_tree.selection()
        if not selection:
            messagebox.showwarning("Selection Required", "Please select a category to remove.")
            return

        item = self.custom_cat_tree.item(selection[0])
        category = item['values'][0]
        trans_type = self.selected_type_var.get()

        if messagebox.askyesno("Confirm Delete", f"Delete category '{category}' and all its subcategories?"):
            self.data_manager.delete_custom_category(trans_type, category)
            self._load_custom_categories()
            self.refresh_callback()

    def _add_custom_subcategory(self):
        """Add a new custom subcategory"""
        category = self.selected_category_var.get()
        if not category:
            messagebox.showwarning("Selection Required", "Please select a category first.")
            return

        new_subcategory = self.new_subcategory_var.get().strip()
        if not new_subcategory:
            messagebox.showwarning("Input Required", "Please enter a subcategory name.")
            return

        trans_type = self.selected_type_var.get()
        default_subcats = self._get_default_subcategories(category)
        existing_custom = self.data_manager.get_custom_subcategories(trans_type, category)

        if new_subcategory in default_subcats or new_subcategory in existing_custom:
            messagebox.showwarning("Duplicate", f"Subcategory '{new_subcategory}' already exists.")
            return

        self.data_manager.add_custom_subcategory(trans_type, category, new_subcategory)
        self._load_custom_subcategories(category)
        self.new_subcategory_var.set("")
        self.refresh_callback()

        messagebox.showinfo("Success", f"Subcategory '{new_subcategory}' added successfully.")

    def _remove_custom_subcategory(self):
        """Remove selected custom subcategory"""
        selection = self.custom_subcat_tree.selection()
        if not selection:
            messagebox.showwarning("Selection Required", "Please select a subcategory to remove.")
            return

        category = self.selected_category_var.get()
        if not category:
            return

        item = self.custom_subcat_tree.item(selection[0])
        subcategory = item['values'][0]
        trans_type = self.selected_type_var.get()

        if messagebox.askyesno("Confirm Delete", f"Delete subcategory '{subcategory}'?"):
            self.data_manager.delete_custom_subcategory(trans_type, category, subcategory)
            self._load_custom_subcategories(category)
            self.refresh_callback()

    def _restore_defaults(self):
        """Restore all categories to defaults"""
        if messagebox.askyesno(
            "Confirm Restore",
            "This will:\n\n"
            "• Show all hidden default categories\n"
            "• Remove all custom categories\n\n"
            "Are you sure?"
        ):
            self.data_manager.reset_custom_categories()
            self.data_manager.clear_hidden_categories()
            self._load_all_data()
            self.refresh_callback()
            messagebox.showinfo("Restored", "Categories restored to defaults.")

    def update_display(self):
        """Refresh the display"""
        self._load_all_data()
