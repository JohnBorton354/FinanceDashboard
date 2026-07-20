# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec file for Finance Dashboard - macOS
# Build command: pyinstaller FinanceDashboard_macos.spec

import sys
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Collect data files for ttkbootstrap themes
ttkbootstrap_datas = collect_data_files('ttkbootstrap')

# Hidden imports for all required modules
hidden_imports = [
    # ttkbootstrap
    'ttkbootstrap',
    'ttkbootstrap.themes',
    'ttkbootstrap.widgets',
    'ttkbootstrap.style',
    'ttkbootstrap.constants',
    'ttkbootstrap.localization',
    # matplotlib backends
    'matplotlib',
    'matplotlib.backends.backend_tkagg',
    'matplotlib.figure',
    'matplotlib.pyplot',
    # pandas and numpy
    'pandas',
    'pandas._libs',
    'numpy',
    # Other dependencies
    'PIL',
    'PIL._tkinter_finder',
    'seaborn',
    'dateutil',
    'openpyxl',
    'xlsxwriter',
    'yfinance',
    'requests',
    # Statistical analysis
    'statsmodels',
    'statsmodels.nonparametric',
    'statsmodels.nonparametric.smoothers_lowess',
    'patsy',
    # Core project modules
    'dashboard',
    'data_manager',
    'loading_screen',
    'stock_cache',
    'crypto_cache',
    'scaling',
    'init_file',
    'tutorial',
    'constants',
    'utils',
    'Logger',
    # Tabs package
    'tabs',
    'tabs.home',
    'tabs.home.home_tab',
    'tabs.home.budget_tab',
    'tabs.home.spending_tab',
    'tabs.savings',
    'tabs.savings.savings_tab',
    'tabs.loans',
    'tabs.loans.loans_tab',
    'tabs.investments',
    'tabs.investments.stock_summary_tab',
    'tabs.investments.stock_discovery_tab',
    'tabs.investments.stock_holdings_tab',
    'tabs.investments.stock_management_tab',
    'tabs.investments.crypto_discovery_tab',
    'tabs.investments.portfolio_data_tab',
    'tabs.profile',
    'tabs.profile.profile_tab',
    'tabs.profile.categories_tab',
    'tabs.profile.settings_tab',
    'tabs.forecast',
    'tabs.forecast.forecast_tab',
    'tabs.taxes',
    'tabs.taxes.taxes_tab',
    'tabs.data',
    'tabs.data.input_tab',
    'tabs.data.import_tab',
]

# Get the directory containing this spec file
SPEC_DIR = os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else os.getcwd()
SRC_PATH = os.path.join(SPEC_DIR, 'src')

# Add src to sys.path so PyInstaller can find the modules
sys.path.insert(0, SRC_PATH)

# Determine icon file - use .icns for macOS if available, otherwise use .ico
icon_file = None
if os.path.exists(os.path.join(SPEC_DIR, 'dashImage.icns')):
    icon_file = 'dashImage.icns'
elif os.path.exists(os.path.join(SPEC_DIR, 'dashImage.ico')):
    icon_file = 'dashImage.ico'

a = Analysis(
    [os.path.join('src', 'finance_dashboard_main.py')],
    pathex=[SRC_PATH, SPEC_DIR],
    binaries=[],
    datas=[
        ('dashImage.ico', '.'),
        ('src/dashImage.ico', '.'),
    ] + ttkbootstrap_datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'pytest',
        'black',
        'flake8',
        'test_enhanced_data_manager',
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='FinanceDashboard',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=True,  # Important for macOS to handle file drops
    target_arch=None,  # Build for native architecture
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_file,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='FinanceDashboard',
)

# Create macOS .app bundle
app = BUNDLE(
    coll,
    name='FinanceDashboard.app',
    icon=icon_file,
    bundle_identifier='com.financedashboard.app',
    info_plist={
        'CFBundleName': 'Finance Dashboard',
        'CFBundleDisplayName': 'Finance Dashboard',
        'CFBundleVersion': '1.0.0',
        'CFBundleShortVersionString': '1.0.0',
        'NSHighResolutionCapable': True,
        'NSRequiresAquaSystemAppearance': False,  # Support dark mode
        'LSMinimumSystemVersion': '10.13.0',
    },
)
