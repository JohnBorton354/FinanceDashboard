# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec file for Finance Dashboard

import sys
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Get the directory containing this spec file - MUST be before hidden_imports
SPEC_DIR = os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else os.getcwd()
SRC_PATH = os.path.join(SPEC_DIR, 'src')

# Add src to sys.path BEFORE defining hidden_imports so PyInstaller can find local modules
sys.path.insert(0, SRC_PATH)

# Collect data files for ttkbootstrap themes
ttkbootstrap_datas = collect_data_files('ttkbootstrap')

# Collect all submodules for packages that need them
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
    'patsy',  # Required by statsmodels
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

# Collect all .py files from src directory (excluding __pycache__)
import glob
src_py_files = []
for py_file in glob.glob(os.path.join(SRC_PATH, '*.py')):
    src_py_files.append((py_file, '.'))

# Collect tabs package
tabs_files = []
for root, dirs, files in os.walk(os.path.join(SRC_PATH, 'tabs')):
    # Skip __pycache__ directories
    dirs[:] = [d for d in dirs if d != '__pycache__']
    for f in files:
        if f.endswith('.py'):
            full_path = os.path.join(root, f)
            rel_path = os.path.relpath(root, SRC_PATH)
            tabs_files.append((full_path, rel_path))

a = Analysis(
    ['src\\finance_dashboard_main.py'],
    pathex=[SRC_PATH, SPEC_DIR],
    binaries=[],
    datas=[
        ('dashImage.ico', '.'),
        ('src\\dashImage.ico', '.'),
    ] + ttkbootstrap_datas + src_py_files + tabs_files,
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
    a.binaries,
    a.datas,
    [],
    name='FinanceDashboard',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # Set to True temporarily for debugging; change to False for release
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='dashImage.ico',  # Application icon
)
