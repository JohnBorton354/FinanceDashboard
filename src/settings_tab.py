"""
Settings Tab
Provides application settings for controlling behavior and preferences.
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
from typing import Callable
from Logger import Logger
from scaling import FontSizes, get_scaled_font


class SettingsTab:
    """Tab for application settings and preferences"""

    # Settings keys
    OFFLINE_MODE = 'offline_mode'
    DISABLE_AUTO_LOAD_CACHE = 'disable_auto_load_cache'
    FULLSCREEN_ON_START = 'fullscreen_on_start'

    def __init__(self, parent_notebook, data_manager, refresh_callback: Callable, dashboard=None):
        self.initialized = False
        self.parent_notebook = parent_notebook
        self.data_manager = data_manager
        self.refresh_callback = refresh_callback
        self.dashboard = dashboard  # Reference to dashboard for fullscreen toggle
        self.logger = Logger.get_instance()
        self.logger.debug("Entered")

        # Create the tab frame
        self.frame = ttk.Frame(parent_notebook)
        parent_notebook.add(self.frame, text="Settings")

        # Setting variables
        self.offline_mode_var = tk.BooleanVar(value=False)
        self.disable_auto_load_var = tk.BooleanVar(value=False)
        self.fullscreen_on_start_var = tk.BooleanVar(value=False)

        # Load saved settings
        self._load_settings()

        # Create UI
        self._create_layout()
        self.initialized = True

    def _create_layout(self):
        """Create the main layout"""
        main_frame = ttk.Frame(self.frame, padding=20)
        main_frame.pack(fill='both', expand=True)

        # Title
        ttk.Label(main_frame, text="Application Settings",
                  font=get_scaled_font('Segoe UI', FontSizes.TITLE, 'bold')).pack(anchor='w', pady=(0, 20))

        # Investment Data Settings
        self._create_investment_settings(main_frame)

        # Display Settings
        self._create_display_settings(main_frame)

        # Save button
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill='x', pady=(30, 0))

        tb.Button(btn_frame, text="Save Settings", command=self._save_settings,
                  bootstyle="success", width=20).pack(side='left')

        tb.Button(btn_frame, text="Reset to Defaults", command=self._reset_defaults,
                  bootstyle="secondary-outline", width=20).pack(side='left', padx=(10, 0))

        # Status label
        self.status_var = tk.StringVar(value="")
        ttk.Label(main_frame, textvariable=self.status_var,
                  foreground='#6bcf7f').pack(anchor='w', pady=(15, 0))

    def _create_investment_settings(self, parent):
        """Create investment data settings section"""
        section = ttk.LabelFrame(parent, text="Investment Data", padding=15)
        section.pack(fill='x', pady=(0, 15))

        # Offline mode
        offline_frame = ttk.Frame(section)
        offline_frame.pack(fill='x', pady=5)

        ttk.Checkbutton(offline_frame, text="Offline Mode",
                        variable=self.offline_mode_var,
                        command=self._on_setting_change).pack(side='left')

        ttk.Label(offline_frame, text="(Use cached data only, no network requests)",
                  foreground='#888888',
                  font=get_scaled_font('Segoe UI', FontSizes.SMALL)).pack(side='left', padx=(10, 0))

        # Description
        desc1 = ttk.Label(section,
                          text="When enabled, the app will not make any API calls to fetch stock or crypto prices. "
                               "Only previously cached data will be used. This is useful for offline use or to reduce API usage.",
                          wraplength=550, foreground='#aaaaaa',
                          font=get_scaled_font('Segoe UI', FontSizes.SMALL))
        desc1.pack(anchor='w', pady=(5, 15))

        # Disable cache loading - Portfolio Management Only mode
        cache_frame = ttk.Frame(section)
        cache_frame.pack(fill='x', pady=5)

        ttk.Checkbutton(cache_frame, text="Portfolio Management Only",
                        variable=self.disable_auto_load_var,
                        command=self._on_setting_change).pack(side='left')

        ttk.Label(cache_frame, text="(Requires restart)",
                  foreground='#888888',
                  font=get_scaled_font('Segoe UI', FontSizes.SMALL)).pack(side='left', padx=(10, 0))

        # Description
        desc2 = ttk.Label(section,
                          text="When enabled, the app will only show the Manage Portfolios tab in the Investments section. "
                               "Summary, Discovery, and Holdings tabs will be hidden. "
                               "This is useful if you only want to manage your portfolio without loading market data.",
                          wraplength=550, foreground='#aaaaaa',
                          font=get_scaled_font('Segoe UI', FontSizes.SMALL))
        desc2.pack(anchor='w', pady=(5, 0))

    def _create_display_settings(self, parent):
        """Create display settings section"""
        section = ttk.LabelFrame(parent, text="Display", padding=15)
        section.pack(fill='x', pady=(0, 15))

        # Fullscreen toggle
        fs_frame = ttk.Frame(section)
        fs_frame.pack(fill='x', pady=5)

        if self.dashboard:
            is_fullscreen = getattr(self.dashboard, '_is_fullscreen', False)
            fs_text = "Exit Fullscreen (F11)" if is_fullscreen else "Enter Fullscreen (F11)"
            tb.Button(fs_frame, text=fs_text,
                      command=self._toggle_fullscreen,
                      bootstyle="info-outline", width=25).pack(side='left')

            ttk.Label(fs_frame, text="Toggle fullscreen mode",
                      foreground='#888888',
                      font=get_scaled_font('Segoe UI', FontSizes.SMALL)).pack(side='left', padx=(10, 0))

        # Fullscreen on start option
        fs_start_frame = ttk.Frame(section)
        fs_start_frame.pack(fill='x', pady=(15, 5))

        ttk.Checkbutton(fs_start_frame, text="Start in fullscreen mode",
                        variable=self.fullscreen_on_start_var,
                        command=self._on_setting_change).pack(side='left')

        ttk.Label(fs_start_frame, text="(Launch the app in fullscreen)",
                  foreground='#888888',
                  font=get_scaled_font('Segoe UI', FontSizes.SMALL)).pack(side='left', padx=(10, 0))

    def _toggle_fullscreen(self):
        """Toggle fullscreen mode"""
        if self.dashboard:
            self.dashboard._toggle_fullscreen(None)

    def _on_setting_change(self):
        """Called when any setting is changed"""
        self.status_var.set("Settings changed. Click 'Save Settings' to apply.")

    def _load_settings(self):
        """Load settings from database"""
        try:
            # Load each setting
            offline_mode = self.data_manager.get_profile_value(self.OFFLINE_MODE, 'false')
            self.offline_mode_var.set(offline_mode.lower() == 'true')

            auto_load_disabled = self.data_manager.get_profile_value(self.DISABLE_AUTO_LOAD_CACHE, 'false')
            self.disable_auto_load_var.set(auto_load_disabled.lower() == 'true')

            fullscreen_start = self.data_manager.get_profile_value(self.FULLSCREEN_ON_START, 'false')
            self.fullscreen_on_start_var.set(fullscreen_start.lower() == 'true')

        except Exception as e:
            self.logger.error(f"Error loading settings: {e}")

    def _save_settings(self):
        """Save settings to database"""
        try:
            settings = {
                self.OFFLINE_MODE: str(self.offline_mode_var.get()).lower(),
                self.DISABLE_AUTO_LOAD_CACHE: str(self.disable_auto_load_var.get()).lower(),
                self.FULLSCREEN_ON_START: str(self.fullscreen_on_start_var.get()).lower(),
            }

            self.data_manager.save_user_profile(settings)
            self.status_var.set("Settings saved successfully!")
            self.logger.info("Settings saved")

            # Apply settings immediately
            self._apply_settings_to_app()

        except Exception as e:
            self.status_var.set(f"Error saving settings: {e}")
            self.logger.error(f"Error saving settings: {e}")

    def _apply_settings_to_app(self):
        """Apply settings to the running application"""
        try:
            from stock_cache import set_api_queries_disabled
            from crypto_cache import set_crypto_api_disabled

            is_offline = self.offline_mode_var.get()
            set_api_queries_disabled(is_offline)
            set_crypto_api_disabled(is_offline)
        except Exception as e:
            self.logger.error(f"Error applying settings: {e}")

    def _reset_defaults(self):
        """Reset all settings to defaults"""
        self.offline_mode_var.set(False)
        self.disable_auto_load_var.set(False)
        self.fullscreen_on_start_var.set(False)
        self._save_settings()
        self.status_var.set("Settings reset to defaults.")

    def update_display(self):
        """Refresh the display"""
        self._load_settings()

    # Static methods for other modules to check settings
    @staticmethod
    def is_offline_mode(data_manager) -> bool:
        """Check if offline mode is enabled"""
        try:
            value = data_manager.get_profile_value(SettingsTab.OFFLINE_MODE, 'false')
            return value.lower() == 'true'
        except Exception:
            return False

    @staticmethod
    def is_auto_load_disabled(data_manager) -> bool:
        """Check if auto-load cache is disabled"""
        try:
            value = data_manager.get_profile_value(SettingsTab.DISABLE_AUTO_LOAD_CACHE, 'false')
            return value.lower() == 'true'
        except Exception:
            return False
