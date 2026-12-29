# -*- coding: utf-8 -*-
"""Testy jednostkowe AC Mirror: serwer HTTP, parowanie QR, LAN beacon, viewer URLs, UI i koder QR JS."""
import http.client
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "desktop"))

from server import ac_mirror_host as host
from server import lan_beacon as lb
from server import pairing as P
import ac_mirror_viewer as V


class TestPairing:
    def test_acmirror_and_acalex_roundtrip(self):
        payload, uri = P.build_pairing(8766, "acm-secret1234567890", tunnel="https://x.trycloudflare.com",
                                       device_type="android", name="Telefon-Serwer")
        assert payload is not None
        assert uri.startswith("acmirror://pair?d=")
        parsed, err = P.parse_pairing_uri(uri)
        assert err == ""
        assert parsed["name"] == "Telefon-Serwer"
        assert parsed["device_type"] == "android"
        assert parsed["port"] == 8766
        assert parsed["token"] == "acm-secret1234567890"
        assert parsed["tunnel"] == "https://x.trycloudflare.com"
        assert parsed["mode"] == "auto"

        # Rowniez acalex://pair?d= (z AC Remote Host) musi dzialac
        _, alex_uri = P.build_pairing(8765, "ac-alex1234567890", scheme="acalex", device_type="windows")
        parsed2, err2 = P.parse_pairing_uri(alex_uri)
        assert err2 == ""
        assert parsed2["port"] == 8765
        assert parsed2["token"] == "ac-alex1234567890"

    def test_expired_rejected(self):
        _, uri = P.build_pairing(8766, "acm-test", ttl_sec=-10)
        parsed, err = P.parse_pairing_uri(uri, check_expiry=True)
        assert parsed is None
        assert "wygasł" in err.lower()

    def test_qr_matrix(self):
        _, uri = P.build_pairing(8766, "acm-1234567890abcdef")
        mat = P.make_qr_matrix(uri)
        if mat is not None:
            assert len(mat) >= 21
            assert len(mat) == len(mat[0])


class TestBeaconAndUrls:
    def test_beacon_reply_and_hmac(self):
        tok = "acm-0123456789abcdef0123456789ab"
        nonce = "0123456789abcdef0123456789abcdef"
        reply = lb.build_reply(f"AC_MIRROR_DISCOVER {nonce}", "192.168.1.50:8766", tok, "android", "Old Phone")
        assert reply is not None
        parts = reply.split()
        assert parts[0] == "AC_MIRROR_HOST"
        assert parts[1] == "192.168.1.50:8766"
        assert parts[2] == "android"
        assert parts[3] == "Old_Phone"
        assert lb.verify_proof(tok, nonce, "192.168.1.50:8766", parts[4])

    def test_viewer_url_order(self):
        dev = {"mode": "auto", "ip": "192.168.1.10", "port": 8766,
               "tailscale": "100.64.0.10:8766", "tunnel": "abc.trycloudflare.com"}
        assert V.build_device_urls(dev) == [
            "http://192.168.1.10:8766",
            "http://100.64.0.10:8766",
            "https://abc.trycloudflare.com",
        ]
        assert V.build_device_urls({**dev, "mode": "tunnel"}) == ["https://abc.trycloudflare.com"]
        assert V.build_device_urls({**dev, "mode": "lan"}) == ["http://192.168.1.10:8766", "http://100.64.0.10:8766"]


