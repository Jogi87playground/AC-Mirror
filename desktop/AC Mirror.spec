# -*- mode: python ; coding: utf-8 -*-
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, '..'))

a = Analysis(
    ['ac_mirror_app.py'],
    pathex=[SPECPATH, ROOT],
    binaries=[],
    datas=[(os.path.join(SPECPATH, 'ac_mirror.ico'), '.')],
    hiddenimports=[
        'ac_mirror_tray', 'ac_mirror_viewer', 'i18n', 'webbrowser',
        'server', 'server.ac_mirror_host', 'server.screen_capture',
        'server.lan_beacon', 'server.pairing', 'server.cloudflared_bridge',
        'segno', 'segno.encoder', 'segno.consts',
        'PIL', 'PIL.Image', 'PIL.ImageTk', 'PIL.ImageGrab',
        'ctypes', 'ctypes.wintypes', 'hmac', 'secrets', 'winreg',
        'http.server', 'socketserver', 'urllib.request', 'urllib.parse',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['numpy', 'pandas', 'matplotlib', 'cv2', 'scipy', 'PyQt5', 'PySide6', 'pytest'],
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
    name='AC Mirror',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    icon=[os.path.join(SPECPATH, 'ac_mirror.ico')],
)
