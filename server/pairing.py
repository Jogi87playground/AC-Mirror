# -*- coding: utf-8 -*-
"""Parowanie QR i URI dla AC Mirror (kompatybilne z acmirror://pair?d=... i acalex://pair?d=...)."""
import base64
import binascii
import json
import secrets
import socket
import time

PAIR_PREFIXES = ("acmirror://pair?d=", "acalex://pair?d=")
DEFAULT_PORT = 8766
DEFAULT_TTL = 600


def detect_ips():
    ips = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127.") and ip not in ips:
            ips.insert(0, ip)
    except Exception:
        pass
    return ips


def is_tailscale_ip(ip: str) -> bool:
    parts = str(ip or "").strip().split(".")
    return len(parts) == 4 and parts[0] == "100" and parts[1].isdigit() and 64 <= int(parts[1]) <= 127


def detect_tailscale_ip() -> str:
    for ip in detect_ips():
        if is_tailscale_ip(ip):
            return ip
    return ""


def detect_lan_ip() -> str:
    ips = detect_ips()
    for ip in ips:
        if not is_tailscale_ip(ip):
            return ip
    return ips[0] if ips else "127.0.0.1"


def gen_token() -> str:
    return "acm-" + secrets.token_hex(16)


def build_pairing(port: int, token: str, tunnel: str = "", device_type: str = "windows",
                  name: str = "", ttl_sec: int = DEFAULT_TTL, scheme: str = "acmirror"):
    tok = str(token or "").strip()
    if not tok:
        return None, ""
    port = int(port or DEFAULT_PORT)
    lan = f"{detect_lan_ip()}:{port}"
    ts_ip = detect_tailscale_ip()
    ts = f"{ts_ip}:{port}" if ts_ip else None
    tun = str(tunnel or "").strip() or None
    payload = {
        "v": 1,
        "name": (name or socket.gethostname()).strip() or "PC",
        "device_type": device_type or "windows",
        "lan": lan,
        "tailscale": ts,
        "tunnel": tun,
        "token": tok,
        "exp": int(time.time()) + int(ttl_sec),
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    return payload, f"{scheme}://pair?d={b64}"


def parse_pairing_uri(uri: str, check_expiry: bool = True):
    """Dekoduje acmirror://pair?d=... lub acalex://pair?d=... Zwraca (data_dict, error_str)."""
    text = str(uri or "").strip()
    low = text.lower()
    matched = None
    for pref in PAIR_PREFIXES:
        if low.startswith(pref):
            matched = pref
            break
    if not matched:
        return None, "Nieprawidłowy adres parowania (oczekiwano acmirror://pair?d=... lub acalex://pair?d=...)."
    body = text[len(matched):].split("&", 1)[0].split("#", 1)[0].strip()
    if not body:
        return None, "Pusty kod parowania."
    body += "=" * (-len(body) % 4)
    try:
        obj = json.loads(base64.urlsafe_b64decode(body.encode("ascii")).decode("utf-8"))
    except (binascii.Error, ValueError, UnicodeDecodeError) as e:
        return None, f"Uszkodzony kod parowania: {e}"
    if not isinstance(obj, dict):
        return None, "Nieprawidłowy format JSON w kodzie parowania."
    if obj.get("v") != 1:
        return None, "Nieobsługiwana wersja kodu parowania."
    exp = obj.get("exp")
    if check_expiry:
        try:
            if int(exp) <= int(time.time()):
                return None, "Kod parowania wygasł — wygeneruj nowy."
        except (TypeError, ValueError):
            return None, "Brak ważnej daty wygaśnięcia w kodzie."
    token = str(obj.get("token") or "").strip()
    if not token:
        return None, "Kod parowania nie zawiera tokenu."
    lan = str(obj.get("lan") or "").strip()
    if not lan:
        return None, "Brak adresu LAN w kodzie parowania."
    if ":" in lan:
        host, port_s = lan.rsplit(":", 1)
    else:
        host, port_s = lan, str(DEFAULT_PORT)
    try:
        port = int(port_s)
        if not (1 <= port <= 65535):
            return None, "Nieprawidłowy port w kodzie parowania."
    except ValueError:
        return None, "Nieprawidłowy port w kodzie parowania."
    ts = str(obj.get("tailscale") or "").strip()
    tun = str(obj.get("tunnel") or "").strip()
    mode = "auto" if (ts or tun) else "lan"
    return {
        "name": str(obj.get("name") or "Urządzenie").strip(),
        "device_type": str(obj.get("device_type") or "windows").strip().lower(),
        "ip": host.strip(),
        "port": port,
        "tailscale": ts,
        "tunnel": tun,
        "token": token,
        "mode": mode,
        "exp": int(exp or 0),
    }, ""


def make_qr_matrix(text: str):
    if not text:
        return None
    try:
        import segno
        qr = segno.make(str(text), error="l")
        return [list(row) for row in qr.matrix]
    except Exception:
        return None