class TestMirrorHttpServer:
    @classmethod
    def setup_class(cls):
        cls.token = "acm-test-token-999"
        cls._env = patch.dict(os.environ, {host.TOKEN_ENV: cls.token})
        cls._env.start()
        cls.srv = host.MirrorThreadingServer(("127.0.0.1", 0), host.ACMirrorHandler)
        cls.srv.token = cls.token
        cls.port = cls.srv.server_address[1]
        cls.th = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.th.start()
        time.sleep(0.15)

    @classmethod
    def teardown_class(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls._env.stop()

    def _url(self, p):
        return f"http://127.0.0.1:{self.port}{p}"

    def test_ping_requires_auth(self):
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(self._url("/api/ping"), timeout=5)
        assert exc.value.code == 401

    def test_ping_valid_token(self):
        req = urllib.request.Request(self._url("/api/ping"), headers={"X-AC-Token": self.token})
        with urllib.request.urlopen(req, timeout=5) as r:
            assert r.status == 200
            data = json.loads(r.read().decode("utf-8"))
            assert data["ok"] is True
            assert data["device_type"] == "windows"
            assert data["capabilities"]["stream"] is True
            assert "screen" in data

    def test_keep_alive_multiple_requests(self):
        fake_jpg = b"\xff\xd8\xff\xe0" + b"\x00" * 32 + b"\xff\xd9"
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            with patch.object(host, "capture_screen", return_value=fake_jpg):
                for _ in range(3):
                    conn.request("GET", "/api/screen?w=720&q=48", headers={"X-AC-Token": self.token, "Connection": "keep-alive"})
                    r = conn.getresponse()
                    body = r.read()
                    assert r.status == 200
                    assert body == fake_jpg
                assert conn.sock is not None
        finally:
            conn.close()

    def test_mjpeg_stream_auth_and_frames(self):
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(self._url("/api/stream?w=720&q=48&fps=14"), timeout=5)
        assert exc.value.code == 401

        fake_jpg = b"\xff\xd8\xff\xe0" + b"\x11" * 24 + b"\xff\xd9"
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            with patch.object(host, "capture_screen", return_value=fake_jpg):
                conn.request("GET", f"/api/stream?w=720&q=48&fps=30&token={self.token}")
                r = conn.getresponse()
                assert r.status == 200
                ctype = r.getheader("Content-Type") or ""
                assert "multipart/x-mixed-replace" in ctype
                assert "acmirrorframe" in ctype
                buf = b""
                for _ in range(20):
                    chunk = r.read(256)
                    if not chunk:
                        break
                    buf += chunk
                    if buf.count(b"--acmirrorframe") >= 2 and buf.count(fake_jpg) >= 2:
                        break
                assert buf.count(b"--acmirrorframe") >= 2
                assert buf.count(fake_jpg) >= 2
        finally:
            conn.close()

    def test_web_root_served(self):
        with urllib.request.urlopen(self._url("/"), timeout=5) as r:
            assert r.status == 200
            html = r.read().decode("utf-8")
            assert "AC Mirror" in html

    def test_right_click_and_touch_actions(self):
        mock_u32 = MagicMock()
        with patch.object(host, "user32", mock_u32):
            for payload in (
                {"action": "mouse_click", "params": {"button": "right", "nx": 0.5, "ny": 0.5}},
                {"action": "touch_tap", "params": {"nx": 0.3, "ny": 0.4, "long": True}},
                {"action": "touch_swipe", "params": {"x1": 0.5, "y1": 0.7, "x2": 0.5, "y2": 0.2}},
            ):
                req = urllib.request.Request(
                    self._url("/api/action"),
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json", "X-AC-Token": self.token},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as r:
                    assert r.status == 200
                    assert json.loads(r.read().decode("utf-8"))["ok"] is True
        assert mock_u32.SendInput.call_count >= 9


def test_viewer_quality_and_fps_presets():
    assert V.QUALITY_PRESETS["LITE"] == (720, 48)
    assert any(k == "10" for k, _, _ in V.FPS_PRESETS)
    assert any(k == "14" for k, _, _ in V.FPS_PRESETS)


def test_android_accessibility_manifest_contract():
    manifest = (ROOT / "app" / "src" / "main" / "AndroidManifest.xml").read_text("utf-8")
    cfg = (ROOT / "app" / "src" / "main" / "res" / "xml" / "accessibility_service_config.xml").read_text("utf-8")
    assert 'android:name=".MirrorAccessibilityService"' in manifest
    assert 'android:exported="true"' in manifest
    assert 'android:name="android.accessibilityservice"' in manifest
    assert 'android:name="android.accessibilityservice.accessibilityservice"' not in manifest
    assert 'android:canPerformGestures="true"' in cfg
    assert 'android:canRetrieveWindowContent="true"' in cfg


def test_ui_ids_and_js_syntax():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "check_ui_ids.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    if shutil.which("node"):
        for f in ("app.js", "qr_encoder.js"):
            p = ROOT / "app" / "src" / "main" / "assets" / "ui" / f
            c = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
            assert c.returncode == 0, c.stderr


@pytest.mark.skipif(not shutil.which("node"), reason="brak node")
def test_js_qr_encoder_produces_valid_svg_and_matrix():
    _, uri = P.build_pairing(8766, "acm-0123456789abcdef0123456789ab", device_type="android", name="PhoneSrv")
    js_path = str(ROOT / "app" / "src" / "main" / "assets" / "ui" / "qr_encoder.js").replace("\\", "/")
    script = f"""
    require('{js_path}');
    const m = globalThis.ACQr.makeMatrix({json.dumps(uri)});
    const svg = globalThis.ACQr.toSvg({json.dumps(uri)}, 220);
    if (!m || m.length < 21 || m.length !== m[0].length) process.exit(2);
    if (!svg.startsWith('<svg') || !svg.includes('</svg>')) process.exit(3);
    console.log(JSON.stringify({{ size: m.length, svgLen: svg.length }}));
    """
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout.strip())
    assert out["size"] >= 29
    assert out["svgLen"] > 500
