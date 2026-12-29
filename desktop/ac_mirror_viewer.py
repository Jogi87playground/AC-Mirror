# -*- coding: utf-8 -*-
"""Okno zdalnego podgladu i sterowania w AC Mirror dla Windows.

Pozwala ogladac i sterowac ZDALNYM TELEFONEM ANDROID (serwer) oraz INNYM KOMPUTEREM WINDOWS:
  * plynny strumien JPEG (SD / HD / FHD), automatyczne dopasowanie proporcji (pion/poziom),
  * pelne sterowanie mysza: LPM, dwuklik, PPM (na Androidzie = dlugie przytrzymanie!),
    przeciaganie / swipe, kolko myszy (przewijanie / swipe gora-dol),
  * pelna klawiatura (wpisywanie tekstu, Enter, Backspace, Esc, strzalki, skroty Ctrl+C/V/A/Z),
  * pasek nawigacji Androida (Wstecz, Home, Ostatnie, Powiadomienia, Wybudz, Zablokuj, Vol-/Vol+),
  * pasek systemowy Windows (Alt+Tab, Win+D, Menedzer zadan, Vol, Ekran OFF, Zablokuj PC),
  * automatyczne przelaczanie tras: LAN -> Tailscale (100.x) -> Cloudflare Tunnel.
"""
import http.client
import io
import json
import queue
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from PIL import Image, ImageTk

from i18n import tr, tr_msg


QUALITY_PRESETS = {
    "LITE": (720, 48),
    "SD": (960, 55),
    "HD": (1440, 68),
    "FHD": (1920, 80),
}

FPS_PRESETS = [
    ("auto", "Std", 18),
    ("10", "10 kl/s", 10),
    ("14", "14 kl/s", 14),
    ("30", "30 kl/s", 30),
]


def fps_label(idx: int) -> str:
    """Przetlumaczona etykieta presetu FPS (do wyswietlenia w UI)."""
    key, _lbl, num = FPS_PRESETS[idx % len(FPS_PRESETS)]
    return tr("Std") if key == "auto" else tr("{n} kl/s", n=num)


def build_device_urls(device: dict) -> list[str]:
    """Kolejnosc adresow wg trybu: auto (LAN -> Tailscale -> Tunel), lan, tunnel."""
    mode = str(device.get("mode") or "auto").strip().lower()
    ip = str(device.get("ip") or "").strip()
    port = str(device.get("port") or 8766).strip()
    ts = str(device.get("tailscale") or "").strip().replace("http://", "").replace("https://", "").rstrip("/")
    tun = str(device.get("tunnel") or "").strip().rstrip("/")
    lan_url = f"http://{ip}:{port}" if ip else ""
    ts_url = f"http://{ts}" if ts and ":" in ts else (f"http://{ts}:{port}" if ts else "")
    tun_url = tun if tun.startswith("http") else (f"https://{tun}" if tun else "")
    out = []
    def push(u):
        if u and u not in out:
            out.append(u)
    if mode == "lan":
        push(lan_url)
        push(ts_url)
    elif mode == "tunnel":
        push(tun_url)
    else:
        push(lan_url)
        push(ts_url)
        push(tun_url)
    return out


def ping_device(device: dict, timeout: float = 3.0):
    """Sprawdza polaczenie z urzadzeniem (LAN -> Tailscale -> Tunel). Zwraca (base_url, info_dict, err_str)."""
    urls = build_device_urls(device)
    if not urls:
        return "", None, tr("Brak adresu urządzenia")
    tok = str(device.get("token") or "").strip()
    last_err = tr("Brak odpowiedzi")
    for base in urls:
        req = urllib.request.Request(base + "/api/ping", headers={"X-AC-Token": tok} if tok else {})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if r.status == 200:
                    return base, json.loads(r.read().decode("utf-8", "replace")), ""
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                return "", None, tr("Odrzucono — nieprawidłowy token")
            last_err = f"HTTP {e.code}"
        except Exception as e:
            last_err = str(e)
    return "", None, last_err


