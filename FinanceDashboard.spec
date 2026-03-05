# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec file for Finance Dashboard

import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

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
    # Project modules
    'dashboard',
    'data_manager',
    'input_tab',
    'import_tab',
    'home_tab',
    'analysis_tab',
    'timeline_tab',
    'visualization_tab',
    'asset_tab',
    'budget_tab',
    'forecast_tab',
    'profile_tab',
    'constants',
    'utils',
    'Logger',
]

import os

# Get the directory containing this spec file
SPEC_DIR = os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else os.getcwd()
SRC_PATH = os.path.join(SPEC_DIR, 'src')

# Add src to sys.path so PyInstaller can find the modules
sys.path.insert(0, SRC_PATH)

a = Analysis(
    ['src\\finance_dashboard_main.py'],
    pathex=[SRC_PATH, SPEC_DIR],
    binaries=[],
    datas=[
        ('dashImage.ico', '.'),
        ('src\\dashImage.ico', '.'),
        # Include all source Python modules in the bundle root
        ('src\\dashboard.py', '.'),
        ('src\\data_manager.py', '.'),
        ('src\\input_tab.py', '.'),
        ('src\\import_tab.py', '.'),
        ('src\\home_tab.py', '.'),
        ('src\\analysis_tab.py', '.'),
        ('src\\timeline_tab.py', '.'),
        ('src\\visualization_tab.py', '.'),
        ('src\\asset_tab.py', '.'),
        ('src\\budget_tab.py', '.'),
        ('src\\forecast_tab.py', '.'),
        ('src\\profile_tab.py', '.'),
        ('src\\constants.py', '.'),
        ('src\\utils.py', '.'),
        ('src\\Logger.py', '.'),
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
