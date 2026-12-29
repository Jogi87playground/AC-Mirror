#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AC Mirror — dwukierunkowy pulpit zdalny i lustro ekranu (Windows <-> Android <-> Tablet).

Tryby:
  python ac_mirror_app.py              -> GUI (Host PC + Podglad telefonow/innych PC + Kod QR)
  python ac_mirror_app.py --minimized  -> start w zasobniku i automatyczny start Hosta
  python ac_mirror_app.py --worker X   -> proces potomny (host|beacon|tunnel)
"""
import argparse
import importlib
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

APP_TITLE = "AC Mirror — Dwukierunkowy Pulpit Zdalny"
FROZEN = bool(getattr(sys, "frozen", False))
IS_WIN = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000 if IS_WIN else 0

DEFAULT_PORT = 8766
BEACON_PORT = 9877
RUN_KEY = "ACMirrorDesktop"
SHORTCUT_NAME = "AC Mirror.lnk"

# (ikona, etykieta PL -> tlumaczona przez tr(), URL)
SUPPORT_LINKS = (
    ("🌐", "Strona WWW", "https://aquariuscodex.com"),
    ("🎵", "TikTok", "https://www.tiktok.com/@jogin87"),
    ("📘", "Facebook", "https://www.facebook.com/profile.php?id=100024754463985"),
    ("☕", "Wsparcie (Ko-fi)", "https://ko-fi.com/jogin87"),
)


def _app_dir() -> Path:
    if FROZEN:
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _find_project_root() -> Path:
    for start in (_app_dir(), Path.cwd()):
        base = start.resolve()
        for _ in range(6):
            if (base / "server" / "ac_mirror_host.py").exists():
                return base
            if base.parent == base:
                break
            base = base.parent
    d = _app_dir()
    return (d.parent if d.name in ("desktop", "dist") else d).resolve()


APP_DIR = _app_dir()
PROJECT_ROOT = _find_project_root()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "desktop") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "desktop"))

SERVER_DIR = PROJECT_ROOT / "server"
LOGS_DIR = PROJECT_ROOT / "logs"
DATA_DIR = APP_DIR if FROZEN else PROJECT_ROOT / "desktop"
CFG_FILE = DATA_DIR / "mirror_app_config.json"
DEVICES_FILE = DATA_DIR / "mirror_devices.json"
SERVER_CFG = SERVER_DIR / "mirror_config.json"
TUNNEL_URL_FILE = LOGS_DIR / "tunnel_url.txt"

import i18n  # noqa: E402
from i18n import tr  # noqa: E402
import ac_mirror_tray  # noqa: E402
from server import pairing as P  # noqa: E402
from server import lan_beacon as LB  # noqa: E402

DEFAULTS = {
    "bind_ip": "0.0.0.0",
    "port": DEFAULT_PORT,
    "token": "",
    "beacon": True,
    "tunnel": False,
    "tunnel_url": "",
    "autostart": False,
    "start_minimized": False,
    "lang": "",  # "" = automatyczne wykrycie z jezyka Windows
}


def apply_lang_from_cfg(cfg=None) -> str:
    """Ustawia jezyk interfejsu z konfiguracji (pusty = auto-detekcja)."""
    cfg = cfg if cfg is not None else load_cfg()
    code = str(cfg.get("lang") or "").strip().lower()
    if code not in i18n.LANGS:
        code = i18n.detect_default_lang()
    i18n.set_lang(code)
    return code


def load_cfg():
    cfg = dict(DEFAULTS)
    try:
        if CFG_FILE.exists():
            data = json.loads(CFG_FILE.read_text("utf-8"))
            if isinstance(data, dict):
                for k, v in DEFAULTS.items():
                    cfg[k] = data.get(k, v)
    except Exception:
        pass
    try:
        cfg["port"] = int(cfg.get("port") or DEFAULT_PORT)
    except Exception:
        cfg["port"] = DEFAULT_PORT
    return cfg


def save_cfg(cfg):
    try:
        CFG_FILE.parent.mkdir(parents=True, exist_ok=True)
        CFG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), "utf-8")
        return True
    except Exception:
        return False


def load_devices() -> list[dict]:
    try:
        if DEVICES_FILE.exists():
            data = json.loads(DEVICES_FILE.read_text("utf-8"))
            if isinstance(data, list):
                return [d for d in data if isinstance(d, dict)]
    except Exception:
        pass
    return []


def save_devices(devs: list[dict]):
    try:
        DEVICES_FILE.parent.mkdir(parents=True, exist_ok=True)
        DEVICES_FILE.write_text(json.dumps(devs, indent=2, ensure_ascii=False), "utf-8")
        return True
    except Exception:
        return False


def read_server_token() -> str:
    try:
        if SERVER_CFG.exists():
            return str(json.loads(SERVER_CFG.read_text("utf-8")).get("token") or "").strip()
    except Exception:
        pass
    return ""


def write_server_token(token: str):
    try:
        SERVER_CFG.parent.mkdir(parents=True, exist_ok=True)
        data = {}
        if SERVER_CFG.exists():
            try:
                data = json.loads(SERVER_CFG.read_text("utf-8")) or {}
            except Exception:
                data = {}
        data["token"] = token
        data.setdefault("created", datetime.now().isoformat())
        SERVER_CFG.write_text(json.dumps(data, indent=2, ensure_ascii=False), "utf-8")
        return True
    except Exception:
        return False


def read_tunnel_url() -> str:
    try:
        if TUNNEL_URL_FILE.exists():
            return TUNNEL_URL_FILE.read_text("utf-8", "replace").strip()
    except Exception:
        pass
    return ""


def port_free(bind_ip: str, port: int) -> bool:
    host = "" if bind_ip in ("0.0.0.0", "") else bind_ip
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((host, int(port)))
        return True
    except OSError:
        return False
    finally:
        s.close()


def probe_host(port: int, token: str, bind_ip: str = "0.0.0.0", timeout: float = 1.5):
    hosts = []
    b = (bind_ip or "").strip()
    if b and b not in ("0.0.0.0", "*"):
        hosts.append(b)
    hosts.append("127.0.0.1")
    for h in hosts:
        url = f"http://{h}:{int(port)}/api/ping"
        req = urllib.request.Request(url, headers={"X-AC-Token": token} if token else {})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception:
            continue
    return None


def _worker_cmd(kind: str, extra: list[str]):
    if FROZEN:
        return [sys.executable, "--worker", kind] + extra
    return [sys.executable, str(Path(__file__).resolve()), "--worker", kind] + extra


def _child_env():
    env = os.environ.copy()
    env["AC_MIRROR_CONFIG_DIR"] = str(SERVER_DIR)
    env["AC_MIRROR_PROJECT_ROOT"] = str(PROJECT_ROOT)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    return env


def _kill_tree(pid: int):
    if IS_WIN:
        try:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)],
                           capture_output=True, timeout=15, creationflags=CREATE_NO_WINDOW)
            return
        except Exception:
            pass
    try:
        os.kill(pid, 9)
    except Exception:
        pass


def _exe_args():
    return "" if FROZEN else f'"{Path(__file__).resolve()}" '


def _icon_path() -> str:
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "ac_mirror.ico")
    candidates.append(APP_DIR / "ac_mirror.ico")
    candidates.append(PROJECT_ROOT / "desktop" / "ac_mirror.ico")
    for p in candidates:
        try:
            if p.is_file():
                return str(p)
        except Exception:
            pass
    return ""


def _apply_window_icon(win) -> None:
    if not IS_WIN:
        return
    ico = _icon_path()
    if ico:
        try:
            win.iconbitmap(default=ico)
        except Exception:
            try:
                win.iconbitmap(ico)
            except Exception:
                pass


def autostart_cmd():
    return f'"{sys.executable}" {_exe_args()}--minimized'


def autostart_enabled() -> bool:
    if not IS_WIN:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            val, _ = winreg.QueryValueEx(k, RUN_KEY)
            return bool(val)
    except Exception:
        return False


def set_autostart(on: bool):
    if not IS_WIN:
        return False, tr("Autostart działa tylko na Windows.")
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run",
                            0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, RUN_KEY, 0, winreg.REG_SZ, autostart_cmd())
            else:
                try:
                    winreg.DeleteValue(k, RUN_KEY)
                except FileNotFoundError:
                    pass
        return True, tr("Autostart włączony.") if on else tr("Autostart wyłączony.")
    except Exception as e:
        return False, tr("Błąd autostartu: {e}", e=e)


def create_start_menu_shortcut():
    if not IS_WIN:
        return False, tr("Dostępne tylko na Windows.")
    lnk = Path(os.environ.get("APPDATA", str(Path.home()))) / r"Microsoft\Windows\Start Menu\Programs" / SHORTCUT_NAME
    ico = _icon_path()
    icon_loc = f"{sys.executable},0" if FROZEN else ico
    lines = [
        "$w = New-Object -ComObject WScript.Shell",
        f"$s = $w.CreateShortcut('{str(lnk).replace(chr(39), chr(39)*2)}')",
        f"$s.TargetPath = '{sys.executable.replace(chr(39), chr(39)*2)}'",
        f"$s.Arguments = '{_exe_args().replace(chr(39), chr(39)*2)}'",
        f"$s.WorkingDirectory = '{str(PROJECT_ROOT).replace(chr(39), chr(39)*2)}'",
        f"$s.Description = '{tr(APP_TITLE).replace(chr(39), chr(39)*2)}'",
    ]
    if icon_loc:
        lines.append(f"$s.IconLocation = '{icon_loc.replace(chr(39), chr(39)*2)}'")
    lines += [
        "$s.Save()",
        "Write-Output OK",
    ]
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "; ".join(lines)],
                           capture_output=True, text=True, timeout=30, creationflags=CREATE_NO_WINDOW)
        if "OK" in (r.stdout or ""):
            return True, tr("Utworzono skrót: {lnk}", lnk=lnk)
        return False, (r.stderr or tr("Nie udało się utworzyć skrótu")).strip()[:200]
    except Exception as e:
        return False, str(e)


def firewall_rule(port: int):
    try:
        subprocess.run(["netsh", "advfirewall", "firewall", "delete", "rule", "name=AC Mirror Host"],
                       capture_output=True, timeout=30, creationflags=CREATE_NO_WINDOW)
        r = subprocess.run(
            ["netsh", "advfirewall", "firewall", "add", "rule", "name=AC Mirror Host",
             "dir=in", "action=allow", "protocol=TCP", f"localport={int(port)}", "profile=any"],
            capture_output=True, text=True, timeout=30, creationflags=CREATE_NO_WINDOW,
        )
        out = ((r.stdout or "") + (r.stderr or "")).strip()
        return True, (out[:300] or "OK")
    except Exception as e:
        return False, str(e)


# ---------------------------------------------------------------- worker
def run_worker(kind: str, args):
    port = int(args.port or DEFAULT_PORT)
    if kind == "host":
        from server import ac_mirror_host
        sys.argv = ["ac_mirror_host", "--port", str(port), "--host", args.host_bind or "0.0.0.0"]
        ac_mirror_host.main()
        return 0
    if kind == "beacon":
        b = LB.LanBeacon(host_port=port, token_fn=read_server_token, device_type="windows")
        b.start()
        try:
            while True:
                threading.Event().wait(60)
        except KeyboardInterrupt:
            b.stop()
        return 0
    if kind == "tunnel":
        from server import cloudflared_bridge
        return int(cloudflared_bridge.run_tunnel(port))
    return 2


# ---------------------------------------------------------------- GUI
class ACMirrorApp:
    def __init__(self, root, start_minimized=False):
        import tkinter as tk
        from tkinter import ttk, messagebox, simpledialog
        self.tk = tk
        self.ttk = ttk
        self.messagebox = messagebox
        self.simpledialog = simpledialog
        self.root = root
        self.cfg = load_cfg()
        self.devices = load_devices()
        self.procs = {}
        self.viewers = []
        self.log_q = []
        self.lock = threading.Lock()
        self._closing = False
        self._qr_exp = 0
        self._qr_uri = ""
        self._restart_requested = False
        self._restart_start_host = False
        self._support_win = None

        self._build_ui()
        self._load_form()
        self._refresh_devices_tree()
        self.refresh_qr()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(400, self.refresh_status)
        self.root.after(150, self._drain_logs)
        self.root.after(1000, self._tick_qr)

        self.tray = None
        self._tray_hint_shown = False
        try:
            t = ac_mirror_tray.TrayIcon("AC Mirror", icon_path=_icon_path())
            if t.start():
                self.tray = t
        except Exception as e:
            self.log("ERR", tr("Ikona w zasobniku niedostępna: {e}", e=e))
        self.root.bind("<Unmap>", self._on_unmap)
        self.root.after(200, self._poll_tray)

        if start_minimized:
            self.root.after(150, lambda: self.hide_to_tray(hint=False))
            self.root.after(700, self.start_host)

    def _build_ui(self):
        tk, ttk = self.tk, self.ttk
        r = self.root
        r.title(tr(APP_TITLE))
        _apply_window_icon(r)
        r.geometry("920x740")
        r.minsize(800, 620)

        head = ttk.Frame(r, padding=(14, 10, 14, 4))
        head.pack(fill="x")
        ttk.Label(head, text="AC MIRROR", font=("Segoe UI", 15, "bold")).pack(side="left")
        ttk.Label(head, text="  " + tr("Dwukierunkowy Pulpit Zdalny (Windows ↔ Android ↔ Tablet)"),
                  foreground="#555", font=("Segoe UI", 9)).pack(side="left", pady=(4, 0))
        self.status_var = tk.StringVar(value=tr("Host: Zatrzymany"))
        self.status_lbl = tk.Label(head, textvariable=self.status_var, font=("Segoe UI", 10, "bold"), fg="#b00020")
        self.status_lbl.pack(side="right")

        # Jezyk + Wsparcie (prawa strona naglowka, obok statusu)
        ttk.Button(head, text="❤ " + tr("Wsparcie"), command=self.open_support).pack(side="right", padx=(0, 12))
        self._lang_codes = list(i18n.LANGS.keys())
        self.lang_cb = ttk.Combobox(head, values=[i18n.LANGS[c] for c in self._lang_codes],
                                    state="readonly", width=10)
        self.lang_cb.set(i18n.LANGS.get(i18n.get_lang(), "English"))
        self.lang_cb.pack(side="right", padx=(0, 8))
        self.lang_cb.bind("<<ComboboxSelected>>", self._on_lang_selected)
        ttk.Label(head, text="🌐 " + tr("Język:")).pack(side="right", padx=(0, 4))

        nb = ttk.Notebook(r)
        nb.pack(fill="both", expand=True, padx=12, pady=(4, 10))
        self.nb = nb

        # ================= TAB 1: URZADZENIA (PODGLAD) =================
        t1 = ttk.Frame(nb, padding=10)
        nb.add(t1, text=tr("📱 Urządzenia (Podgląd i Sterowanie)"))

        ttk.Label(t1, text=tr("Zarządzaj zdalnymi telefonami (serwer) oraz innymi komputerami Windows. "
                              "Dwuklik na urządzeniu otwiera zdalny podgląd i pełne sterowanie."),
                  foreground="#444", wraplength=840).pack(anchor="w", pady=(0, 8))

        cols = ("type", "name", "lan", "tailscale", "tunnel", "mode")
        self.dev_tree = ttk.Treeview(t1, columns=cols, show="headings", height=13, selectmode="browse")
        for cid, txt, w in (
            ("type", tr("Typ"), 90), ("name", tr("Nazwa"), 180), ("lan", "LAN IP:Port", 155),
            ("tailscale", "Tailscale (100.x)", 155), ("tunnel", tr("Tunel Cloudflare"), 200), ("mode", tr("Tryb"), 70),
        ):
            self.dev_tree.heading(cid, text=txt)
            self.dev_tree.column(cid, width=w, anchor="w")
        self.dev_tree.pack(fill="both", expand=True)
        self.dev_tree.bind("<Double-1>", lambda _e: self.open_selected_viewer())

        bf = ttk.Frame(t1, padding=(0, 10, 0, 0))
        bf.pack(fill="x")
        ttk.Button(bf, text=tr("▶ Połącz i steruj"), command=self.open_selected_viewer).pack(side="left")
        ttk.Button(bf, text=tr("📋 Wklej kod QR / URI"), command=self.add_by_pairing_uri).pack(side="left", padx=(8, 0))
        ttk.Button(bf, text=tr("➕ Dodaj ręcznie"), command=self.add_device_dialog).pack(side="left", padx=(6, 0))
        ttk.Button(bf, text=tr("✏ Edytuj"), command=self.edit_selected_device).pack(side="left", padx=(6, 0))
        ttk.Button(bf, text=tr("🔎 Znajdź w LAN"), command=self.discover_lan).pack(side="left", padx=(6, 0))
        ttk.Button(bf, text=tr("🔌 Testuj"), command=self.test_selected_device).pack(side="left", padx=(6, 0))
        ttk.Button(bf, text=tr("🗑 Usuń"), command=self.delete_selected_device).pack(side="right")

        tip_box = ttk.LabelFrame(t1, text=tr("Jak połączyć się z każdego miejsca na świecie?"), padding=10)
        tip_box.pack(fill="x", pady=(12, 0))
        ttk.Label(tip_box, justify="left", wraplength=840, foreground="#333",
                  text=tr("1. Telefon-serwer + Tablet + Windows: zainstaluj bezpłatny Tailscale na wszystkich urządzeniach — "
                          "AC Mirror automatycznie wykrywa adresy 100.x.y.z i wpisuje je do kodu QR (działa dwukierunkowo z każdego miejsca na świecie!).\n"
                          "2. Alternatywnie dla Windows: w zakładce 'Udostępnij ten PC' włącz Cloudflare Tunnel (publiczny URL https://...trycloudflare.com).\n"
                          "3. W sieci domowej Wi-Fi kliknij 'Znajdź w LAN' lub zeskanuj kod QR.")
                  ).pack(anchor="w")

        # ================= TAB 2: HOST (UDOSTEPNIJ TEN PC) =================
        t2 = ttk.Frame(nb, padding=10)
        nb.add(t2, text=tr("🖥️ Udostępnij ten PC (Host + Kod QR)"))

        split = ttk.Frame(t2)
        split.pack(fill="both", expand=True)
        left = ttk.Frame(split)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right = ttk.LabelFrame(split, text=tr("Kod QR do parowania"), padding=10)
        right.pack(side="right", fill="y")

        # Ustawienia Hosta (lewa kolumna)
        f1 = ttk.LabelFrame(left, text=tr("Połączenie serwera PC"), padding=10)
        f1.pack(fill="x", pady=(0, 6))
        ttk.Label(f1, text=tr("IP (bind):")).grid(row=0, column=0, sticky="w")
        self.bind_ip = ttk.Combobox(f1, values=["0.0.0.0"] + P.detect_ips(), width=18)
        self.bind_ip.grid(row=0, column=1, sticky="w", padx=(6, 12))
        ttk.Label(f1, text=tr("Port HTTP:")).grid(row=0, column=2, sticky="w")
        self.port = ttk.Entry(f1, width=8)
        self.port.grid(row=0, column=3, sticky="w", padx=(6, 0))

        ttk.Label(f1, text="Token:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.token = ttk.Entry(f1, width=32, show="*")
        self.token.grid(row=1, column=1, columnspan=2, sticky="we", padx=(6, 6), pady=(8, 0))
        tbf = ttk.Frame(f1)
        tbf.grid(row=1, column=3, sticky="e", pady=(8, 0))
        ttk.Button(tbf, text=tr("Pokaż"), width=8, command=self.toggle_token).pack(side="left")
        ttk.Button(tbf, text=tr("Losuj"), width=8, command=self.new_token).pack(side="left", padx=(4, 0))
        f1.columnconfigure(1, weight=1)

        f2 = ttk.LabelFrame(left, text=tr("Usługi i zdalny dostęp"), padding=10)
        f2.pack(fill="x", pady=6)
        self.beacon_on = tk.BooleanVar(value=True)
        self.tunnel_on = tk.BooleanVar(value=False)
        self.autostart_on = tk.BooleanVar(value=False)
        self.minimized_on = tk.BooleanVar(value=False)
        ttk.Checkbutton(f2, text=tr("Beacon LAN (UDP {port}) — wykrywanie w sieci lokalnej", port=BEACON_PORT),
                        variable=self.beacon_on).pack(anchor="w")
        ttk.Checkbutton(f2, text=tr("Cloudflare Tunnel (publiczny adres HTTPS, bez Tailscale)"),
                        variable=self.tunnel_on).pack(anchor="w", pady=(3, 0))
        ttk.Checkbutton(f2, text=tr("Autostart Windows (start w zasobniku + uruchom serwer)"),
                        variable=self.autostart_on).pack(anchor="w", pady=(3, 0))
        ttk.Checkbutton(f2, text=tr("Minimalizuj do zasobnika przy starcie"),
                        variable=self.minimized_on).pack(anchor="w", pady=(3, 0))

        tf = ttk.Frame(f2)
        tf.pack(fill="x", pady=(8, 0))
        ttk.Label(tf, text=tr("Wykryty tunel:")).pack(side="left")
        self.tunnel_found = ttk.Entry(tf, state="readonly")
        self.tunnel_found.pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(tf, text=tr("Kopiuj"), command=self.copy_tunnel_url).pack(side="right")

        f3 = ttk.LabelFrame(left, text=tr("Adresy tego komputera"), padding=8)
        f3.pack(fill="both", expand=True, pady=6)
        self.addr_text = tk.Text(f3, height=6, font=("Consolas", 9), background="#f6f6f6", relief="flat")
        self.addr_text.pack(fill="both", expand=True)

        hb = ttk.Frame(left, padding=(0, 6, 0, 0))
        hb.pack(fill="x")
        ttk.Button(hb, text=tr("▶ START Host"), command=self.start_host).pack(side="left")
        ttk.Button(hb, text=tr("⏹ STOP"), command=self.stop_host).pack(side="left", padx=(6, 0))
        ttk.Button(hb, text=tr("↻ Restart"), command=self.restart_host).pack(side="left", padx=(6, 0))
        ttk.Button(hb, text=tr("💾 Zapisz"), command=self.save_settings).pack(side="left", padx=(6, 0))
        ttk.Button(hb, text=tr("Firewall"), command=self.apply_firewall).pack(side="right")
        ttk.Button(hb, text=tr("Skrót Menu Start"), command=self.make_shortcut).pack(side="right", padx=(0, 6))

        # Kod QR (prawa kolumna)
        ttk.Label(right, text=tr("Zeskanuj w aplikacji Android\nAC Mirror lub AC Remote Alex:"),
                  justify="center", font=("Segoe UI", 9, "bold")).pack(pady=(0, 6))
        self.qr_canvas = tk.Canvas(right, width=250, height=250, bg="#ffffff",
                                   highlightthickness=1, highlightbackground="#cccccc")
        self.qr_canvas.pack(pady=4)
        self.qr_info_lbl = ttk.Label(right, text="", font=("Consolas", 8), justify="center", foreground="#333")
        self.qr_info_lbl.pack(pady=(4, 2))
        self.qr_exp_lbl = ttk.Label(right, text="", font=("Segoe UI", 9, "bold"), foreground="#1b7f3b")
        self.qr_exp_lbl.pack(pady=(2, 8))
        ttk.Button(right, text=tr("📋 Kopiuj adres parowania"), command=self.copy_pairing_uri).pack(fill="x", pady=2)
        ttk.Button(right, text=tr("↻ Odśwież kod QR"), command=self.refresh_qr).pack(fill="x", pady=2)
        ttk.Button(right, text=tr("🔑 Nowy token + QR"), command=self.rotate_token_and_qr).pack(fill="x", pady=2)

        # ================= TAB 3: LOGI =================
        t3 = ttk.Frame(nb, padding=10)
        nb.add(t3, text=tr("📜 Logi"))
        self.log_box = tk.Text(t3, font=("Consolas", 9), wrap="word",
                               background="#1e1e1e", foreground="#d4d4d4", relief="flat")
        self.log_box.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(t3, command=self.log_box.yview)
        sb.pack(side="right", fill="y")
        self.log_box.configure(yscrollcommand=sb.set)
        for tag, col in (("HOST", "#4fc3f7"), ("BEACON", "#aed581"), ("TUNEL", "#ffb74d"),
                         ("VIEWER", "#c084fc"), ("ERR", "#ef9a9a")):
            self.log_box.tag_configure(tag, foreground=col)

    # ---------------- formularz & QR ----------------
    def _load_form(self):
        self.bind_ip.set(str(self.cfg.get("bind_ip", "0.0.0.0")))
        self.port.insert(0, str(self.cfg.get("port", DEFAULT_PORT)))
        tok = read_server_token() or str(self.cfg.get("token") or "").strip()
        if not tok:
            tok = P.gen_token()
            write_server_token(tok)
        self.token.insert(0, tok)
        self.beacon_on.set(bool(self.cfg.get("beacon", True)))
        self.tunnel_on.set(bool(self.cfg.get("tunnel", False)))
        self.autostart_on.set(bool(self.cfg.get("autostart", False)))
        self.minimized_on.set(bool(self.cfg.get("start_minimized", False)))
        self._set_tunnel_found(read_tunnel_url())
        self.refresh_addrs()

    def _set_tunnel_found(self, val: str):
        self.tunnel_found.configure(state="normal")
        self.tunnel_found.delete(0, "end")
        self.tunnel_found.insert(0, val)
        self.tunnel_found.configure(state="readonly")

    def _form(self):
        try:
            port = int(str(self.port.get()).strip() or DEFAULT_PORT)
        except Exception:
            port = DEFAULT_PORT
        return {
            "bind_ip": (self.bind_ip.get() or "0.0.0.0").strip(),
            "port": port,
            "token": self.token.get().strip(),
            "beacon": bool(self.beacon_on.get()),
            "tunnel": bool(self.tunnel_on.get()),
            "tunnel_url": self.tunnel_found.get().strip() or read_tunnel_url(),
            "autostart": bool(self.autostart_on.get()),
            "start_minimized": bool(self.minimized_on.get()),
            "lang": str(self.cfg.get("lang") or ""),
        }

    def toggle_token(self):
        self.token.configure(show="" if self.token.cget("show") == "*" else "*")

    def new_token(self):
        tok = P.gen_token()
        self.token.delete(0, "end")
        self.token.insert(0, tok)
        write_server_token(tok)
        self.refresh_addrs()
        self.log("HOST", tr("Wygenerowano nowy token serwera."))

    def rotate_token_and_qr(self):
        self.new_token()
        self.refresh_qr()

    def refresh_addrs(self):
        cfg = self._form()
        port = cfg["port"]
        lines = []
        ts_ip = P.detect_tailscale_ip()
        for ip in P.detect_ips():
            tag = " [Tailscale]" if ip == ts_ip else " [LAN]"
            lines.append(f"http://{ip}:{port}{tag}")
        tun = self.tunnel_found.get().strip() or read_tunnel_url()
        if tun:
            lines.append(tr("TUNEL: {url}", url=tun))
        lines.append(tr("Podgląd WWW: http://127.0.0.1:{port}/", port=port))
        self.addr_text.delete("1.0", "end")
        self.addr_text.insert("1.0", "\n".join(lines))

    def refresh_qr(self):
        cfg = self._form()
        tok = cfg["token"] or read_server_token()
        tun = self.tunnel_found.get().strip() or read_tunnel_url()
        payload, uri = P.build_pairing(cfg["port"], tok, tunnel=tun, device_type="windows")
        if not payload or not uri:
            return
        self._qr_exp = int(payload.get("exp") or 0)
        self._qr_uri = uri
        info_lines = [f"PC: {payload['name']}", f"LAN: {payload['lan']}"]
        if payload.get("tailscale"):
            info_lines.append(f"Tailscale: {payload['tailscale']}")
        if payload.get("tunnel"):
            info_lines.append(tr("Tunel Cloudflare: aktywny"))
        self.qr_info_lbl.configure(text="\n".join(info_lines))

        self.qr_canvas.delete("all")
        mat = P.make_qr_matrix(uri)
        if not mat:
            self.qr_canvas.create_text(125, 125, text=tr("Brak modułu 'segno'.\nUżyj 'Kopiuj adres parowania'."),
                                       justify="center", fill="#b00020")
            return
        n = len(mat)
        border = 4
        size = 250
        cell = size / float(n + 2 * border)
        self.qr_canvas.create_rectangle(0, 0, size, size, fill="#ffffff", outline="")
        for r_idx, row in enumerate(mat):
            y0 = (r_idx + border) * cell
            for c_idx, val in enumerate(row):
                if val:
                    x0 = (c_idx + border) * cell
                    self.qr_canvas.create_rectangle(x0, y0, x0 + cell, y0 + cell, fill="#000000", outline="")

    def _tick_qr(self):
        if self._closing:
            return
        rem = max(0, self._qr_exp - int(time.time()))
        if rem > 0:
            self.qr_exp_lbl.configure(text=tr("Kod ważny: {mm:02d}:{ss:02d}", mm=rem // 60, ss=rem % 60),
                                      foreground="#1b7f3b")
        else:
            self.qr_exp_lbl.configure(text=tr("Kod wygasł — kliknij Odśwież"), foreground="#b00020")
        self.root.after(1000, self._tick_qr)

    def copy_pairing_uri(self):
        if not self._qr_uri:
            self.refresh_qr()
        if self._qr_uri:
            self.root.clipboard_clear()
            self.root.clipboard_append(self._qr_uri)
            self.log("HOST", tr("Skopiowano adres parowania (acmirror://pair?d=...)."))

    def copy_tunnel_url(self):
        u = self.tunnel_found.get().strip()
        if u:
            self.root.clipboard_clear()
            self.root.clipboard_append(u)
            self.log("TUNEL", tr("Skopiowano URL tunelu: {url}", url=u))

    # ---------------- urzadzenia (klient / podglad) ----------------
    def _refresh_devices_tree(self):
        for item in self.dev_tree.get_children():
            self.dev_tree.delete(item)
        for idx, d in enumerate(self.devices):
            dt = str(d.get("device_type") or "windows").lower()
            t_lbl = "📱 Android" if dt == "android" else "🖥️ Windows"
            lan = f"{d.get('ip', '')}:{d.get('port', 8766)}" if d.get("ip") else "—"
            ts = d.get("tailscale") or "—"
            tun = d.get("tunnel") or "—"
            mode = str(d.get("mode") or "auto").upper()
            self.dev_tree.insert("", "end", iid=str(idx),
                                 values=(t_lbl, d.get("name") or tr("Urządzenie"), lan, ts, tun, mode))

    def _selected_device_idx(self):
        sel = self.dev_tree.selection()
        if not sel:
            return None
        try:
            return int(sel[0])
        except Exception:
            return None

    def _upsert_device(self, dev: dict, edit_idx=None):
        if edit_idx is not None and 0 <= edit_idx < len(self.devices):
            self.devices[edit_idx] = dev
        else:
            # Zaktualizuj jesli istnieje urzadzenie o tym samym IP+port lub nazwie
            replaced = False
            for i, old in enumerate(self.devices):
                if (dev.get("ip") and old.get("ip") == dev.get("ip") and str(old.get("port")) == str(dev.get("port"))):
                    self.devices[i] = dev
                    replaced = True
                    break
            if not replaced:
                self.devices.append(dev)
        save_devices(self.devices)
        self._refresh_devices_tree()

    def add_by_pairing_uri(self):
        uri = self.simpledialog.askstring(
            tr("Parowanie przez adres QR"),
            tr("Wklej adres parowania skopiowany z telefonu (AC Mirror) lub komputera (acmirror://pair?d=... / acalex://pair?d=...):"),
            parent=self.root,
        )
        if not uri:
            return
        data, err = P.parse_pairing_uri(uri, check_expiry=True)
        if err:
            self.messagebox.showwarning(tr(APP_TITLE), i18n.tr_msg(err), parent=self.root)
            return
        self._upsert_device(data)
        self.log("VIEWER", tr("Dodano urządzenie przez parowanie: {name} ({type})",
                              name=data['name'], type=data['device_type']))
        self.messagebox.showinfo(tr(APP_TITLE), tr("Dodano urządzenie: {name}\nKliknij 'Połącz i steruj'.", name=data['name']),
                                 parent=self.root)

    def add_device_dialog(self, initial=None, edit_idx=None):
        tk, ttk = self.tk, self.ttk
        d = dict(initial or {"name": tr("Telefon-Serwer"), "device_type": "android", "ip": "", "port": 8766,
                             "tailscale": "", "tunnel": "", "token": "", "mode": "auto"})
        win = tk.Toplevel(self.root)
        win.title(tr("Edytuj urządzenie") if edit_idx is not None else tr("Dodaj urządzenie"))
        win.geometry("520x360")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        frm = ttk.Frame(win, padding=14)
        frm.pack(fill="both", expand=True)
        fields = {}
        rows = [
            ("name", tr("Nazwa urządzenia:"), str(d.get("name", ""))),
            ("ip", "LAN IP:", str(d.get("ip", ""))),
            ("port", tr("Port HTTP:"), str(d.get("port", 8766))),
            ("tailscale", tr("Tailscale IP:port (opcjonalnie):"), str(d.get("tailscale", ""))),
            ("tunnel", tr("URL tunelu (opcjonalnie):"), str(d.get("tunnel", ""))),
            ("token", "Token (X-AC-Token):", str(d.get("token", ""))),
        ]
        for i, (key, lbl, val) in enumerate(rows):
            ttk.Label(frm, text=lbl).grid(row=i, column=0, sticky="w", pady=4)
            e = ttk.Entry(frm, width=32)
            e.insert(0, val)
            e.grid(row=i, column=1, sticky="we", padx=(8, 0), pady=4)
            fields[key] = e

        r_idx = len(rows)
        ttk.Label(frm, text=tr("Typ urządzenia:")).grid(row=r_idx, column=0, sticky="w", pady=4)
        dev_type = ttk.Combobox(frm, values=["android", "windows"], state="readonly", width=18)
        dev_type.set(str(d.get("device_type") or "android"))
        dev_type.grid(row=r_idx, column=1, sticky="w", padx=(8, 0), pady=4)

        ttk.Label(frm, text=tr("Tryb połączenia:")).grid(row=r_idx + 1, column=0, sticky="w", pady=4)
        mode_cb = ttk.Combobox(frm, values=["auto", "lan", "tunnel"], state="readonly", width=18)
        mode_cb.set(str(d.get("mode") or "auto"))
        mode_cb.grid(row=r_idx + 1, column=1, sticky="w", padx=(8, 0), pady=4)
        frm.columnconfigure(1, weight=1)

        def save():
            try:
                p_num = int(fields["port"].get().strip() or 8766)
            except ValueError:
                self.messagebox.showwarning(tr(APP_TITLE), tr("Nieprawidłowy port."), parent=win)
                return
            rec = {
                "name": fields["name"].get().strip() or tr("Urządzenie"),
                "device_type": dev_type.get().strip() or "android",
                "ip": fields["ip"].get().strip(),
                "port": p_num,
                "tailscale": fields["tailscale"].get().strip(),
                "tunnel": fields["tunnel"].get().strip(),
                "token": fields["token"].get().strip(),
                "mode": mode_cb.get().strip() or "auto",
            }
            self._upsert_device(rec, edit_idx=edit_idx)
            win.destroy()

        bf = ttk.Frame(frm)
        bf.grid(row=r_idx + 2, column=0, columnspan=2, pady=(14, 0), sticky="e")
        ttk.Button(bf, text=tr("Zapisz"), command=save).pack(side="left", padx=4)
        ttk.Button(bf, text=tr("Anuluj"), command=win.destroy).pack(side="left")

    def edit_selected_device(self):
        idx = self._selected_device_idx()
        if idx is None:
            self.messagebox.showinfo(tr(APP_TITLE), tr("Zaznacz urządzenie na liście."), parent=self.root)
            return
        self.add_device_dialog(self.devices[idx], edit_idx=idx)

    def delete_selected_device(self):
        idx = self._selected_device_idx()
        if idx is None:
            return
        dev = self.devices[idx]
        if self.messagebox.askyesno(tr(APP_TITLE), tr("Usunąć '{name}' z listy?", name=dev.get('name')), parent=self.root):
            self.devices.pop(idx)
            save_devices(self.devices)
            self._refresh_devices_tree()

    def discover_lan(self):
        self.log("VIEWER", tr("Szukam urządzeń AC Mirror / AC Remote Host w LAN (UDP {port})…", port=BEACON_PORT))
        tokens = [d.get("token", "") for d in self.devices if d.get("token")]

        def _work():
            found = LB.discover_lan_hosts(timeout_sec=2.2, known_tokens=tokens)
            self.root.after(0, lambda: self._on_discovered(found))

        threading.Thread(target=_work, daemon=True).start()

    def _on_discovered(self, found):
        if not found:
            self.log("VIEWER", tr("Nie znaleziono urządzeń w LAN."))
            self.messagebox.showinfo(tr(APP_TITLE), tr("Nie znaleziono innych urządzeń AC Mirror w sieci LAN."),
                                     parent=self.root)
            return
        added = 0
        for h in found:
            exists = any(d.get("ip") == h["ip"] and int(d.get("port", 0)) == int(h["port"]) for d in self.devices)
            if not exists:
                self.devices.append({
                    "name": h.get("name") or h["ip"],
                    "device_type": h.get("device_type") or "windows",
                    "ip": h["ip"],
                    "port": int(h["port"]),
                    "tailscale": "",
                    "tunnel": "",
                    "token": "",
                    "mode": "auto",
                })
                added += 1
        save_devices(self.devices)
        self._refresh_devices_tree()
        self.log("VIEWER", tr("Wykryto {n} urządzeń w LAN (nowych: {added}).", n=len(found), added=added))
        self.messagebox.showinfo(
            tr(APP_TITLE),
            tr("Znaleziono w LAN: {n} (dodano nowych: {added}).\n"
               "Upewnij się, że nowe urządzenie ma wpisany Token (Edytuj albo Wklej kod QR).", n=len(found), added=added),
            parent=self.root,
        )

    def test_selected_device(self):
        idx = self._selected_device_idx()
        if idx is None:
            self.messagebox.showinfo(tr(APP_TITLE), tr("Zaznacz urządzenie na liście."), parent=self.root)
            return
        dev = self.devices[idx]
        self.log("VIEWER", tr("Testuję połączenie z {name}…", name=dev.get('name')))

        def _work():
            import ac_mirror_viewer as V
            base, info, err = V.ping_device(dev, timeout=3.5)
            def _done():
                if info:
                    dt = info.get("device_type", dev.get("device_type", "?"))
                    scr = info.get("screen", [])
                    self.log("VIEWER", tr("OK: {name} przez {base} ({dt}, ekran {scr})",
                                          name=dev.get('name'), base=base, dt=dt, scr=scr))
                    self.messagebox.showinfo(
                        tr(APP_TITLE),
                        tr("Połączenie OK!\nAdres: {base}\nHost: {host}\nTyp: {dt}\nEkran: {scr}",
                           base=base, host=info.get('hostname', '?'), dt=dt, scr=scr),
                        parent=self.root,
                    )
                else:
                    self.log("ERR", tr("Test {name} nieudany: {err}", name=dev.get('name'), err=i18n.tr_msg(err)))
                    self.messagebox.showwarning(tr(APP_TITLE), tr("Błąd połączenia:\n{err}", err=i18n.tr_msg(err)),
                                                parent=self.root)
            self.root.after(0, _done)

        threading.Thread(target=_work, daemon=True).start()

    def open_selected_viewer(self):
        idx = self._selected_device_idx()
        if idx is None:
            self.messagebox.showinfo(tr(APP_TITLE), tr("Zaznacz urządzenie na liście, aby otworzyć podgląd."),
                                     parent=self.root)
            return
        dev = self.devices[idx]
        import ac_mirror_viewer as V
        self.log("VIEWER", tr("Otwieram podgląd: {name} ({dt})", name=dev.get('name'), dt=dev.get('device_type')))
        v = V.RemoteViewerWindow(self.root, dev)
        self.viewers.append(v)

    # ---------------- procesy Hosta ----------------
    def _spawn(self, kind: str, cfg: dict):
        if self.procs.get(kind):
            return
        extra = ["--port", str(cfg["port"])]
        if kind == "host":
            extra += ["--host-bind", cfg["bind_ip"]]
        p = subprocess.Popen(
            _worker_cmd(kind, extra), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
            env=_child_env(), cwd=str(PROJECT_ROOT), creationflags=CREATE_NO_WINDOW,
        )
        self.procs[kind] = p
        tag = {"host": "HOST", "beacon": "BEACON", "tunnel": "TUNEL"}[kind]
        self.log(tag, tr("Start {kind} (PID {pid})", kind=kind, pid=p.pid))
        threading.Thread(target=self._pump, args=(kind, p, tag), daemon=True).start()

    def _pump(self, kind, p, tag):
        try:
            for line in iter(p.stdout.readline, ""):
                line = line.rstrip()
                if line:
                    self.log(tag, line)
        except Exception:
            pass
        finally:
            try:
                p.stdout.close()
            except Exception:
                pass
            rc = p.poll()
            if self.procs.get(kind) is p:
                self.procs.pop(kind, None)
            if not self._closing:
                self.log(tag, tr("Proces {kind} zakończony (kod {rc})", kind=kind, rc=rc))

    def _stop_kind(self, kind):
        p = self.procs.pop(kind, None)
        if p:
            _kill_tree(p.pid)
            self.log("HOST", tr("Zatrzymano {kind} (PID {pid})", kind=kind, pid=p.pid))

    def start_host(self):
        if self.procs.get("host"):
            return
        cfg = self._form()
        self.cfg = cfg
        if cfg["token"]:
            write_server_token(cfg["token"])
        save_cfg(cfg)
        if not port_free(cfg["bind_ip"], cfg["port"]):
            self.log("ERR", tr("Port {port} jest zajęty — zmień port albo zatrzymaj poprzednią instancję.", port=cfg['port']))
            self.messagebox.showwarning(tr(APP_TITLE), tr("Port {port} jest zajęty.", port=cfg['port']), parent=self.root)
            return
        self._spawn("host", cfg)
        if cfg["beacon"]:
            self._spawn("beacon", cfg)
        if cfg["tunnel"]:
            self._spawn("tunnel", cfg)
        self.refresh_addrs()
        self.refresh_qr()

    def stop_host(self):
        for k in ("tunnel", "beacon", "host"):
            self._stop_kind(k)
        self.status_var.set(tr("Host: Zatrzymany"))
        self.status_lbl.configure(fg="#b00020")

    def restart_host(self):
        self.stop_host()
        self.root.after(700, self.start_host)

    def save_settings(self):
        cfg = self._form()
        self.cfg = cfg
        if cfg["token"]:
            write_server_token(cfg["token"])
        save_cfg(cfg)
        want = bool(self.autostart_on.get())
        if want != autostart_enabled():
            ok, msg = set_autostart(want)
            self.log("HOST" if ok else "ERR", msg)
        self.refresh_addrs()
        self.refresh_qr()
        self.log("HOST", tr("Ustawienia zapisane."))

    def make_shortcut(self):
        ok, msg = create_start_menu_shortcut()
        self.log("HOST" if ok else "ERR", msg)
        self.messagebox.showinfo(tr(APP_TITLE), msg, parent=self.root)

    def apply_firewall(self):
        port = self._form()["port"]
        ok, msg = firewall_rule(port)
        self.log("HOST" if ok else "ERR", f"Firewall :{port}: {msg}")
        self.messagebox.showinfo(tr(APP_TITLE), tr("Firewall port {port}:\n{msg}", port=port, msg=msg), parent=self.root)

    # ---------------- jezyk & wsparcie ----------------
    def _on_lang_selected(self, _event=None):
        try:
            idx = self.lang_cb.current()
            code = self._lang_codes[idx] if 0 <= idx < len(self._lang_codes) else "en"
        except Exception:
            return
        if code == i18n.get_lang() and str(self.cfg.get("lang") or "") == code:
            return
        # Zapisz jezyk w konfiguracji (pozostale ustawienia bez zmian)
        self.cfg["lang"] = code
        disk = load_cfg()
        disk["lang"] = code
        save_cfg(disk)
        prev = i18n.get_lang()
        i18n.set_lang(code)  # dialog juz w NOWYM jezyku
        if self.messagebox.askyesno(
                tr(APP_TITLE),
                tr("Język został zmieniony. Uruchomić ponownie AC Mirror teraz, aby zastosować zmiany?"),
                parent=self.root):
            self.restart_app()
        else:
            self.messagebox.showinfo(tr(APP_TITLE),
                                     tr("Język zostanie zastosowany po ponownym uruchomieniu aplikacji."),
                                     parent=self.root)
            # Interfejs pozostaje w poprzednim jezyku do restartu (spojnosc komunikatow)
            i18n.set_lang(prev)

    def restart_app(self):
        """Zamyka aplikacje (zatrzymuje procesy Hosta) i uruchamia ja ponownie (patrz main())."""
        self._restart_requested = True
        self._restart_start_host = bool(self.procs.get("host"))
        self.quit_app()

    def open_support(self):
        import webbrowser
        tk, ttk = self.tk, self.ttk
        try:
            if self._support_win is not None and self._support_win.winfo_exists():
                self._support_win.deiconify()
                self._support_win.lift()
                self._support_win.focus_force()
                return
        except Exception:
            pass
        win = tk.Toplevel(self.root)
        self._support_win = win
        win.title(tr("Społeczność i wsparcie"))
        _apply_window_icon(win)
        win.resizable(False, False)
        win.transient(self.root)
        frm = ttk.Frame(win, padding=16)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text=tr("Społeczność i wsparcie"), font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(frm, text=tr("Dziękujemy za korzystanie z AC Mirror! Odwiedź nas i wesprzyj rozwój projektu:"),
                  wraplength=380, foreground="#444").pack(anchor="w", pady=(4, 10))
        for icon, label, url in SUPPORT_LINKS:
            row = ttk.Frame(frm)
            row.pack(fill="x", pady=3)
            ttk.Label(row, text=f"{icon} {tr(label)}:", width=22).pack(side="left")
            link = tk.Label(row, text=url, fg="#0a58ca", cursor="hand2", font=("Segoe UI", 9, "underline"))
            link.pack(side="left")
            link.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))
        ttk.Button(frm, text=tr("Zamknij"), command=win.destroy).pack(anchor="e", pady=(14, 0))
        win.bind("<Escape>", lambda _e: win.destroy())

    # ---------------- status & logi & zasobnik ----------------
    def log(self, tag, msg):
        with self.lock:
            self.log_q.append((tag, str(msg)))

    def _drain_logs(self):
        if self._closing:
            return
        try:
            with self.lock:
                batch = self.log_q[:200]
                self.log_q = self.log_q[200:]
            for tag, msg in batch:
                ts = datetime.now().strftime("%H:%M:%S")
                self.log_box.insert("end", f"[{ts}] {msg}\n", tag if tag in ("HOST", "BEACON", "TUNEL", "VIEWER", "ERR") else ())
            if batch:
                self.log_box.see("end")
        except Exception:
            pass
        self.root.after(150, self._drain_logs)

    def refresh_status(self):
        if self._closing:
            return
        try:
            cfg = self._form()
            info = probe_host(cfg["port"], cfg["token"], cfg["bind_ip"])
            if info:
                self.status_var.set(tr("Host działa :{port}", port=cfg['port']))
                self.status_lbl.configure(fg="#1b7f3b")
                if self.tray:
                    self.tray.set_tooltip(tr("AC Mirror — Host działa :{port}", port=cfg['port']))
            elif self.procs.get("host"):
                self.status_var.set(tr("Host uruchamia się…"))
                self.status_lbl.configure(fg="#c77700")
            else:
                self.status_var.set(tr("Host: Zatrzymany"))
                self.status_lbl.configure(fg="#b00020")
                if self.tray:
                    self.tray.set_tooltip(tr("AC Mirror — Host zatrzymany"))
            tun = read_tunnel_url()
            if tun and tun != self.tunnel_found.get().strip():
                self._set_tunnel_found(tun)
                self.refresh_addrs()
                self.refresh_qr()
                self.log("TUNEL", tr("Wykryto URL tunelu: {url}", url=tun))
        except Exception:
            pass
        self.root.after(3000, self.refresh_status)

    def hide_to_tray(self, hint=True):
        if not self.tray:
            self.root.iconify()
            return
        self.root.withdraw()
        if hint and not self._tray_hint_shown:
            self._tray_hint_shown = True
            self.tray.balloon(tr("AC Mirror działa w tle"), tr("Kliknij ikonę przy zegarze, aby otworzyć okno."))

    def show_window(self):
        try:
            self.root.deiconify()
            self.root.state("normal")
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass

    def _on_unmap(self, event):
        if event.widget is self.root and self.tray and not self._closing:
            self.root.after(50, lambda: self.root.state() == "iconic" and self.hide_to_tray())

    def _poll_tray(self):
        if self._closing:
            return
        try:
            while self.tray:
                act = self.tray.actions.get_nowait()
                if act == "show":
                    self.show_window()
                elif act == "restart":
                    self.restart_host()
                elif act == "support":
                    self.show_window()
                    self.open_support()
                elif act == "quit":
                    self.quit_app()
                    return
        except Exception:
            pass
        self.root.after(200, self._poll_tray)

    def on_close(self):
        if self.tray:
            self.hide_to_tray()
            return
        self.quit_app()

    def quit_app(self):
        self._closing = True
        for v in list(self.viewers):
            try:
                v.close()
            except Exception:
                pass
        self.stop_host()
        try:
            if self.tray:
                self.tray.stop()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass


def build_parser():
    ap = argparse.ArgumentParser(description="AC Mirror Desktop")
    ap.add_argument("--minimized", action="store_true")
    ap.add_argument("--worker", choices=["host", "beacon", "tunnel"], help=argparse.SUPPRESS)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--host-bind", dest="host_bind", default="0.0.0.0")
    ap.add_argument("--show", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--start-host", dest="start_host", action="store_true", help=argparse.SUPPRESS)
    return ap


def _relaunch_app(start_host: bool = False) -> bool:
    """Uruchamia nowa instancje GUI (po zmianie jezyka). Wywolywac PO zwolnieniu mutexa."""
    keep = [a for a in sys.argv[1:] if a not in ("--minimized", "--show", "--start-host")]
    cmd = [sys.executable] if FROZEN else [sys.executable, str(Path(__file__).resolve())]
    cmd += keep + ["--show"] + (["--start-host"] if start_host else [])
    env = os.environ.copy()
    if FROZEN:
        # PyInstaller onefile: nowa instancja musi rozpakowac sie od nowa (nie dziedziczyc _MEI starej)
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        for k in list(env.keys()):
            if k.startswith("_PYI_") or k == "_MEIPASS2":
                env.pop(k, None)
    flags = (0x00000008 | 0x00000200) if IS_WIN else 0  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(cmd, cwd=str(PROJECT_ROOT), env=env, close_fds=True, creationflags=flags)
        return True
    except Exception:
        return False


def main():
    args = build_parser().parse_args()
    if args.worker:
        return run_worker(args.worker, args)
    if not ac_mirror_tray.acquire_single_instance():
        ac_mirror_tray.notify_existing_instance()
        return 0
    cfg = load_cfg()
    apply_lang_from_cfg(cfg)
    import tkinter as tk
    root = tk.Tk()
    minimized = bool(args.minimized or cfg.get("start_minimized")) and not args.show
    app = ACMirrorApp(root, start_minimized=minimized)
    if args.start_host and not minimized:
        root.after(700, app.start_host)
    root.mainloop()
    if app._restart_requested:
        ac_mirror_tray.release_single_instance()
        _relaunch_app(start_host=app._restart_start_host)
    return 0


if __name__ == "__main__":
    sys.exit(main())