class RemoteViewerWindow:
    """Interaktywne okno podgladu i sterowania zdalnym urzadzeniem (Android lub Windows)."""

    def __init__(self, parent, device: dict, on_close=None):
        import tkinter as tk
        from tkinter import ttk
        self.tk = tk
        self.ttk = ttk
        self.parent = parent
        self.device = dict(device)
        self.on_close_cb = on_close
        self.device_type = str(device.get("device_type") or "windows").lower()
        self.quality = "HD"
        self.fps_idx = 0
        self.urls = build_device_urls(self.device)
        self.active_base = self.urls[0] if self.urls else ""
        self.base_idx = 0
        self.token = str(self.device.get("token") or "").strip()

        self._running = True
        self._fullscreen = False
        self._frame_q: "queue.Queue[tuple]" = queue.Queue(maxsize=2)
        self._act_q: "queue.Queue[dict]" = queue.Queue()
        self._photo = None
        self._last_pil = None
        self._img_rect = (0, 0, 1, 1)  # x0, y0, w, h obrazu na canvasie
        self._drag_start = None
        self._dragging = False
        self._fps_cnt = 0
        self._fps_t = time.time()
        self._fps = 0
        self._latency_ms = 0
        self._status_err = tr("Łączenie…")
        self._action_msg = ""
        self._action_msg_until = 0.0

        self.win = tk.Toplevel(parent)
        self.win.title(tr("AC Mirror — {name}", name=self.device.get('name') or tr("Urządzenie")))
        try:
            import os, sys
            from pathlib import Path
            for p in (
                Path(getattr(sys, "_MEIPASS", "")) / "ac_mirror.ico" if getattr(sys, "_MEIPASS", None) else None,
                Path(__file__).resolve().parent / "ac_mirror.ico",
            ):
                if p and p.is_file():
                    self.win.iconbitmap(str(p))
                    break
        except Exception:
            pass
        self.win.configure(bg="#0B0F19")
        is_android = self.device_type == "android"
        self.win.geometry("500x880" if is_android else "1180x720")
        self.win.minsize(400, 480)
        self.win.protocol("WM_DELETE_WINDOW", self.close)

        self._build_ui()
        self._bind_events()

        threading.Thread(target=self._probe_and_stream, daemon=True).start()
        threading.Thread(target=self._action_worker, daemon=True).start()
        self.win.after(25, self._ui_tick)

    def _build_ui(self):
        tk = self.tk
        # Gorny pasek narzedzi
        top = tk.Frame(self.win, bg="#131A2A", height=40, padx=8, pady=5)
        top.pack(fill="x")

        btn_cfg = dict(bg="#1E293B", fg="#E6EDF7", activebackground="#334155", activeforeground="#38BDF8",
                       relief="flat", padx=8, pady=3, font=("Segoe UI", 9, "bold"), cursor="hand2")
        self.dev_lbl = tk.Label(top, text=("📱 " if self.device_type == "android" else "🖥️ ") +
                                str(self.device.get("name") or tr("Urządzenie")),
                                bg="#131A2A", fg="#38BDF8", font=("Segoe UI", 10, "bold"))
        self.dev_lbl.pack(side="left", padx=(2, 10))

        self.q_btn = tk.Button(top, text=tr("Jakość: {q}", q=self.quality), command=self._cycle_quality, **btn_cfg)
        self.q_btn.pack(side="left", padx=3)

        self.fps_btn = tk.Button(top, text=f"FPS: {fps_label(self.fps_idx)}", command=self._cycle_fps, **btn_cfg)
        self.fps_btn.pack(side="left", padx=3)

        tk.Button(top, text=tr("PPM"), command=lambda: self._send("mouse_click", {"button": "right"}), **btn_cfg).pack(side="left", padx=3)
        tk.Button(top, text=tr("Pełny ekran (F11)"), command=self._toggle_fullscreen, **btn_cfg).pack(side="left", padx=3)

        # Szybkie wpisanie tekstu (szczegolnie wygodne na polskie znaki / hasla)
        self.txt_entry = tk.Entry(top, bg="#0F1524", fg="#E6EDF7", insertbackground="#38BDF8",
                                  relief="flat", width=22, font=("Segoe UI", 9))
        self.txt_entry.pack(side="left", padx=(10, 3), ipady=3)
        self.txt_entry.bind("<Return>", self._send_entry_text)
        tk.Button(top, text=tr("Wpisz+Enter"), command=lambda: self._send_entry_text(None), **btn_cfg).pack(side="left", padx=2)

        self.status_lbl = tk.Label(top, text=tr("Łączenie…"), bg="#131A2A", fg="#93A3B8", font=("Consolas", 9))
        self.status_lbl.pack(side="right", padx=4)

        # Canvas z obrazem ekranu
        self.canvas = tk.Canvas(self.win, bg="#05080F", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self._canvas_img_id = self.canvas.create_image(0, 0, anchor="nw")

        # Dolny pasek przyciskow (kontekstowy: Android albo Windows)
        self.bottom = tk.Frame(self.win, bg="#131A2A", padx=8, pady=6)
        self.bottom.pack(fill="x")
        self._populate_bottom_bar()

    def _populate_bottom_bar(self):
        tk = self.tk
        for child in self.bottom.winfo_children():
            child.destroy()
        btn_cfg = dict(bg="#1E293B", fg="#E6EDF7", activebackground="#334155", activeforeground="#38BDF8",
                       relief="flat", padx=10, pady=4, font=("Segoe UI", 9, "bold"), cursor="hand2")
        if self.device_type == "android":
            items = [
                (tr("◀ Wstecz"), ("key", {"key": "android_back"})),
                ("⬤ Home", ("key", {"key": "android_home"})),
                (tr("▢ Ostatnie"), ("key", {"key": "android_recents"})),
                ("▲", ("key", {"key": "up"})),
                ("▼", ("key", {"key": "down"})),
                ("◀", ("key", {"key": "left"})),
                ("▶", ("key", {"key": "right"})),
                (tr("🔔 Powiadom."), ("key", {"key": "android_notifications"})),
                (tr("💡 Wybudź"), ("key", {"key": "android_wake"})),
                (tr("🔒 Zablokuj"), ("key", {"key": "android_lock"})),
                ("Vol −", ("key", {"key": "vol_down"})),
                ("Vol +", ("key", {"key": "vol_up"})),
                ("⌨ Enter", ("key", {"key": "enter"})),
                ("⌫ Bksp", ("key", {"key": "backspace"})),
            ]
        else:
            items = [
                ("Esc", ("key", {"key": "esc"})),
                ("Win", ("key", {"key": "win"})),
                ("Alt+Tab", ("key", {"key": "alt_tab"})),
                ("Win+D", ("key_combo", {"keys": ["win", "d"]})),
                ("Ctrl+C", ("key_combo", {"keys": ["ctrl", "c"]})),
                ("Ctrl+V", ("key_combo", {"keys": ["ctrl", "v"]})),
                (tr("Menedżer"), ("key_combo", {"keys": ["ctrl", "shift", "esc"]})),
                ("Vol −", ("key", {"key": "vol_down"})),
                (tr("Mute"), ("key", {"key": "vol_mute"})),
                ("Vol +", ("key", {"key": "vol_up"})),
                (tr("Ekran OFF"), ("monitor_off", {})),
                (tr("Zablokuj PC"), ("lock_pc", {})),
            ]
        for label, (act, params) in items:
            tk.Button(self.bottom, text=label,
                      command=lambda a=act, p=params: self._send(a, p), **btn_cfg).pack(side="left", padx=3)

    def _bind_events(self):
        c = self.canvas
        c.bind("<ButtonPress-1>", self._on_left_down)
        c.bind("<B1-Motion>", self._on_left_drag)
        c.bind("<ButtonRelease-1>", self._on_left_up)
        c.bind("<Double-Button-1>", self._on_double_click)
        c.bind("<ButtonPress-3>", self._on_right_click)
        c.bind("<MouseWheel>", self._on_wheel)
        c.bind("<Configure>", lambda _e: self._redraw_current())
        self.win.bind("<KeyPress>", self._on_key)
        self.win.bind("<F11>", lambda _e: self._toggle_fullscreen())
        self.win.bind("<Escape>", self._on_esc_key)

    def _to_norm(self, x, y):
        x0, y0, iw, ih = self._img_rect
        if iw <= 1 or ih <= 1:
            return None
        nx = (x - x0) / float(iw)
        ny = (y - y0) / float(ih)
        if nx < 0 or nx > 1 or ny < 0 or ny > 1:
            return None
        return max(0.0, min(1.0, nx)), max(0.0, min(1.0, ny))

    def _on_left_down(self, ev):
        self.canvas.focus_set()
        pos = self._to_norm(ev.x, ev.y)
        if not pos:
            return
        self._drag_start = (ev.x, ev.y, pos[0], pos[1], time.time())
        self._dragging = False
        if self.device_type != "android":
            self._send("mouse_button", {"button": "left", "down": True, "nx": pos[0], "ny": pos[1]})

    def _on_left_drag(self, ev):
        if not self._drag_start:
            return
        pos = self._to_norm(ev.x, ev.y)
        if not pos:
            return
        dx = ev.x - self._drag_start[0]
        dy = ev.y - self._drag_start[1]
        if (dx * dx + dy * dy) > 36:
            self._dragging = True
        if self.device_type != "android" and self._dragging:
            self._send("mouse_move_abs", {"nx": pos[0], "ny": pos[1]})

    def _on_left_up(self, ev):
        if not self._drag_start:
            return
        sx, sy, nx0, ny0, t0 = self._drag_start
        self._drag_start = None
        pos = self._to_norm(ev.x, ev.y) or (nx0, ny0)
        if self.device_type == "android":
            if self._dragging:
                dur = max(120, min(900, int((time.time() - t0) * 1000)))
                self._send("touch_swipe", {"x1": nx0, "y1": ny0, "x2": pos[0], "y2": pos[1], "duration_ms": dur})
            else:
                is_long = (time.time() - t0) >= 0.45
                self._send("touch_tap", {"nx": pos[0], "ny": pos[1], "long": is_long})
        else:
            self._send("mouse_button", {"button": "left", "down": False, "nx": pos[0], "ny": pos[1]})
        self._dragging = False

    def _on_double_click(self, ev):
        pos = self._to_norm(ev.x, ev.y)
        if not pos:
            return
        if self.device_type == "android":
            self._send("touch_tap", {"nx": pos[0], "ny": pos[1], "double": True})
        else:
            self._send("mouse_click", {"button": "left", "nx": pos[0], "ny": pos[1], "double": True})

    def _on_right_click(self, ev):
        self.canvas.focus_set()
        pos = self._to_norm(ev.x, ev.y)
        if not pos:
            return
        if self.device_type == "android":
            # Prawy klik na ekranie telefonu = dlugie przytrzymanie (menu kontekstowe Androida)
            self._send("touch_tap", {"nx": pos[0], "ny": pos[1], "long": True})
        else:
            self._send("mouse_click", {"button": "right", "nx": pos[0], "ny": pos[1]})

    def _on_wheel(self, ev):
        delta = 1 if ev.delta > 0 else -1
        if self.device_type == "android":
            pos = self._to_norm(ev.x, ev.y) or (0.5, 0.5)
            # Scroll w dol (delta < 0) = przeciagniecie palca w gore
            y1 = max(0.15, min(0.85, pos[1] + (0.18 if delta < 0 else -0.18)))
            y2 = max(0.15, min(0.85, pos[1] + (-0.18 if delta < 0 else 0.18)))
            self._send("touch_swipe", {"x1": pos[0], "y1": y1, "x2": pos[0], "y2": y2, "duration_ms": 220})
        else:
            self._send("mouse_scroll", {"delta": delta * 2})

    def _on_esc_key(self, ev):
        if self.win.focus_get() is self.txt_entry:
            self.canvas.focus_set()
            return
        if self._fullscreen:
            self._toggle_fullscreen()
            return
        self._send("key", {"key": "android_back" if self.device_type == "android" else "esc"})

    def _on_key(self, ev):
        if self.win.focus_get() is self.txt_entry:
            return
        ks = ev.keysym
        ctrl = bool(ev.state & 0x4)
        alt = bool(ev.state & 0x20000 or ev.state & 0x8)
        special = {
            "Return": "enter", "BackSpace": "backspace", "Tab": "tab", "Delete": "delete",
            "Left": "left", "Right": "right", "Up": "up", "Down": "down",
            "Home": "home", "End": "end", "Prior": "pgup", "Next": "pgdn",
            "F1": "f1", "F2": "f2", "F3": "f3", "F4": "f4", "F5": "f5", "F6": "f6",
            "F7": "f7", "F8": "f8", "F9": "f9", "F10": "f10", "F12": "f12",
        }
        if ctrl and len(ks) == 1 and ks.lower().isalnum():
            self._send("key_combo", {"keys": ["ctrl", ks.lower()]})
            return
        if alt and ks == "F4":
            self._send("key_combo", {"keys": ["alt", "f4"]})
            return
        if ks in special:
            self._send("key", {"key": special[ks]})
            return
        if ev.char and ord(ev.char) >= 32:
            self._send("type_text", {"text": ev.char, "enter": False})

    def _send_entry_text(self, _ev):
        txt = self.txt_entry.get()
        if txt:
            self._send("type_text", {"text": txt, "enter": True})
            self.txt_entry.delete(0, "end")
        self.canvas.focus_set()

    def _cycle_quality(self):
        order = ["LITE", "SD", "HD", "FHD"]
        self.quality = order[(order.index(self.quality) + 1) % len(order)]
        self.q_btn.configure(text=tr("Jakość: {q}", q=self.quality))

    def _cycle_fps(self):
        self.fps_idx = (self.fps_idx + 1) % len(FPS_PRESETS)
        self.fps_btn.configure(text=f"FPS: {fps_label(self.fps_idx)}")

    def _toggle_fullscreen(self):
        self._fullscreen = not self._fullscreen
        self.win.attributes("-fullscreen", self._fullscreen)

    def _send(self, action, params):
        self._act_q.put({"action": action, "params": params or {}})

    # ---------------- watki sieciowe ----------------
    def _probe_and_stream(self):
        base, info, err = ping_device(self.device, timeout=3.5)
        if base and info:
            self.active_base = base
            dt = str(info.get("device_type") or self.device_type).lower()
            if dt != self.device_type:
                self.device_type = dt
                self.win.after(0, self._refresh_device_type_ui)
            self._status_err = ""
        elif err:
            self._status_err = err

        conn = None
        conn_base = ""

        def _close_conn():
            nonlocal conn, conn_base
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
                conn = None
                conn_base = ""

        def _get_conn(base_url: str):
            nonlocal conn, conn_base
            if conn is not None and conn_base == base_url:
                return conn
            _close_conn()
            u = urllib.parse.urlsplit(base_url)
            host_name = u.hostname or ""
            port = u.port or (443 if u.scheme == "https" else 80)
            cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
            conn = cls(host_name, port, timeout=6.0)
            conn_base = base_url
            return conn

        try:
            while self._running:
                urls = self.urls or build_device_urls(self.device)
                if not urls:
                    self._status_err = tr("Brak adresu urządzenia")
                    time.sleep(1.0)
                    continue
                base = self.active_base if self.active_base in urls else urls[self.base_idx % len(urls)]
                w, q = QUALITY_PRESETS.get(self.quality, (1440, 68))
                fps_key, _, fps_num = FPS_PRESETS[self.fps_idx]
                path = f"/api/screen?w={w}&q={q}&cursor=1"
                headers = {"Connection": "keep-alive"}
                if self.token:
                    headers["X-AC-Token"] = self.token
                t0 = time.monotonic()
                try:
                    c = _get_conn(base)
                    c.request("GET", path, headers=headers)
                    resp = c.getresponse()
                    data = resp.read()
                    status = resp.status
                    dt_hdr = (resp.getheader("X-Device-Type") or "").strip().lower()
                    if (resp.getheader("Connection") or "").lower() == "close":
                        _close_conn()
                    if status in (401, 403):
                        _close_conn()
                        self._status_err = tr("Odrzucono token (401)")
                        time.sleep(1.5)
                        continue
                    if status != 200:
                        self._status_err = tr("Błąd obrazu (HTTP {status})", status=status)
                        time.sleep(0.8)
                        continue
                    if dt_hdr and dt_hdr != self.device_type:
                        self.device_type = dt_hdr
                        self.win.after(0, self._refresh_device_type_ui)
                    self.active_base = base
                    elapsed = time.monotonic() - t0
                    self._latency_ms = int(elapsed * 1000)
                    self._status_err = ""
                    img = Image.open(io.BytesIO(data)).convert("RGB")
                    if self._frame_q.full():
                        try:
                            self._frame_q.get_nowait()
                        except queue.Empty:
                            pass
                    self._frame_q.put_nowait(img)
                    if fps_key == "auto":
                        time.sleep(0.03)
                    else:
                        rem = (1.0 / float(fps_num)) - elapsed
                        if rem > 0.005:
                            time.sleep(rem)
                except Exception:
                    _close_conn()
                    self._status_err = tr("Brak połączenia — ponawiam…")
                    if len(urls) > 1:
                        self.active_base = ""
                        self.base_idx = (self.base_idx + 1) % len(urls)
                    time.sleep(0.6)
        finally:
            _close_conn()

    def _action_worker(self):
        while self._running:
            try:
                item = self._act_q.get(timeout=0.3)
            except queue.Empty:
                continue
            if not item:
                continue
            # Zlej kolejne mouse_move_abs z kolejki, zeby nie bylo opoznien przy przeciaganiu
            if item.get("action") == "mouse_move_abs":
                while True:
                    try:
                        nxt = self._act_q.get_nowait()
                        if nxt and nxt.get("action") == "mouse_move_abs":
                            item = nxt
                        else:
                            if nxt:
                                self._post_action(item)
                                item = nxt
                            break
                    except queue.Empty:
                        break
            self._post_action(item)

    def _post_action(self, item):
        base = self.active_base or (self.urls[0] if self.urls else "")
        if not base:
            return
        body = json.dumps(item).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["X-AC-Token"] = self.token
        try:
            req = urllib.request.Request(base + "/api/action", data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=4.0) as r:
                raw = r.read()
            self._note_action_result(raw)
        except urllib.error.HTTPError as e:
            try:
                self._note_action_result(e.read())
            except Exception:
                pass
        except Exception:
            pass

    def _note_action_result(self, raw: bytes):
        """Pokazuje (przetlumaczony) komunikat bledu zwrocony przez zdalnego hosta."""
        try:
            data = json.loads((raw or b"{}").decode("utf-8", "replace"))
        except Exception:
            return
        if not isinstance(data, dict) or data.get("ok", True):
            return
        msg = str(data.get("message") or data.get("error") or "").strip()
        if msg:
            self._action_msg = tr_msg(msg)
            self._action_msg_until = time.time() + 5.0

    def _refresh_device_type_ui(self):
        if not self._running or not self.win.winfo_exists():
            return
        self.dev_lbl.configure(text=("📱 " if self.device_type == "android" else "🖥️ ") +
                               str(self.device.get("name") or tr("Urządzenie")))
        self._populate_bottom_bar()

    def _redraw_current(self):
        if self._last_pil is None or not self._running:
            return
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        iw, ih = self._last_pil.size
        if iw <= 0 or ih <= 0:
            return
        scale = min(cw / float(iw), ch / float(ih))
        dw = max(1, int(iw * scale))
        dh = max(1, int(ih * scale))
        x0 = (cw - dw) // 2
        y0 = (ch - dh) // 2
        self._img_rect = (x0, y0, dw, dh)
        resized = self._last_pil.resize((dw, dh), Image.BILINEAR)
        self._photo = ImageTk.PhotoImage(resized)
        self.canvas.coords(self._canvas_img_id, x0, y0)
        self.canvas.itemconfigure(self._canvas_img_id, image=self._photo)

    def _ui_tick(self):
        if not self._running or not self.win.winfo_exists():
            return
        try:
            latest = None
            while True:
                latest = self._frame_q.get_nowait()
                self._fps_cnt += 1
        except queue.Empty:
            pass
        if latest is not None:
            self._last_pil = latest
            self._redraw_current()
        now = time.time()
        if now - self._fps_t >= 1.0:
            self._fps = int(round(self._fps_cnt / max(0.01, now - self._fps_t)))
            self._fps_cnt = 0
            self._fps_t = now
        if self._status_err:
            self.status_lbl.configure(text=tr_msg(self._status_err), fg="#F87171")
        elif self._action_msg and now < self._action_msg_until:
            self.status_lbl.configure(text=self._action_msg, fg="#FBBF24")
        else:
            self.status_lbl.configure(text=tr("{q} · {fps} kl/s · {ms} ms", q=self.quality, fps=self._fps,
                                              ms=self._latency_ms), fg="#34D399")
        self.win.after(25, self._ui_tick)

    def close(self):
        self._running = False
        try:
            self.win.destroy()
        except Exception:
            pass
        if callable(self.on_close_cb):
            try:
                self.on_close_cb()
            except Exception:
                pass
