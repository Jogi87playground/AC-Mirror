#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AC Mirror Host — czysty serwer pulpitu zdalnego Windows (bez komponentow AC Alex).

Endpointy (100% zgodne z protokolem AC Remote Alex + rozszerzenia AC Mirror):
  GET  /            -> wbudowany lekki klient webowy (z pytaniem o token)
  GET  /api/ping    -> {hostname, device_type:"windows", os, screen:[w,h], memory, local_ips, tailscale_ip, capabilities}
  GET  /api/screen  -> JPEG + X-Cursor, X-Screen, X-Device-Type (HTTP/1.1 Keep-Alive)
  GET  /api/stream  -> ciagly strumien MJPEG (multipart/x-mixed-replace) z regulacja w/q/fps/cursor
  POST /api/action  -> mouse_move, mouse_move_abs, mouse_click, mouse_button, mouse_scroll,
                       touch_tap, touch_swipe, type_text, key, key_combo, lock_pc, monitor_off
"""
import argparse
import ctypes
import ctypes.wintypes
import hmac
import io
import json
import os
import platform
import re
import socket
import sys
import time
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("AC_MIRROR_CONFIG_DIR") or Path(__file__).resolve().parent)
CONFIG_FILE = CONFIG_DIR / "mirror_config.json"
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8766
TOKEN_ENV = "AC_MIRROR_TOKEN"

# ---------------------------------------------------------------- Win32 SendInput
class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.wintypes.DWORD),
        ("dwMemoryLoad", ctypes.wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.wintypes.LONG),
        ("dy", ctypes.wintypes.LONG),
        ("mouseData", ctypes.wintypes.DWORD),
        ("dwFlags", ctypes.wintypes.DWORD),
        ("time", ctypes.wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.wintypes.WORD),
        ("wScan", ctypes.wintypes.WORD),
        ("dwFlags", ctypes.wintypes.DWORD),
        ("time", ctypes.wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", ctypes.wintypes.DWORD),
        ("wParamL", ctypes.wintypes.WORD),
        ("wParamH", ctypes.wintypes.WORD),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.wintypes.DWORD), ("union", INPUT_UNION)]


INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000
MOUSEEVENTF_ABSOLUTE = 0x8000
KEYEVENTF_KEYDOWN = 0x0000
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_EXTENDEDKEY = 0x0001

user32 = ctypes.windll.user32 if hasattr(ctypes, "windll") else None
kernel32 = ctypes.windll.kernel32 if hasattr(ctypes, "windll") else None

_BTN_FLAGS = {
    "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
    "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
    "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
}

_VK = {
    "enter": (0x0D, False), "esc": (0x1B, False), "space": (0x20, False),
    "backspace": (0x08, False), "tab": (0x09, False),
    "delete": (0x2E, True), "insert": (0x2D, True), "home": (0x24, True), "end": (0x23, True),
    "pgup": (0x21, True), "pgdn": (0x22, True),
    "left": (0x25, True), "up": (0x26, True), "right": (0x27, True), "down": (0x28, True),
    "ctrl": (0xA2, False), "shift": (0xA0, False), "alt": (0xA4, False), "win": (0x5B, True),
    "printscreen": (0x2C, True), "apps": (0x5D, True),
    "vol_up": (0xAF, True), "vol_down": (0xAE, True), "vol_mute": (0xAD, True),
    "media_play_pause": (0xB3, True),
}
for _i in range(1, 13):
    _VK[f"f{_i}"] = (0x6F + _i, False)
for _c in "abcdefghijklmnopqrstuvwxyz0123456789":
    _VK[_c] = (ord(_c.upper()), False)


def set_dpi_aware():
    try:
        if user32:
            user32.SetProcessDPIAware()
    except Exception:
        pass


def _clamp01(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else float(v)


def _send_input(inp):
    if user32:
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def send_mouse_move(dx, dy):
    inp = INPUT(INPUT_MOUSE)
    inp.union.mi = MOUSEINPUT(int(dx), int(dy), 0, MOUSEEVENTF_MOVE, 0, None)
    _send_input(inp)


def send_mouse_move_abs(nx, ny):
    inp = INPUT(INPUT_MOUSE)
    inp.union.mi = MOUSEINPUT(int(round(_clamp01(nx) * 65535)), int(round(_clamp01(ny) * 65535)),
                              0, MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, 0, None)
    _send_input(inp)


def send_mouse_button(button="left", down=True, nx=None, ny=None):
    if nx is not None and ny is not None:
        send_mouse_move_abs(nx, ny)
    btn = str(button or "left").strip().lower()
    dn, up = _BTN_FLAGS.get(btn, _BTN_FLAGS["left"])
    inp = INPUT(INPUT_MOUSE)
    inp.union.mi = MOUSEINPUT(0, 0, 0, dn if down else up, 0, None)
    _send_input(inp)


def send_mouse_click(button="left", nx=None, ny=None, double=False):
    btn = str(button or "left").strip().lower()
    if nx is not None and ny is not None:
        send_mouse_move_abs(nx, ny)
        time.sleep(0.015)
    hold_s = 0.035 if btn == "right" else 0.02
    for i in range(2 if double else 1):
        if i:
            time.sleep(0.06)
        send_mouse_button(btn, True)
        time.sleep(hold_s)
        send_mouse_button(btn, False)


def send_mouse_scroll(delta, horizontal=False):
    inp = INPUT(INPUT_MOUSE)
    inp.union.mi = MOUSEINPUT(0, 0, int(float(delta) * 120),
                              MOUSEEVENTF_HWHEEL if horizontal else MOUSEEVENTF_WHEEL, 0, None)
    _send_input(inp)


def send_unicode_text(text):
    for ch in str(text or ""):
        i1 = INPUT(INPUT_KEYBOARD)
        i1.union.ki = KEYBDINPUT(0, ord(ch), KEYEVENTF_UNICODE, 0, None)
        i2 = INPUT(INPUT_KEYBOARD)
        i2.union.ki = KEYBDINPUT(0, ord(ch), KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, None)
        _send_input(i1)
        time.sleep(0.008)
        _send_input(i2)


def _key_event(key_name, down):
    entry = _VK.get(str(key_name).lower())
    if entry is None:
        return False
    vk, ext = entry
    flags = (0 if down else KEYEVENTF_KEYUP) | (KEYEVENTF_EXTENDEDKEY if ext else 0)
    inp = INPUT(INPUT_KEYBOARD)
    inp.union.ki = KEYBDINPUT(vk, 0, flags, 0, None)
    _send_input(inp)
    return True


def send_key(key_name):
    k = str(key_name or "").lower()
    if k == "alt_tab":
        return send_key_combo(["alt", "tab"])
    if k not in _VK:
        return False
    _key_event(k, True)
    time.sleep(0.02)
    _key_event(k, False)
    return True


def send_key_combo(keys):
    keys = [str(k).lower() for k in (keys or [])][:5]
    if not keys or any(k not in _VK for k in keys):
        return False
    for k in keys:
        _key_event(k, True)
        time.sleep(0.02)
    for k in reversed(keys):
        _key_event(k, False)
        time.sleep(0.02)
    return True


def lock_pc():
    if user32:
        user32.LockWorkStation()


def monitor_off():
    if user32:
        user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)


def get_memory_info():
    try:
        mem = MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if kernel32 and kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            return {
                "total_gb": round(mem.ullTotalPhys / (1024 ** 3), 1),
                "available_gb": round(mem.ullAvailPhys / (1024 ** 3), 1),
                "used_percent": mem.dwMemoryLoad,
            }
    except Exception:
        pass
    return {}


def _load_screen_module():
    try:
        from server import screen_capture as mod
        return mod
    except Exception:
        pass
    try:
        import screen_capture as mod
        return mod
    except Exception:
        return None


_SCREEN = _load_screen_module()


def capture_screen(max_width=1280, quality=70, draw_cursor=True):
    if _SCREEN is not None:
        try:
            data = _SCREEN.capture_jpeg(max_width, quality, draw_cursor)
            if data:
                return data
        except Exception:
            pass
    try:
        from PIL import Image, ImageGrab
        img = ImageGrab.grab().convert("RGB")
        w, h = img.size
        if w > max_width:
            img = img.resize((int(max_width), max(1, int(h * max_width / w))), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=int(quality))
        return buf.getvalue()
    except Exception:
        return None


def screen_size():
    if _SCREEN is not None:
        return _SCREEN.screen_size()
    return 0, 0


def cursor_position():
    if _SCREEN is not None:
        return _SCREEN.cursor_pos_normalized()
    return None


def _get_ips():
    try:
        from server.pairing import detect_ips, detect_tailscale_ip
        return detect_ips(), detect_tailscale_ip()
    except Exception:
        return [], ""


# ---------------------------------------------------------------- Wbudowany podglad WWW
_WEB_HTML = """<!DOCTYPE html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AC Mirror — Podgląd WWW</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0B0F19;color:#E6EDF7;font-family:Segoe UI,sans-serif;overflow:hidden}
#bar{display:flex;gap:8px;align-items:center;padding:8px 12px;background:#131A2A;border-bottom:1px solid rgba(56,189,248,.25)}
input,button,select{background:#0F1524;color:#E6EDF7;border:1px solid rgba(56,189,248,.35);border-radius:8px;padding:6px 10px;font-size:13px}
button{cursor:pointer}button:hover{border-color:#38BDF8}
#stage{position:relative;width:100vw;height:calc(100vh - 48px);display:flex;align-items:center;justify-content:center;background:#000}
#img{max-width:100%;max-height:100%;user-select:none;-webkit-user-drag:none}
#st{margin-left:auto;font-size:12px;color:#93A3B8}
</style></head><body>
<div id="bar">
  <b>AC Mirror</b>
  <input id="tok" type="password" placeholder="Token (X-AC-Token)" size="24">
  <button id="go">Połącz</button>
  <select id="q"><option value="720,48">LITE</option><option value="960,55">SD</option><option value="1440,68" selected>HD</option><option value="1920,80">FHD</option></select>
  <select id="fps"><option value="18" selected>Std</option><option value="10">10 kl/s</option><option value="14">14 kl/s</option><option value="30">30 kl/s</option></select>
  <select id="tr"><option value="mjpeg" selected>MJPEG</option><option value="jpeg">JPEG</option></select>
  <button id="ppm">PPM</button>
  <input id="txt" placeholder="Wpisz tekst + Enter" size="20">
  <span id="st">Rozłączony</span>
</div>
<div id="stage"><img id="img" draggable="false"></div>
<script>
const $=id=>document.getElementById(id);
let tok=localStorage.getItem('acm_web_tok')||'',running=false,timer=null,url=null,drag=false;
$('tok').value=tok;
function norm(ev){const r=$('img').getBoundingClientRect();return{nx:Math.max(0,Math.min(1,(ev.clientX-r.left)/r.width)),ny:Math.max(0,Math.min(1,(ev.clientY-r.top)/r.height))};}
function act(action,params){if(!tok)return;fetch('/api/action',{method:'POST',headers:{'Content-Type':'application/json','X-AC-Token':tok},body:JSON.stringify({action,params})});}
function startStream(){
  clearTimeout(timer);if(!running)return;
  const[w,q]=$('q').value.split(','),fps=parseInt($('fps').value,10)||18;
  if($('tr').value==='mjpeg'){
    if(url){URL.revokeObjectURL(url);url=null;}
    $('img').onerror=()=>{$('st').textContent='Ponawiam MJPEG…';timer=setTimeout(startStream,1200);};
    $('img').onload=()=>{$('st').textContent='MJPEG · '+fps+' kl/s';};
    $('img').src='/api/stream?w='+w+'&q='+q+'&fps='+fps+'&cursor=1&token='+encodeURIComponent(tok)+'&_t='+Date.now();
    return;
  }
  $('img').onerror=null;$('img').onload=null;
  const delay=Math.max(15,Math.round(1000/fps)-20),t0=Date.now();
  fetch('/api/screen?w='+w+'&q='+q+'&cursor=1',{headers:{'X-AC-Token':tok}})
    .then(r=>{if(!r.ok)throw new Error('HTTP '+r.status);return r.blob();})
    .then(b=>{if(url)URL.revokeObjectURL(url);url=URL.createObjectURL(b);$('img').src=url;$('st').textContent=(Date.now()-t0)+' ms';timer=setTimeout(startStream,delay);})
    .catch(e=>{$('st').textContent=e.message;timer=setTimeout(startStream,1200);});
}
$('go').onclick=()=>{tok=$('tok').value.trim();localStorage.setItem('acm_web_tok',tok);running=true;startStream();};
$('q').onchange=$('fps').onchange=$('tr').onchange=()=>{if(running)startStream();};
$('img').oncontextmenu=e=>{e.preventDefault();const p=norm(e);act('mouse_click',{button:'right',nx:p.nx,ny:p.ny});};
$('img').onmousedown=e=>{if(e.button!==0)return;const p=norm(e);drag=true;act('mouse_button',{button:'left',down:true,nx:p.nx,ny:p.ny});};
window.onmousemove=e=>{if(!drag)return;const p=norm(e);act('mouse_move_abs',{nx:p.nx,ny:p.ny});};
window.onmouseup=e=>{if(!drag)return;drag=false;const p=norm(e);act('mouse_button',{button:'left',down:false,nx:p.nx,ny:p.ny});};
$('img').ondblclick=e=>{const p=norm(e);act('mouse_click',{button:'left',nx:p.nx,ny:p.ny,double:true});};
$('img').onwheel=e=>{e.preventDefault();act('mouse_scroll',{delta:e.deltaY>0?-2:2});};
$('ppm').onclick=()=>act('mouse_click',{button:'right'});
$('txt').onkeydown=e=>{if(e.key==='Enter'){act('type_text',{text:$('txt').value,enter:true});$('txt').value='';}};
</script></body></html>"""


# ---------------------------------------------------------------- HTTP Server
_TOKEN_QS_RE = re.compile(r"([?&]token=)[^&\s]*", re.IGNORECASE)
_MJPEG_BOUNDARY = "acmirrorframe"


class ACMirrorHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.connection.settimeout(15.0)
        except Exception:
            pass

    def log_message(self, fmt, *args):
        if len(args) >= 3:
            req_line = _TOKEN_QS_RE.sub(r"\1***", str(args[0]))
            sys.stderr.write(f"[{datetime.now().strftime('%H:%M:%S')}] {req_line} {args[1]} {args[2]}\n")
        else:
            sys.stderr.write(f"[{datetime.now().strftime('%H:%M:%S')}] {fmt % args}\n")

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-AC-Token")
        self.send_header("Access-Control-Expose-Headers", "X-Cursor, X-Screen, X-Device-Type")
        self.send_header("Access-Control-Max-Age", "600")
        super().end_headers()

    def _check_auth(self, query=None):
        _refresh_token(self.server)
        expected = getattr(self.server, "token", "")
        if not expected:
            return True
        got = self.headers.get("X-AC-Token", "")
        if not got and query:
            got = (query.get("token") or [""])[0]
        return hmac.compare_digest(got, expected)

    def _send_json(self, data, status=200):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Keep-Alive", "timeout=15, max=200")
        self.end_headers()
        self.wfile.write(raw)

    def _send_error(self, status, msg):
        self._send_json({"ok": False, "error": msg}, status)

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        route = parsed.path
        if route in ("/", "/index.html"):
            body = _WEB_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        query = urllib.parse.parse_qs(parsed.query)
        if not self._check_auth(query if route == "/api/stream" else None):
            self._send_error(401, "Unauthorized")
            return
        if route == "/api/ping":
            ips, ts_ip = _get_ips()
            sw, sh = screen_size()
            self._send_json({
                "ok": True,
                "app": "AC Mirror",
                "version": "1.3.1",
                "device_type": "windows",
                "hostname": platform.node(),
                "os": platform.platform(),
                "screen": [sw, sh],
                "memory": get_memory_info(),
                "local_ips": ips,
                "tailscale_ip": ts_ip,
                "capabilities": {"screen": True, "stream": True, "control": True, "nav_keys": False, "system": True},
                "timestamp": datetime.now().isoformat(),
            })
        elif route == "/api/screen":
            def _qi(name, default, lo, hi):
                try:
                    return max(lo, min(hi, int((query.get(name) or [default])[0])))
                except (TypeError, ValueError):
                    return default
            w = _qi("w", 1280, 320, 2560)
            q = _qi("q", 70, 20, 95)
            cur = _qi("cursor", 1, 0, 1)
            jpeg = capture_screen(w, q, bool(cur))
            if not jpeg:
                self._send_error(500, "screen capture failed")
                return
            sw, sh = screen_size()
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(jpeg)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Keep-Alive", "timeout=15, max=200")
            self.send_header("X-Device-Type", "windows")
            if sw and sh:
                self.send_header("X-Screen", f"{sw}x{sh}")
            pos = cursor_position()
            if pos:
                self.send_header("X-Cursor", "%.5f,%.5f" % pos)
            self.end_headers()
            self.wfile.write(jpeg)
        elif route == "/api/stream":
            def _qi(name, default, lo, hi):
                try:
                    return max(lo, min(hi, int((query.get(name) or [default])[0])))
                except (TypeError, ValueError):
                    return default
            w = _qi("w", 1280, 320, 2560)
            q = _qi("q", 65, 20, 95)
            cur = _qi("cursor", 1, 0, 1)
            fps = _qi("fps", 18, 2, 30)
            interval = 1.0 / float(fps)
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", f"multipart/x-mixed-replace; boundary={_MJPEG_BOUNDARY}")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("X-Device-Type", "windows")
            self.send_header("Connection", "close")
            self.end_headers()
            try:
                self.connection.settimeout(10.0)
                while not getattr(self.server, "_shutting_down", False):
                    t0 = time.monotonic()
                    jpeg = capture_screen(w, q, bool(cur))
                    if not jpeg:
                        time.sleep(0.15)
                        continue
                    part_hdr = (
                        f"--{_MJPEG_BOUNDARY}\r\n"
                        f"Content-Type: image/jpeg\r\n"
                        f"Content-Length: {len(jpeg)}\r\n\r\n"
                    ).encode("ascii")
                    self.wfile.write(part_hdr)
                    self.wfile.write(jpeg)
                    self.wfile.write(b"\r\n")
                    self.wfile.flush()
                    rem = interval - (time.monotonic() - t0)
                    if rem > 0.002:
                        time.sleep(rem)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
        else:
            self._send_error(404, f"Not found: {route}")

    def do_POST(self):
        if not self._check_auth():
            self._send_error(401, "Unauthorized")
            return
        if self.path != "/api/action":
            self._send_error(404, f"Not found: {self.path}")
            return
        cl = int(self.headers.get("Content-Length", 0))
        if cl <= 0:
            self._send_error(400, "Empty body")
            return
        try:
            body = json.loads(self.rfile.read(cl).decode("utf-8"))
        except Exception as e:
            self._send_error(400, f"JSON error: {e}")
            return
        action = str(body.get("action") or "").strip()
        p = body.get("params") or {}
        try:
            nx = float(p["nx"]) if p.get("nx") is not None else None
            ny = float(p["ny"]) if p.get("ny") is not None else None
            if action == "mouse_move":
                send_mouse_move(int(p.get("dx", 0)), int(p.get("dy", 0)))
            elif action == "mouse_move_abs":
                if nx is None or ny is None:
                    self._send_error(400, "nx/ny required")
                    return
                send_mouse_move_abs(nx, ny)
            elif action == "mouse_click":
                send_mouse_click(p.get("button", "left"), nx, ny, bool(p.get("double", False)))
            elif action == "mouse_button":
                send_mouse_button(p.get("button", "left"), bool(p.get("down", True)), nx, ny)
            elif action == "mouse_scroll":
                send_mouse_scroll(float(p.get("delta", 0)), bool(p.get("horizontal", False)))
            elif action == "touch_tap":
                btn = "right" if p.get("long") else "left"
                send_mouse_click(btn, nx, ny, bool(p.get("double", False)))
            elif action == "touch_swipe":
                x1, y1 = float(p.get("x1", 0.5)), float(p.get("y1", 0.5))
                x2, y2 = float(p.get("x2", 0.5)), float(p.get("y2", 0.5))
                send_mouse_button("left", True, x1, y1)
                time.sleep(0.03)
                send_mouse_move_abs(x2, y2)
                time.sleep(0.03)
                send_mouse_button("left", False, x2, y2)
            elif action == "type_text":
                send_unicode_text(p.get("text", ""))
                if p.get("enter", False):
                    time.sleep(0.04)
                    send_key("enter")
            elif action == "key":
                if not send_key(p.get("key", "")):
                    self._send_error(400, f"Unknown key: {p.get('key')}")
                    return
            elif action == "key_combo":
                if not send_key_combo(p.get("keys") or []):
                    self._send_error(400, "Unknown key in combo")
                    return
            elif action == "lock_pc":
                lock_pc()
            elif action == "monitor_off":
                monitor_off()
            else:
                self._send_error(400, f"Unknown action: {action}")
                return
            self._send_json({"ok": True, "action": action})
        except Exception as e:
            self._send_error(500, f"action error: {e}")


class MirrorThreadingServer(ThreadingHTTPServer):
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True
    _shutting_down = False

    def shutdown(self):
        self._shutting_down = True
        super().shutdown()


def load_or_generate_token():
    env_t = os.environ.get(TOKEN_ENV)
    if env_t:
        return env_t.strip()
    if CONFIG_FILE.exists():
        try:
            t = str(json.loads(CONFIG_FILE.read_text("utf-8")).get("token") or "").strip()
            if t:
                return t
        except Exception:
            pass
    import secrets
    t = "acm-" + secrets.token_hex(16)
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps({"token": t, "created": datetime.now().isoformat()}, indent=2), "utf-8")
    return t


_TOKEN_MTIME = [0.0]


def _refresh_token(srv):
    if os.environ.get(TOKEN_ENV):
        return
    try:
        mt = CONFIG_FILE.stat().st_mtime
    except OSError:
        return
    if mt == _TOKEN_MTIME[0]:
        return
    _TOKEN_MTIME[0] = mt
    try:
        t = str(json.loads(CONFIG_FILE.read_text("utf-8")).get("token") or "").strip()
        if t:
            srv.token = t
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser(description="AC Mirror Host")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--host", default=DEFAULT_HOST)
    args = ap.parse_args()
    set_dpi_aware()
    token = load_or_generate_token()
    srv = MirrorThreadingServer((args.host, args.port), ACMirrorHandler)
    srv.token = token
    print(f"AC Mirror Host v1.3.1 — {platform.node()} :{args.port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()


if __name__ == "__main__":
    main()
