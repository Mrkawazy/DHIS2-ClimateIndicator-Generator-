from pathlib import Path

project_root = Path.cwd()
datas = [
    (str(project_root / 'settings.json'), '.'),
    (str(project_root / 'config' / 'indicators.json'), 'config'),
    (str(project_root / 'config' / 'metadata_templates.yaml'), 'config'),
]

hiddenimports = [
    'pandas',
    'numpy',
    'PySide6',
    'sympy',
    'networkx',
    'openpyxl',
    'yaml',
]

a = Analysis(
    ['src/dhis2_climate_indicator_manager/__main__.py'],
    pathex=[str(project_root / 'src')],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='DHIS2 Climate Indicator Manager',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)
