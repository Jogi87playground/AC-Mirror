# -*- coding: utf-8 -*-
"""Cloudflare Quick Tunnel dla AC Mirror — zdalny dostęp przez publiczny adres HTTPS."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(os.environ.get("AC_MIRROR_PROJECT_ROOT") or Path(__file__).resolve().parent.parent)
CLOUDFLARED_EXE = PROJECT_ROOT / "cloudflared.exe"
TUNNEL_URL_FILE = PROJECT_ROOT / "logs" / "tunnel_url.txt"
DOWNLOAD_URL = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
URL_PATTERN = re.compile(r"(https://[a-z0-9-]+\.trycloudflare\.com)")
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def find_cloudflared():
    if CLOUDFLARED_EXE.exists():
        return CLOUDFLARED_EXE
    if getattr(sys, "frozen", False):
        near_exe = Path(sys.executable).resolve().parent / "cloudflared.exe"
        if near_exe.exists():
            return near_exe
    in_path = shutil.which("cloudflared")
    if in_path:
        return Path(in_path)
    return None


def ensure_cloudflared():
    existing = find_cloudflared()
    if existing:
        print(f"[Tunel] cloudflared znaleziony: {existing}")
        return existing
    print(f"[Tunel] Pobieram cloudflared.exe z {DOWNLOAD_URL} ...")
    try:
        import urllib.request
        CLOUDFLARED_EXE.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(DOWNLOAD_URL, str(CLOUDFLARED_EXE))
        return CLOUDFLARED_EXE
    except Exception as e:
        print(f"[Tunel] Błąd pobierania cloudflared: {e}")
        return None


def run_tunnel(local_port=8766):
    exe = ensure_cloudflared()
    if not exe:
        return 1
    TUNNEL_URL_FILE.parent.mkdir(parents=True, exist_ok=True)
    TUNNEL_URL_FILE.write_text("", encoding="utf-8")
    cmd = [str(exe), "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{int(local_port)}"]
    print(f"[Tunel] Start: {' '.join(cmd)}")
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1,
        creationflags=CREATE_NO_WINDOW,
    )
    found_url = None
    try:
        for line in proc.stdout:
            line = line.rstrip()
            if line:
                print(f"[Tunel] {line}")
            m = URL_PATTERN.search(line)
            if m and found_url is None:
                found_url = m.group(1)
                TUNNEL_URL_FILE.write_text(found_url + "\n", encoding="utf-8")
                print(f"[Tunel] URL PUBLICZNY: {found_url}")
    except KeyboardInterrupt:
        pass
    finally:
        try:
            proc.terminate()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    p = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
    sys.exit(run_tunnel(p))
