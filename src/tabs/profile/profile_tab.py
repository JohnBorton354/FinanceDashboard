"""
Profile Tab
Manages user profile settings including:
- Personal information (name, birthday, age)
- Retirement goals (retirement age, withdrawal targets)
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, date
from typing import Callable, Optional, Dict, List
from ttkbootstrap.constants import *
import ttkbootstrap as ttkb

from Logger import Logger
from scaling import FontSizes, get_scaled_font


class ProfileTab:
    """Tab for managing user profile and preferences"""

    def __init__(self, notebook: ttk.Notebook, data_manager, refresh_callback: Callable):
        self.initialized = False
        self.notebook = notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create main frame
        self.frame = ttk.Frame(self.notebook)
        self.notebook.add(self.frame, text="Your Profile")

        # Variables for user info
        self.name_var = tk.StringVar()
        self.birthday_var = tk.StringVar()
        self.age_var = tk.StringVar(value="--")
        self.state_var = tk.StringVar(value="")
        self.city_var = tk.StringVar(value="")
        self.retirement_age_var = tk.StringVar(value="65")
        self.monthly_withdrawal_var = tk.StringVar(value="4000")
        self.annual_withdrawal_var = tk.StringVar(value="48000")

        # US States list
        self.us_states = [
            "", "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado",
            "Connecticut", "Delaware", "Florida", "Georgia", "Hawaii", "Idaho",
            "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana",
            "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota",
            "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
            "New Hampshire", "New Jersey", "New Mexico", "New York",
            "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon",
            "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota",
            "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
            "West Virginia", "Wisconsin", "Wyoming", "District of Columbia"
        ]

        # Create the layout
        self._create_layout()

        # Load existing profile data
        self.load_profile()
        self.initialized = True

    def _create_layout(self):
        """Create the main layout"""
        # Create main container with scrolling
        main_container = ttk.Frame(self.frame)
        main_container.pack(fill="both", expand=True, padx=10, pady=10)

        # Create canvas with scrollbar
        canvas = tk.Canvas(main_container, highlightthickness=0)
        scrollbar = ttk.Scrollbar(main_container, orient="vertical", command=canvas.yview)
        self.left_scrollable = ttk.Frame(canvas)

        self.left_scrollable.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=self.left_scrollable, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        # Make scrollable frame expand to canvas width
        def _on_canvas_configure(event):
            canvas.itemconfig(canvas.find_all()[0], width=event.width)
        canvas.bind('<Configure>', _on_canvas_configure)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Enable mousewheel scrolling
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel))

        # Create sections: Personal Info, Retirement Goals, Action Buttons
        self._create_user_info_section()
        self._create_retirement_section()
        self._create_action_buttons()

    def _create_user_info_section(self):
        """Create the user information section"""
        frame = ttk.LabelFrame(self.left_scrollable, text="Personal Information", padding=15)
        frame.pack(fill="x", padx=5, pady=5)

        # Name
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Name:", width=12).pack(side="left")
        ttk.Entry(row, textvariable=self.name_var, width=25).pack(side="left", padx=5, fill="x", expand=True)

        # Birthday
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Birthday:", width=12).pack(side="left")
        birthday_entry = ttk.Entry(row, textvariable=self.birthday_var, width=12)
        birthday_entry.pack(side="left", padx=5)
        ttk.Label(row, text="(YYYY-MM-DD)", foreground="gray", font=("TkDefaultFont", 8)).pack(side="left")

        # Bind birthday entry to calculate age
        self.birthday_var.trace_add("write", self._calculate_age)

        # Age (calculated, read-only)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Current Age:", width=12).pack(side="left")
        age_label = ttk.Label(row, textvariable=self.age_var, font=("TkDefaultFont", 10, "bold"))
        age_label.pack(side="left", padx=5)
        ttk.Label(row, text="years", foreground="gray").pack(side="left")

        # State
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="State:", width=12).pack(side="left")
        state_combo = ttk.Combobox(
            row,
            textvariable=self.state_var,
            values=self.us_states,
            state="readonly",
            width=20
        )
        state_combo.pack(side="left", padx=5)
        ttk.Label(row, text="(for tax calculations)", foreground="gray", font=("TkDefaultFont", 8)).pack(side="left")

        # City
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="City:", width=12).pack(side="left")
        ttk.Entry(row, textvariable=self.city_var, width=25).pack(side="left", padx=5, fill="x", expand=True)
        ttk.Label(row, text="(for cost of living)", foreground="gray", font=("TkDefaultFont", 8)).pack(side="left")

    def _create_retirement_section(self):
        """Create the retirement goals section"""
        frame = ttk.LabelFrame(self.left_scrollable, text="Retirement Goals", padding=15)
        frame.pack(fill="x", padx=5, pady=5)

        # Retirement Age
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Target Retirement Age:", width=22).pack(side="left")
        retirement_spin = ttk.Spinbox(
            row,
            textvariable=self.retirement_age_var,
            from_=50, to=80,
            width=8
        )
        retirement_spin.pack(side="left", padx=5)

        # Years until retirement (calculated) - on its own row
        self.years_until_retirement_var = tk.StringVar(value="--")
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Years until retirement:", width=22).pack(side="left")
        ttk.Label(row, textvariable=self.years_until_retirement_var, font=("TkDefaultFont", 10, "bold")).pack(side="left")

        # Monthly Withdrawal Goal
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Monthly Withdrawal Goal:", width=22).pack(side="left")
        ttk.Entry(row, textvariable=self.monthly_withdrawal_var, width=10).pack(side="left", padx=5)
        ttk.Label(row, text="$", foreground="gray").pack(side="left")

        # Bind to calculate annual
        self.monthly_withdrawal_var.trace_add("write", self._calculate_annual_withdrawal)

        # Annual Withdrawal (calculated)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="Annual Withdrawal:", width=22).pack(side="left")
        ttk.Label(row, textvariable=self.annual_withdrawal_var, font=("TkDefaultFont", 10, "bold")).pack(side="left", padx=5)

        # 4% Rule Calculator
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(10, 5))
        ttk.Label(row, text="Required Nest Egg (4% Rule):", width=22).pack(side="left")
        self.nest_egg_var = tk.StringVar(value="--")
        ttk.Label(row, textvariable=self.nest_egg_var, font=("TkDefaultFont", 10, "bold"), foreground="#2E8B57").pack(side="left", padx=5)

        # Bind retirement age to update years until retirement
        self.retirement_age_var.trace_add("write", self._update_retirement_calculations)

    def _create_action_buttons(self):
        """Create save button"""
        button_frame = ttk.Frame(self.left_scrollable)
        button_frame.pack(fill="x", padx=5, pady=15)

        ttk.Button(
            button_frame,
            text="Save Profile",
            command=self._save_profile,
            bootstyle="success",
            width=15
        ).pack(side="left", padx=5)

    def _calculate_age(self, *args):
        """Calculate age from birthday in years, months, and days"""
        try:
            birthday_str = self.birthday_var.get()
            if len(birthday_str) == 10:  # YYYY-MM-DD format
                birthday = datetime.strptime(birthday_str, "%Y-%m-%d").date()
                today = date.today()

                # Calculate years, months, days
                years = today.year - birthday.year
                months = today.month - birthday.month
                days = today.day - birthday.day

                # Adjust for negative days
                if days < 0:
                    months -= 1
                    # Get days in previous month
                    prev_month = today.month - 1 if today.month > 1 else 12
                    prev_year = today.year if today.month > 1 else today.year - 1
                    days_in_prev_month = (date(prev_year, prev_month + 1, 1) - date(prev_year, prev_month, 1)).days if prev_month < 12 else 31
                    days += days_in_prev_month

                # Adjust for negative months
                if months < 0:
                    years -= 1
                    months += 12

                # Store just years for calculations
                self._current_age_years = years
                self._birthday = birthday

                # Format display string
                parts = []
                if years > 0:
                    parts.append(f"{years} yr{'s' if years != 1 else ''}")
                if months > 0:
                    parts.append(f"{months} mo")
                if days > 0 or (years == 0 and months == 0):
                    parts.append(f"{days} day{'s' if days != 1 else ''}")

                self.age_var.set(", ".join(parts))
                self._update_retirement_calculations()
        except ValueError:
            self.age_var.set("--")
            self._current_age_years = None
            self._birthday = None

    def _calculate_annual_withdrawal(self, *args):
        """Calculate annual withdrawal from monthly"""
        try:
            monthly = float(self.monthly_withdrawal_var.get().replace(",", ""))
            annual = monthly * 12
            self.annual_withdrawal_var.set(f"${annual:,.0f}")
            self._update_nest_egg()
        except ValueError:
            self.annual_withdrawal_var.set("--")

    def _update_nest_egg(self):
        """Calculate required nest egg using 4% rule"""
        try:
            monthly = float(self.monthly_withdrawal_var.get().replace(",", ""))
            annual = monthly * 12
            nest_egg = annual / 0.04  # 4% rule
            self.nest_egg_var.set(f"${nest_egg:,.0f}")
        except ValueError:
            self.nest_egg_var.set("--")

    def _update_retirement_calculations(self, *args):
        """Update time until retirement in years, months, and days"""
        try:
            retirement_age = int(self.retirement_age_var.get())

            # Use stored birthday to calculate exact retirement date
            if hasattr(self, '_birthday') and self._birthday:
                birthday = self._birthday
                today = date.today()

                # Calculate retirement date (birthday + retirement_age years)
                retirement_date = date(birthday.year + retirement_age, birthday.month, birthday.day)

                if retirement_date <= today:
                    self.years_until_retirement_var.set("Already retired!")
                    return

                # Calculate difference
                years = retirement_date.year - today.year
                months = retirement_date.month - today.month
                days = retirement_date.day - today.day

                # Adjust for negative days
                if days < 0:
                    months -= 1
                    prev_month = today.month - 1 if today.month > 1 else 12
                    prev_year = today.year if today.month > 1 else today.year - 1
                    days_in_prev_month = (date(prev_year, prev_month + 1, 1) - date(prev_year, prev_month, 1)).days if prev_month < 12 else 31
                    days += days_in_prev_month

                # Adjust for negative months
                if months < 0:
                    years -= 1
                    months += 12

                # Format display string
                parts = []
                if years > 0:
                    parts.append(f"{years} yr{'s' if years != 1 else ''}")
                if months > 0:
                    parts.append(f"{months} mo")
                if days > 0 or (years == 0 and months == 0):
                    parts.append(f"{days} day{'s' if days != 1 else ''}")

                self.years_until_retirement_var.set(", ".join(parts))
            else:
                # Fallback to simple calculation if no birthday
                if hasattr(self, '_current_age_years') and self._current_age_years is not None:
                    years = retirement_age - self._current_age_years
                    if years > 0:
                        self.years_until_retirement_var.set(f"{years} years")
                    elif years == 0:
                        self.years_until_retirement_var.set("This year!")
                    else:
                        self.years_until_retirement_var.set("Already retired!")
                else:
                    self.years_until_retirement_var.set("--")
        except (ValueError, Exception):
            self.years_until_retirement_var.set("--")

    def _save_profile(self):
        """Save profile data to database"""
        try:
            profile_data = {
                'name': self.name_var.get(),
                'birthday': self.birthday_var.get(),
                'state': self.state_var.get(),
                'city': self.city_var.get(),
                'retirement_age': self.retirement_age_var.get(),
                'monthly_withdrawal': self.monthly_withdrawal_var.get()
            }

            self.data_manager.save_user_profile(profile_data)
            messagebox.showinfo("Saved", "Profile saved successfully.")

            # Refresh other tabs if needed
            self.refresh_callback()

        except Exception as e:
            self.logger.error(f"Error saving profile: {e}")
            messagebox.showerror("Error", f"Failed to save profile: {e}")

    def load_profile(self):
        """Load profile data from database"""
        try:
            profile = self.data_manager.get_user_profile()

            if profile:
                self.name_var.set(profile.get('name', ''))
                self.birthday_var.set(profile.get('birthday', ''))
                self.state_var.set(profile.get('state', ''))
                self.city_var.set(profile.get('city', ''))
                self.retirement_age_var.set(profile.get('retirement_age', '65'))
                self.monthly_withdrawal_var.set(profile.get('monthly_withdrawal', '4000'))

            # Trigger calculations
            self._calculate_age()
            self._calculate_annual_withdrawal()

        except Exception as e:
            self.logger.error(f"Error loading profile: {e}")

    def update_display(self):
        """Refresh the display (called by dashboard refresh)"""
        self.load_profile()
