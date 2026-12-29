# -*- coding: utf-8 -*-
"""Robi zrzuty okna AC Mirror (Windows) w 4 językach do docs/screenshots.

Uruchomienie z głównego folderu projektu:  python tools\\zrzuty_ekranu.py
Program działa na danych pokazowych: nie czyta ani nie zapisuje Twoich urządzeń, tokenu ani adresów IP.
Nie zasłaniaj okna, dopóki skrypt nie skończy (ok. 15 sekund).
"""
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"
LANGS = ("pl", "en", "ru", "zh")


def window_box(root):
    if sys.platform != "win32":
        x, y = root.winfo_rootx(), root.winfo_rooty()
        return x, y, x + root.winfo_width(), y + root.winfo_height()
    import ctypes
    from ctypes import wintypes
    rect = wintypes.RECT()
    hwnd = ctypes.windll.user32.GetAncestor(wintypes.HWND(root.winfo_id()), 2)
    ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 9, ctypes.byref(rect), ctypes.sizeof(rect))
    return rect.left, rect.top, rect.right, rect.bottom


def shoot(lang):
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    sys.path[:0] = [str(ROOT), str(ROOT / "desktop")]
    import ac_mirror_app as app
    from PIL import ImageGrab
    import tkinter as tk

    tmp = Path(tempfile.mkdtemp())
    app.CFG_FILE, app.DEVICES_FILE = tmp / "cfg.json", tmp / "devices.json"
    app.SERVER_CFG, app.TUNNEL_URL_FILE = tmp / "server.json", tmp / "tunnel.txt"
    demo = [
        {"name": "Android 24/7", "device_type": "android", "ip": "192.0.2.20", "port": "8766", "mode": "auto", "token": "demo"},
        {"name": "PC", "device_type": "windows", "ip": "192.0.2.10", "port": "8766", "mode": "lan", "token": "demo"},
    ]
    app.load_devices = lambda: [dict(d) for d in demo]
    app.load_cfg = lambda: dict(app.DEFAULTS, lang=lang, token="acm-demo-demo-demo")
    app.save_cfg = app.save_devices = lambda *_a, **_k: True
    app.probe_host = lambda *_a, **_k: None
    app.P.detect_ips = lambda *_a, **_k: ["192.0.2.10"]
    app.P.detect_tailscale_ip = lambda *_a, **_k: ""
    socket.gethostname = lambda: "PC"

    class NoTray:
        def __init__(self, *_a, **_k):
            pass

        def start(self):
            return False

    app.ac_mirror_tray.TrayIcon = NoTray
    app.i18n.set_lang(lang)
    root = tk.Tk()
    ui = app.ACMirrorApp(root)
    root.geometry("+40+30")
    root.attributes("-topmost", True)

    def grab(index, name, then):
        ui.nb.select(index)
        root.update()

        def save():
            ImageGrab.grab(window_box(root)).save(OUT / f"windows_{name}_{lang}.png")
            then()

        root.after(900, save)

    root.after(900, lambda: grab(0, "urzadzenia", lambda: grab(1, "host", root.destroy)))
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in LANGS:
        shoot(sys.argv[1])
    else:
        OUT.mkdir(parents=True, exist_ok=True)
        for code in LANGS:
            subprocess.run([sys.executable, str(Path(__file__).resolve()), code], check=True)
        print("Gotowe:", OUT)
