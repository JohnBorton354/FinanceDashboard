"""
Main Dashboard Controller
Handles the primary application window and sidebar navigation with sectioned tabs.
"""

import tkinter as tk
from tkinter import ttk
import ttkbootstrap as tb
import matplotlib.pyplot as plt
import seaborn as sns
import sys
import os
from Logger import *
import threading

from data_manager import *

from tabs import (
    InputTab, ImportTab, PortfolioDataTab, SettingsTab,
    HomeTab, BudgetTab, ForecastTab, ProfileTab, CategoriesTab, SubscriptionsTab,
    SpendingTab, TaxesTab, CostOfLivingTab, StockDiscoveryTab, StockHoldingsTab,
    StockManagementTab, StockSummaryTab, CryptoDiscoveryTab,
    SavingsTab, LoansTab
)
from stock_cache import set_api_queries_disabled
from crypto_cache import set_crypto_api_disabled
from tutorial import run_tutorial_if_needed, show_tutorial
from scaling import (ScalingManager, FontSizes, Dimensions,
                     get_scaled_font, get_scaled_dimension, configure_widget_scaling)


class FinanceDashboard:
    """Main dashboard application class with sidebar navigation"""

    def __init__(self, root, data_manager=None, skip_initial_refresh=False):
        self.root = root
        self.root.title("Personal Finance Dashboard")
        self.root.geometry("1400x960")

        self.logger = Logger.get_instance()
        self.logger.debug("Entered")
        self.initialized = False
        self.allTabs = []
        self.skip_initial_refresh = skip_initial_refresh

        # Initialize scaling based on screen size (may already be done by launcher)
        ScalingManager.initialize(root)
        configure_widget_scaling(root)

        # Fullscreen state tracking
        self._is_fullscreen = False
        self._windowed_geometry = None

        # Bind fullscreen keys
        self.root.bind('<F11>', self._toggle_fullscreen)
        self.root.bind('<Escape>', self._exit_fullscreen)

        # Set seaborn style
        sns.set_style("darkgrid")
        sns.set_palette("husl")
        plt.style.use('seaborn-v0_8')

        # Use provided data manager or create new one
        if data_manager is not None:
            self.data_manager = data_manager
        else:
            db_path = get_data_path("finance_data.db")
            self.data_manager = DataManager(db_path)

        # Load and apply settings
        self._apply_settings()

        # Configure styling
        self._configure_styles()

        # Create main layout with sidebar
        self._create_layout()

        # Initialize all tabs
        self._initialize_tabs()

        # Initial refresh of all tabs (skip if launcher will do it)
        if not skip_initial_refresh:
            self.refresh_all_tabs()

        # All tabs set initialized = True synchronously in their __init__
        self.initialized = True

        # Select Home section by default
        self._select_section("Home")

        # Run tutorial for first-time users (skip during loading screen)
        if not skip_initial_refresh:
            run_tutorial_if_needed(root, self.section_notebooks["Home"], self.data_manager, dashboard=self, force_check=True)

        # Schedule a delayed refresh to ensure charts render after window is visible
        if not skip_initial_refresh:
            self.root.after(200, self._delayed_initial_refresh)

    def _delayed_initial_refresh(self):
        """Refresh home tab after window is fully visible to ensure charts render properly"""
        try:
            self.home_tab.update_dashboard()
        except Exception as e:
            self.logger.error(f"Error in delayed refresh: {e}")

    def _configure_styles(self):
        """Configure consistent styling for the application with scaled fonts.

        Uses a modern dark theme matching the loading screen:
        - Background: #0d1117 (dark), #161b22 (mid), #21262d (light)
        - Accent: #58a6ff (blue), #3fb950 (green), #a371f7 (purple)
        - Text: #f0f6fc (primary), #8b949e (secondary)
        """
        style = ttk.Style()

        # Modern color palette (matching loading screen)
        colors = {
            'bg_dark': '#0d1117',
            'bg_mid': '#161b22',
            'bg_light': '#21262d',
            'accent_blue': '#58a6ff',
            'accent_green': '#3fb950',
            'accent_purple': '#a371f7',
            'text_primary': '#f0f6fc',
            'text_secondary': '#8b949e',
            'text_muted': '#484f58',
            'hover': '#30363d',
            'selected': '#1f6feb',
        }

        # Get scaled padding values
        btn_pad_x = get_scaled_dimension(Dimensions.BUTTON_PADDING_X)
        btn_pad_y = get_scaled_dimension(Dimensions.BUTTON_PADDING_Y)
        tab_pad_x = get_scaled_dimension(12)
        tab_pad_y = get_scaled_dimension(8)
        row_height = get_scaled_dimension(Dimensions.TREEVIEW_ROW_HEIGHT)

        # Sidebar button styling - modern flat design
        style.configure("Sidebar.TButton",
                font=get_scaled_font("Segoe UI", FontSizes.MEDIUM),
                padding=(btn_pad_x, btn_pad_y))

        style.map("Sidebar.TButton",
                background=[("active", colors['hover']), ("selected", colors['selected'])],
                foreground=[("active", colors['text_primary'])])

        # Selected sidebar button - accent color
        style.configure("SidebarSelected.TButton",
                font=get_scaled_font("Segoe UI", FontSizes.MEDIUM, "bold"),
                padding=(btn_pad_x, btn_pad_y),
                background=colors['selected'])

        # Tab styling - cleaner, more modern look
        style.configure("TNotebook.Tab",
                background=colors['bg_light'],
                foreground=colors['text_secondary'],
                font=get_scaled_font("Segoe UI", FontSizes.MEDIUM),
                padding=(tab_pad_x, tab_pad_y))

        style.map("TNotebook.Tab",
          background=[("selected", colors['bg_mid']), ("active", colors['hover'])],
          foreground=[("selected", colors['text_primary']), ("active", colors['text_primary'])])

        # Treeview styling - modern dark theme
        style.configure("Treeview",
                background=colors['bg_mid'],
                foreground=colors['text_primary'],
                fieldbackground=colors['bg_mid'],
                rowheight=row_height,
                font=get_scaled_font("Segoe UI", FontSizes.NORMAL))

        style.configure("Treeview.Heading",
                background=colors['bg_light'],
                foreground=colors['text_primary'],
                font=get_scaled_font("Segoe UI", FontSizes.NORMAL, "bold"))

        style.map("Treeview",
                background=[("selected", colors['selected'])],
                foreground=[("selected", "#ffffff")])

        # LabelFrame styling - modern with accent border feel
        style.configure("TLabelframe",
                background=colors['bg_mid'])

        style.configure("TLabelframe.Label",
                font=get_scaled_font("Segoe UI", FontSizes.NORMAL, "bold"),
                foreground=colors['accent_blue'])

        # Entry and Combobox styling
        style.configure("TEntry",
                fieldbackground=colors['bg_light'],
                foreground=colors['text_primary'])

        style.configure("TCombobox",
                fieldbackground=colors['bg_light'],
                foreground=colors['text_primary'],
                arrowcolor=colors['text_secondary'])

        # Button styling - subtle hover effects
        style.configure("TButton",
                font=get_scaled_font("Segoe UI", FontSizes.NORMAL))

        # Progress bar with accent color
        style.configure("TProgressbar",
                troughcolor=colors['bg_dark'],
                background=colors['accent_blue'])

    def _create_layout(self):
        """Create the main layout with sidebar and content area"""
        # Get scaled dimensions — sidebar has a floor of 190px so "Finance Dashboard"
        # label is never clipped on small/lower-DPI screens
        sidebar_width = max(140, get_scaled_dimension(Dimensions.SIDEBAR_WIDTH))
        frame_padding = get_scaled_dimension(Dimensions.FRAME_PADDING)
        btn_width = max(14, int(16 * ScalingManager.get_scale_factor()))

        # Main container
        self.main_container = ttk.Frame(self.root)
        self.main_container.pack(fill='both', expand=True)

        # Left sidebar
        self.sidebar = ttk.Frame(self.main_container, width=sidebar_width)
        self.sidebar.pack(side='left', fill='y', padx=(frame_padding, 0), pady=frame_padding)
        self.sidebar.pack_propagate(False)  # Prevent sidebar from shrinking

        # Sidebar header
        header_label = ttk.Label(self.sidebar, text="Finance",
                                font=get_scaled_font("Segoe UI", FontSizes.XLARGE, "bold"),
                                foreground="#a8dadc",
                                justify='center')
        header_label.pack(pady=(frame_padding, frame_padding))

        # Section buttons
        self.section_buttons = {}
        self.sections = ["Home", "Savings", "Loans", "Investments", "Profile", "Forecast", "Taxes", "Data", "Settings"]

        section_icons = {
            "Home": "🏠",
            "Savings": "🏦",
            "Loans": "💳",
            "Investments": "💹",
            "Profile": "👤",
            "Forecast": "📈",
            "Taxes": "💰",
            "Data": "📊",
            "Settings": "⚙️"
        }

        for section in self.sections:
            icon = section_icons.get(section, "")
            btn = tb.Button(
                self.sidebar,
                text=f"{icon} {section}",
                command=lambda s=section: self._select_section(s),
                bootstyle="secondary",
                width=btn_width
            )
            btn.pack(fill='x', pady=5, padx=4)
            self.section_buttons[section] = btn

        # Separator before bottom buttons
        ttk.Separator(self.sidebar, orient='horizontal').pack(fill='x', pady=get_scaled_dimension(15))

        # Tutorial button at bottom
        tutorial_btn = tb.Button(
            self.sidebar,
            text="📖 Tutorial",
            command=self._show_tutorial,
            bootstyle="secondary",
            width=btn_width
        )
        tutorial_btn.pack(fill='x', pady=5, padx=4)

        # Right content area
        self.content_area = ttk.Frame(self.main_container)
        self.content_area.pack(side='left', fill='both', expand=True, padx=frame_padding, pady=frame_padding)

        # Create notebooks for each section
        self.section_notebooks = {}
        for section in self.sections:
            notebook = ttk.Notebook(self.content_area)
            self.section_notebooks[section] = notebook

    def _initialize_tabs(self):
        """Initialize all tabs and add them to their respective section notebooks"""
        # Process pending animation frames queued by loading screen's background thread.
        # Safe to call update() here because loading screen disables Configure handlers
        # during building state.
        def yield_to_event_loop():
            try:
                self.root.update()
            except Exception:
                pass

        # Home section tabs
        home_notebook = self.section_notebooks["Home"]
        self.home_tab = HomeTab(home_notebook, self.data_manager, self.refresh_all_tabs,
                                tutorial_callback=self._show_tutorial,
                                skip_initial_refresh=self.skip_initial_refresh)
        yield_to_event_loop()
        self.budget_tab = BudgetTab(home_notebook, self.data_manager, self.refresh_all_tabs,
                                    skip_initial_refresh=self.skip_initial_refresh)
        yield_to_event_loop()
        self.spending_tab = SpendingTab(home_notebook, self.data_manager, self.refresh_all_tabs,
                                        skip_initial_refresh=self.skip_initial_refresh)
        yield_to_event_loop()
        self.subscriptions_tab = SubscriptionsTab(home_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()

        # Savings section tabs
        savings_notebook = self.section_notebooks["Savings"]
        self.savings_tab = SavingsTab(savings_notebook, self.data_manager, self.refresh_in_background,
                                      skip_initial_refresh=self.skip_initial_refresh)
        yield_to_event_loop()

        # Loans section tabs
        loans_notebook = self.section_notebooks["Loans"]
        self.loans_tab = LoansTab(loans_notebook, self.data_manager, self.refresh_in_background,
                                  skip_initial_refresh=self.skip_initial_refresh)
        yield_to_event_loop()

        # Investments section tabs
        investments_notebook = self.section_notebooks["Investments"]

        # Check if cache loading is disabled - if so, only show Manage Portfolios tab
        cache_disabled = self.data_manager.get_profile_value('disable_auto_load_cache', 'false').lower() == 'true'

        if not cache_disabled:
            self.stock_summary_tab = StockSummaryTab(investments_notebook, self.data_manager, self.refresh_in_background)
            yield_to_event_loop()
            self.stock_discovery_tab = StockDiscoveryTab(investments_notebook, self.data_manager, self.refresh_in_background)
            yield_to_event_loop()
            self.crypto_discovery_tab = CryptoDiscoveryTab(investments_notebook, self.data_manager, self.refresh_in_background)
            yield_to_event_loop()
            self.stock_holdings_tab = StockHoldingsTab(investments_notebook, self.data_manager, self.refresh_in_background)
            yield_to_event_loop()
        else:
            self.stock_summary_tab = None
            self.stock_discovery_tab = None
            self.crypto_discovery_tab = None
            self.stock_holdings_tab = None

        self.stock_management_tab = StockManagementTab(investments_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()

        # Connect summary tab to discovery tab for navigation
        if self.stock_summary_tab and self.stock_discovery_tab:
            self.stock_summary_tab.set_discovery_tab(self.stock_discovery_tab)

        # Forecast section tabs
        forecast_notebook = self.section_notebooks["Forecast"]
        self.forecast_tab = ForecastTab(forecast_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()

        # Taxes section tabs
        taxes_notebook = self.section_notebooks["Taxes"]
        self.taxes_tab = TaxesTab(taxes_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()
        self.cost_of_living_tab = CostOfLivingTab(taxes_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()

        # Data Management section tabs
        data_notebook = self.section_notebooks["Data"]
        self.input_tab = InputTab(data_notebook, self.data_manager, self.refresh_in_background,
                                  self.refresh_tabs_except_input)
        yield_to_event_loop()
        self.import_tab = ImportTab(data_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()
        self.portfolio_data_tab = PortfolioDataTab(data_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()

        # Profile section tabs
        profile_notebook = self.section_notebooks["Profile"]
        self.profile_tab = ProfileTab(profile_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()
        self.categories_tab = CategoriesTab(profile_notebook, self.data_manager, self.refresh_in_background)
        yield_to_event_loop()

        # Settings section tabs (separate from Profile)
        settings_notebook = self.section_notebooks["Settings"]
        self.settings_tab = SettingsTab(settings_notebook, self.data_manager, self.refresh_in_background, dashboard=self)
        yield_to_event_loop()

        # Process due subscriptions on startup
        self._process_startup_subscriptions()

        # Filter out None tabs (some may be disabled by settings)
        self.allTabs = [tab for tab in [
            self.home_tab, self.budget_tab, self.spending_tab, self.subscriptions_tab,
            self.savings_tab, self.loans_tab,
            self.stock_summary_tab, self.stock_discovery_tab, self.stock_holdings_tab, self.stock_management_tab,
            self.crypto_discovery_tab,
            self.profile_tab, self.categories_tab, self.forecast_tab, self.taxes_tab,
            self.input_tab, self.import_tab, self.portfolio_data_tab, self.settings_tab
        ] if tab is not None]

        # Bind tab change events to trigger lazy initialization for investment tabs
        investments_notebook = self.section_notebooks["Investments"]
        investments_notebook.bind("<<NotebookTabChanged>>", self._on_investment_tab_changed)

    def _process_startup_subscriptions(self):
        """Generate any due subscription transactions on startup"""
        try:
            generated = self.data_manager.process_all_due_subscriptions()
            if generated:
                self.logger.info(f"Generated {len(generated)} subscription transactions on startup")
        except Exception as e:
            self.logger.error(f"Error processing subscriptions on startup: {e}")

    def _on_investment_tab_changed(self, event):
        """Handle investment tab selection to trigger lazy initialization"""
        try:
            notebook = event.widget
            selected_tab = notebook.select()
            if not selected_tab:
                return

            # Map frame to tab object and call update_display
            tab_mapping = {
                getattr(self.stock_summary_tab, 'frame', None): self.stock_summary_tab,
                getattr(self.stock_discovery_tab, 'frame', None): self.stock_discovery_tab,
                getattr(self.crypto_discovery_tab, 'frame', None): self.crypto_discovery_tab,
                getattr(self.stock_holdings_tab, 'frame', None): self.stock_holdings_tab,
                getattr(self.stock_management_tab, 'frame', None): self.stock_management_tab,
                getattr(self.portfolio_data_tab, 'frame', None): self.portfolio_data_tab,
            }

            # Get the tab object for the selected frame
            for frame, tab in tab_mapping.items():
                if frame and tab and str(frame) == selected_tab:
                    if hasattr(tab, 'update_display'):
                        tab.update_display()
                    break
        except Exception as e:
            self.logger.debug(f"Tab change handler error: {e}")

    def _select_section(self, section: str):
        """Switch to a different section"""
        # Hide all notebooks
        for notebook in self.section_notebooks.values():
            notebook.pack_forget()

        # Show selected notebook
        self.section_notebooks[section].pack(fill='both', expand=True)

        # Update button styles - selected button gets primary color, others get secondary
        for name, btn in self.section_buttons.items():
            if name == section:
                btn.configure(bootstyle="info")
            else:
                btn.configure(bootstyle="secondary")

        # Store current section
        self.current_section = section

    def _show_tutorial(self):
        """Show the tutorial on demand."""
        show_tutorial(self.root, self.section_notebooks["Home"], self.data_manager, dashboard=self)

    def _show_settings_menu(self):
        """Show settings popup menu"""
        menu = tk.Menu(self.root, tearoff=0)

        # Fullscreen toggle option
        if self._is_fullscreen:
            menu.add_command(label="Exit Fullscreen (F11/Esc)", command=self._exit_fullscreen)
        else:
            menu.add_command(label="Enter Fullscreen (F11)", command=lambda: self._toggle_fullscreen(None))

        # Position menu near the settings button
        try:
            x = self.settings_btn.winfo_rootx()
            y = self.settings_btn.winfo_rooty() + self.settings_btn.winfo_height()
            menu.tk_popup(x, y)
        except Exception:
            pass
        finally:
            menu.grab_release()

    def _apply_settings(self):
        """Load and apply settings from database"""
        try:
            # Apply offline mode setting (disables stock and crypto API queries)
            offline_mode = self.data_manager.get_profile_value('offline_mode', 'false')
            is_offline = offline_mode.lower() == 'true'
            set_api_queries_disabled(is_offline)
            set_crypto_api_disabled(is_offline)

            # Apply fullscreen on start setting
            fullscreen_start = self.data_manager.get_profile_value('fullscreen_on_start', 'false')
            if fullscreen_start.lower() == 'true':
                self.root.after(100, self._enter_fullscreen)

        except Exception as e:
            self.logger.error(f"Error applying settings: {e}")

    def _toggle_fullscreen(self, event=None):
        """Toggle fullscreen mode"""
        if self._is_fullscreen:
            self._exit_fullscreen(event)
        else:
            self._enter_fullscreen()
        return "break"

    def _enter_fullscreen(self):
        """Enter fullscreen mode"""
        if not self._is_fullscreen:
            # Save current geometry for restoration
            self._windowed_geometry = self.root.geometry()
            self._is_fullscreen = True
            self.root.attributes('-fullscreen', True)
            self.logger.debug("Entered fullscreen mode")

    def _exit_fullscreen(self, event=None):
        """Exit fullscreen mode"""
        if self._is_fullscreen:
            self._is_fullscreen = False
            self.root.attributes('-fullscreen', False)
            # Restore previous window geometry
            if self._windowed_geometry:
                self.root.geometry(self._windowed_geometry)
            self.logger.debug("Exited fullscreen mode")
        return "break"

    def _update_tab_titles_with_name(self):
        """Update tab titles to include the user's name from profile"""
        try:
            profile = self.data_manager.get_user_profile()
            name = profile.get('name', '').strip() if profile else ''

            # Define tab titles - use possessive form if name exists
            if name:
                prefix = f"{name}'s "
            else:
                prefix = ""

            # Update Home section tabs
            home_notebook = self.section_notebooks["Home"]
            tab_titles = {
                self.home_tab.frame: f"{prefix}Home" if prefix else "Home",
                self.budget_tab.frame: f"{prefix}Budget" if prefix else "Budget",
                self.spending_tab.frame: f"{prefix}Spending" if prefix else "Spending",
            }

            for tab_frame, title in tab_titles.items():
                try:
                    home_notebook.tab(tab_frame, text=title)
                except Exception:
                    pass

            # Update Savings section
            savings_notebook = self.section_notebooks["Savings"]
            try:
                savings_notebook.tab(self.savings_tab.frame, text=f"{prefix}Savings & Assets" if prefix else "Savings & Assets")
            except Exception:
                pass

            # Update Loans section
            loans_notebook = self.section_notebooks["Loans"]
            try:
                loans_notebook.tab(self.loans_tab.frame, text=f"{prefix}Loans & Debt" if prefix else "Loans & Debt")
            except Exception:
                pass

            # Update Forecast section
            forecast_notebook = self.section_notebooks["Forecast"]
            try:
                forecast_notebook.tab(self.forecast_tab.frame, text=f"{prefix}Forecast" if prefix else "Forecast")
            except Exception:
                pass

            # Update Taxes section
            taxes_notebook = self.section_notebooks["Taxes"]
            try:
                taxes_notebook.tab(self.taxes_tab.frame, text=f"{prefix}Taxes" if prefix else "Taxes")
                taxes_notebook.tab(self.cost_of_living_tab.frame, text="Cost of Living")
            except Exception:
                pass

            # Profile section
            profile_notebook = self.section_notebooks["Profile"]
            try:
                profile_notebook.tab(self.profile_tab.frame, text="Your Profile")
                profile_notebook.tab(self.categories_tab.frame, text="Categories")
            except Exception:
                pass

            # Data section
            data_notebook = self.section_notebooks["Data"]
            try:
                data_notebook.tab(self.input_tab.frame, text="Manage Transactions")
                data_notebook.tab(self.import_tab.frame, text="Import Transactions")
            except Exception:
                pass

        except Exception as e:
            self.logger.error(f"Error updating tab titles: {e}")

    def refresh_in_background(self):
        """Run refresh callback in a background thread to avoid interrupting user entry"""
        thread = threading.Thread(target=self.refresh_all_tabs, daemon=True)
        thread.start()

    def refresh_tabs_except_input(self):
        """Refresh all tabs except input_tab (used when editing transactions to avoid losing selection)"""
        thread = threading.Thread(target=self._refresh_all_except_input, daemon=True)
        thread.start()

    def _refresh_all_except_input(self):
        """Refresh all tabs except input_tab"""
        self.logger.debug("Entered")
        self._update_tab_titles_with_name()

        # try:
        #     self.timeline_tab._update_timeline()
        # except Exception as e:
        #     self.logger.error(f"Error refreshing timeline_tab: {e}")

        try:
            self.budget_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing budget_tab: {e}")

        try:
            self.spending_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing spending_tab: {e}")

        try:
            self.home_tab.update_dashboard()
        except Exception as e:
            self.logger.error(f"Error refreshing home_tab: {e}")

        try:
            self.savings_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing savings_tab: {e}")

        try:
            self.loans_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing loans_tab: {e}")

        try:
            self.stock_discovery_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_discovery_tab: {e}")

        try:
            self.stock_holdings_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_holdings_tab: {e}")

        try:
            self.stock_management_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_management_tab: {e}")

        try:
            if self.stock_summary_tab:
                self.stock_summary_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_summary_tab: {e}")

        try:
            self.forecast_tab.refresh_data()
        except Exception as e:
            self.logger.error(f"Error refreshing forecast_tab: {e}")

        try:
            self.taxes_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing taxes_tab: {e}")

        try:
            self.cost_of_living_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing cost_of_living_tab: {e}")

        try:
            self.profile_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing profile_tab: {e}")

        try:
            self.categories_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing categories_tab: {e}")

    def refresh_all_tabs(self, cache_only=False):
        """Refresh all tabs with updated data.

        Args:
            cache_only: If True, stock tabs will only use cached data (no API calls)
        """
        self.logger.debug(f"Entered, cache_only={cache_only}")

        # Store cache_only flag for stock tabs to check
        self._cache_only_mode = cache_only

        # Update tab titles with user's name
        self._update_tab_titles_with_name()

        # Helper to yield to event loop (keeps loading screen animations running)
        def _yield():
            try:
                self.root.update()
            except Exception:
                pass

        # Refresh each tab individually to prevent one failure from stopping others
        # Call _yield() between tabs to keep loading screen animations smooth
        try:
            self.input_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing input_tab: {e}")
        _yield()

        try:
            self.budget_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing budget_tab: {e}")
        _yield()

        try:
            self.spending_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing spending_tab: {e}")
        _yield()

        try:
            self.home_tab.update_dashboard()
        except Exception as e:
            self.logger.error(f"Error refreshing home_tab: {e}")
        _yield()

        try:
            self.savings_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing savings_tab: {e}")
        _yield()

        try:
            self.loans_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing loans_tab: {e}")
        _yield()

        try:
            self.stock_discovery_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_discovery_tab: {e}")
        _yield()

        try:
            self.stock_holdings_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_holdings_tab: {e}")
        _yield()

        try:
            self.stock_management_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_management_tab: {e}")
        _yield()

        try:
            if self.stock_summary_tab:
                self.stock_summary_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing stock_summary_tab: {e}")
        _yield()

        try:
            self.forecast_tab.refresh_data()
        except Exception as e:
            self.logger.error(f"Error refreshing forecast_tab: {e}")
        _yield()

        try:
            self.taxes_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing taxes_tab: {e}")
        _yield()

        try:
            self.cost_of_living_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing cost_of_living_tab: {e}")
        _yield()

        try:
            self.profile_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing profile_tab: {e}")
        _yield()

        try:
            self.categories_tab.update_display()
        except Exception as e:
            self.logger.error(f"Error refreshing categories_tab: {e}")

        # Clear cache_only flag after refresh completes
        self._cache_only_mode = False

    def refresh_all_tabs_async(self, cache_only=False, on_complete=None):
        """Refresh all tabs asynchronously using after() chaining.

        This allows the event loop to process other events (like animations)
        between each tab refresh, keeping the UI responsive.

        Args:
            cache_only: If True, stock tabs will only use cached data (no API calls)
            on_complete: Optional callback to call when all tabs are refreshed
        """
        self.logger.debug(f"Entered async refresh, cache_only={cache_only}")

        # Store cache_only flag for stock tabs to check
        self._cache_only_mode = cache_only

        # Enable deferred mode for stock discovery tab to avoid blocking loading screen
        # The heavy stock list population will run after loading is complete
        if self.stock_discovery_tab and hasattr(self.stock_discovery_tab, 'set_deferred_mode'):
            self.stock_discovery_tab.set_deferred_mode(True)

        # Update tab titles with user's name
        self._update_tab_titles_with_name()

        # List of (tab, method_name) tuples to refresh
        tabs_to_refresh = [
            (self.input_tab, 'update_display'),
            (self.budget_tab, 'update_display'),
            (self.spending_tab, 'update_display'),
            (self.home_tab, 'update_dashboard'),
            (self.savings_tab, 'update_display'),
            (self.loans_tab, 'update_display'),
            (self.stock_discovery_tab, 'update_display'),
            (self.stock_holdings_tab, 'update_display'),
            (self.stock_management_tab, 'update_display'),
            (self.stock_summary_tab, 'update_display'),
            (self.forecast_tab, 'refresh_data'),
            (self.taxes_tab, 'update_display'),
            (self.cost_of_living_tab, 'update_display'),
            (self.profile_tab, 'update_display'),
            (self.categories_tab, 'update_display'),
        ]

        # Filter out None tabs
        tabs_to_refresh = [(tab, method) for tab, method in tabs_to_refresh if tab is not None]

        def refresh_next(index):
            """Refresh the next tab in the list, then schedule the next one."""
            if index >= len(tabs_to_refresh):
                # All done - disable deferred mode and run deferred work
                self._cache_only_mode = False
                if self.stock_discovery_tab and hasattr(self.stock_discovery_tab, 'set_deferred_mode'):
                    self.stock_discovery_tab.set_deferred_mode(False)
                    # Run deferred population in background after loading screen closes
                    if hasattr(self.stock_discovery_tab, 'run_deferred_population'):
                        self.root.after(100, self.stock_discovery_tab.run_deferred_population)
                if on_complete:
                    on_complete()
                return

            tab, method_name = tabs_to_refresh[index]
            try:
                method = getattr(tab, method_name, None)
                if method:
                    method()
            except Exception as e:
                self.logger.error(f"Error refreshing {tab.__class__.__name__}: {e}")

            # Process all pending events (including loading screen animations)
            # This forces animation frames to render between each tab refresh
            try:
                self.root.update()
            except Exception:
                pass

            # Schedule next tab with minimal delay since update() already processed events
            self.root.after(1, lambda: refresh_next(index + 1))

        # Start the chain
        self.root.after(0, lambda: refresh_next(0))

