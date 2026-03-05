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
        # Include all source Python modules in the bundle root
        ('src/dashboard.py', '.'),
        ('src/data_manager.py', '.'),
        ('src/input_tab.py', '.'),
        ('src/import_tab.py', '.'),
        ('src/home_tab.py', '.'),
        ('src/analysis_tab.py', '.'),
        ('src/timeline_tab.py', '.'),
        ('src/visualization_tab.py', '.'),
        ('src/asset_tab.py', '.'),
        ('src/budget_tab.py', '.'),
        ('src/forecast_tab.py', '.'),
        ('src/profile_tab.py', '.'),
        ('src/constants.py', '.'),
        ('src/utils.py', '.'),
        ('src/Logger.py', '.'),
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
