# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['src\\finance_dashboard_main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=['finance_dashboard_main','analysis_tab','constants','dashboard','data_manager','import_tab','init_file','input_tab','utils','visualization_tab'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='finance_dashboard_main',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['dashImage.ico'],
)
