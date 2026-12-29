# -*- coding: utf-8 -*-
"""UDP LAN Beacon dla AC Mirror (port 9877 — kompatybilny z AC Remote Alex i AC Mirror).

Odpowiada na:
  * "AC_REMOTE_DISCOVER [nonce]" -> "AC_REMOTE_HOST <ip>:<port> [hmac]"
  * "AC_MIRROR_DISCOVER [nonce]" -> "AC_MIRROR_HOST <ip>:<port> <device_type> <name> [hmac]"
"""
import hashlib
import hmac
import json
import os
import re
import socket
import threading
import time
from pathlib import Path

BEACON_PORT = 9877
DISCOVER_MSGS = ("AC_REMOTE_DISCOVER", "AC_MIRROR_DISCOVER")
NONCE_RE = re.compile(r"^[0-9a-f]{32}$")
MIN_TOKEN = 16


def _get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def make_proof(token: str, nonce: str, address: str) -> str:
    return hmac.new(token.encode("utf-8"), f"{nonce} {address}".encode("utf-8"), hashlib.sha256).hexdigest()


def verify_proof(token: str, nonce: str, address: str, proof: str) -> bool:
    if not token or len(token) < MIN_TOKEN or not nonce or not proof:
        return False
    expected = make_proof(token, nonce, address)
    return hmac.compare_digest(expected, proof.strip().lower())


def build_reply(msg: str, address: str, token: str, device_type: str = "windows", name: str = ""):
    parts = msg.strip().split(" ")
    if not parts or parts[0] not in DISCOVER_MSGS or len(parts) > 2:
        return None
    nonce = parts[1] if len(parts) == 2 else ""
    if nonce and not NONCE_RE.match(nonce):
        return None
    proof = make_proof(token, nonce, address) if (nonce and len(token or "") >= MIN_TOKEN) else ""
    if parts[0] == "AC_MIRROR_DISCOVER":
        safe_name = re.sub(r"\s+", "_", (name or socket.gethostname()).strip())[:32] or "PC"
        base = f"AC_MIRROR_HOST {address} {device_type} {safe_name}"
        return f"{base} {proof}" if proof else base
    # AC_REMOTE_DISCOVER (zgodność wsteczna)
    return f"AC_REMOTE_HOST {address} {proof}" if proof else f"AC_REMOTE_HOST {address}"


class LanBeacon:
    def __init__(self, host_port=8766, token_fn=None, device_type="windows", name="", port=BEACON_PORT):
        self.host_port = int(host_port)
        self._token_fn = token_fn
        self.device_type = device_type
        self.name = name or socket.gethostname()
        self.port = port
        self._sock = None
        self._thread = None
        self._running = False

    def _token(self):
        if callable(self._token_fn):
            return str(self._token_fn() or "")
        return str(self._token_fn or "")

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._serve, name="MirrorLanBeacon", daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        try:
            if self._sock:
                self._sock.close()
        except Exception:
            pass

    def _serve(self):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except Exception:
            pass
        try:
            self._sock.bind(("0.0.0.0", self.port))
        except OSError as e:
            print(f"[LanBeacon] port {self.port} niedostepny: {e}")
            self._running = False
            return
        self._sock.settimeout(1.0)
        ip = _get_local_ip()
        print(f"[LanBeacon] UDP :{self.port} aktywny ({ip}:{self.host_port})")
        while self._running:
            try:
                data, addr = self._sock.recvfrom(512)
                msg = data.decode("utf-8", errors="ignore").strip()
                reply = build_reply(msg, f"{ip}:{self.host_port}", self._token(), self.device_type, self.name)
                if reply:
                    self._sock.sendto(reply.encode("utf-8"), addr)
            except socket.timeout:
                continue
            except Exception:
                if not self._running:
                    break


def discover_lan_hosts(timeout_sec: float = 2.0, known_tokens=None):
    """Wykrywa wszystkie hosty AC Mirror oraz AC Remote Host w sieci LAN (PC i telefony Android)."""
    import secrets as _sec
    nonce = _sec.token_hex(16)
    tokens = [t for t in (known_tokens or []) if t]
    found = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(0.35)
        for msg in (f"AC_MIRROR_DISCOVER {nonce}", f"AC_REMOTE_DISCOVER {nonce}"):
            try:
                sock.sendto(msg.encode("utf-8"), ("255.255.255.255", BEACON_PORT))
            except Exception:
                pass
        deadline = time.time() + float(timeout_sec)
        while time.time() < deadline:
            try:
                data, _addr = sock.recvfrom(512)
            except socket.timeout:
                continue
            except Exception:
                break
            raw = data.decode("utf-8", errors="ignore").strip()
            parts = raw.split()
            if len(parts) < 2:
                continue
            if parts[0] == "AC_MIRROR_HOST":
                hp = parts[1]
                if ":" not in hp:
                    continue
                ip, port_s = hp.rsplit(":", 1)
                dev_type = parts[2] if len(parts) >= 3 else "windows"
                name = parts[3].replace("_", " ") if len(parts) >= 4 else ip
                proof = parts[4] if len(parts) >= 5 else ""
                verified = any(verify_proof(t, nonce, hp, proof) for t in tokens) if proof else False
                found[hp] = {"ip": ip, "port": int(port_s), "device_type": dev_type, "name": name, "verified": verified}
            elif parts[0] == "AC_REMOTE_HOST":
                hp = parts[1]
                if ":" not in hp or hp in found:
                    continue
                ip, port_s = hp.rsplit(":", 1)
                proof = parts[2] if len(parts) >= 3 else ""
                verified = any(verify_proof(t, nonce, hp, proof) for t in tokens) if proof else False
                found[hp] = {"ip": ip, "port": int(port_s), "device_type": "windows", "name": f"PC ({ip})", "verified": verified}
    finally:
        sock.close()
    return list(found.values())
