# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Maktaba Jibreel Data Extract desktop app.

Build (from this folder):
    python -m PyInstaller --noconfirm --clean MaktabaJibreelExtract.spec

or simply run build_exe.ps1, which writes the single-file executable to
<repository>/dist/MaktabaJibreelExtract.exe
"""

import os

APP_SCRIPT = 'bismillah Extract all maktaba jibreel data into Folder file.py'
ICON = os.path.join('assets', 'maktaba_jibreel.ico')

a = Analysis(
    [APP_SCRIPT],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'mj_export_core',
        'extract_mjbz_json',
        # Optional exporters use __import__(), so PyInstaller must be told about them
        'openpyxl',
        'openpyxl.cell._writer',
        'et_xmlfile',
        'yaml',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'pydoc',
        'pip',
        'setuptools',
        'wheel',
        'numpy',
        'lxml',
        'PIL',
        'psutil',
        'pandas',
        'matplotlib',
        'scipy',
        'IPython',
        'PySide6.QtQml',
        'PySide6.QtQuick',
        'PySide6.QtQuickWidgets',
        'PySide6.QtWebEngineCore',
        'PySide6.QtWebEngineWidgets',
        'PySide6.Qt3DCore',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='MaktabaJibreelExtract',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON if os.path.isfile(ICON) else None,
)
