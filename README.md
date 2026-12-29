<p align="center">
  <img src="logo.jpg" alt="AC Mirror Logo" width="160">
</p>

<h1 align="center">AC Mirror — Bidirectional Remote Desktop &amp; Screen Mirroring</h1>

<p align="center">
  <b>Windows ↔ Android Phone (24/7 Server) ↔ Android Tablet</b><br>
  Zero-cloud peer-to-peer screen control · 5-second QR pairing · Automatic failover <code>LAN → Tailscale → Cloudflare Tunnel</code>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.3.1-38bdf8" alt="Version 1.3.1">
  <img src="https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/Android-8.0%2B%20(API%2026%2B)-34d399" alt="Android 8.0+">
  <img src="https://img.shields.io/badge/languages-EN%20%7C%20PL%20%7C%20RU%20%7C%20ZH-c084fc" alt="Languages">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Aquarius%20Codex%20Non--Commercial-f59e0b" alt="Non-Commercial License"></a>
</p>

**Download / Pobierz / Скачать / 下载:** [GitHub Releases](https://github.com/Jogi87playground/AC-Mirror/releases/latest) &nbsp;|&nbsp; [Windows + Android (Chomikuj.pl)](https://chomikuj.pl/dev.jogin87/AC+Mirror) &nbsp;|&nbsp; **Website:** [aquariuscodex.com/ac-mirror](https://www.aquariuscodex.com/ac-mirror/)

---

## EN · Overview

**AC Mirror** is a lightweight, bidirectional remote desktop and screen-mirroring suite for **Windows PCs**, **Android smartphones**, and **Android tablets** — with no mandatory cloud accounts, no root required on Android, and instant QR code pairing.

### Key Capabilities
- **Windows → Android Phone (Server Mode):** View your phone's live screen in a desktop window and control it with your mouse (`LMB` = tap, `RMB` = long press, drag = swipe, wheel = scroll), PC keyboard, and dedicated Android hardware/navigation bar (*Back, Home, Recents, Notifications, Wake, Lock*). Ideal for repurposing a spare smartphone into a 24/7 home server node.
- **Android Tablet / Phone → Windows PC:** Full-screen remote desktop featuring **Trackpad**, **Direct Touch**, and **Touchpad-Only** (zero-bandwidth wireless trackpad) modes, instant right-click (`RMB`), two-finger pinch zoom & scroll, window dragging, text input, and Windows shortcut keys (`Ctrl+C/V/Z/A`, `Alt+Tab`, `Win+D`, `Task Manager`).
- **Android Tablet → Android Phone (Server Mode):** Turn any tablet into a multi-device command center managing both Windows workstations and Android server phones with one-tap switching.
- **Reachable From Anywhere:** Automatic route selection tries `Local Wi-Fi (LAN) → Tailscale (100.x.y.z) → Cloudflare Quick Tunnel`, plus an emergency zero-install web viewer served by every host at `http://<IP>:8766/`.
- **Multilingual UI (4 Languages):** Instant switching between **English, Polski, Русский, 中文** on both Windows and Android.

---

## PL · Opis projektu

**AC Mirror** to lekki, dwukierunkowy pulpit zdalny i lustro ekranu łączące **komputery Windows**, **telefony Android** oraz **tablety** — bez pośredniczącej chmury, bez roota na Androidzie i z błyskawicznym parowaniem przez kod QR.

### Główne możliwości
- **Windows → Telefon Android (Tryb Serwera):** podglądaj na żywo ekran telefonu na monitorze PC i steruj nim myszą (`LPM` = dotyk, `PPM` = długie przytrzymanie, przeciągnięcie = swipe, kółko = przewijanie), klawiaturą oraz paskiem przycisków Androida (*Wstecz, Home, Ostatnie, Powiadomienia, Wybudź, Zablokuj*). Idealne do zamiany starego smartfona w domowy mikro-serwer 24/7.
- **Tablet / Telefon Android → Windows PC:** pełnoekranowy pulpit zdalny z trybami **Trackpad**, **Dotyk** oraz **Sam touchpad** (bezprzewodowy gładzik 0 MB wideo), natychmiastowym prawym klikiem (`PPM`), zoomem i przewijaniem dwoma palcami oraz paskiem skrótów Windows.
- **Tablet Android → Telefon Android (Serwer):** zarządzaj wieloma komputerami i telefonami-serwerami z jednego tabletu.
- **Dostęp z każdego miejsca na świecie:** automatyczna kolejność tras `LAN → Tailscale (100.x.y.z) → Cloudflare Quick Tunnel` oraz wbudowany klient awaryjny WWW (`http://<IP>:8766/`).
- **4 języki interfejsu:** **English, Polski, Русский, 中文**.

---

## Screenshots / Zrzuty ekranu / Скриншоты / 截图

**Windows** (private data covered / dane prywatne zakryte)

| EN | PL |
|---|---|
| ![EN](docs/screenshots/windows_en.jpg) | ![PL](docs/screenshots/windows_pl.jpg) |
| **RU** | **中文** |
| ![RU](docs/screenshots/windows_ru.jpg) | ![中文](docs/screenshots/windows_zh.jpg) |

**Android** (demo data / dane pokazowe)

| | Devices / Urządzenia / Устройства / 设备 | Server Mode / Tryb Serwera / Режим сервера / 服务器模式 |
|---|---|---|
| **EN** | ![EN](docs/screenshots/android_urzadzenia_en.jpg) | ![EN](docs/screenshots/android_serwer_en.jpg) |
| **PL** | ![PL](docs/screenshots/android_urzadzenia_pl.jpg) | ![PL](docs/screenshots/android_serwer_pl.jpg) |
| **RU** | ![RU](docs/screenshots/android_urzadzenia_ru.jpg) | ![RU](docs/screenshots/android_serwer_ru.jpg) |
| **中文** | ![中文](docs/screenshots/android_urzadzenia_zh.jpg) | ![中文](docs/screenshots/android_serwer_zh.jpg) |

---

## 📚 User Guides & Usage Scenarios (HTML) / Poradniki i scenariusze

Full step-by-step manuals, 7 real-world usage scenarios, interactive setup checklists, and troubleshooting guides are located in [`docs/`](docs/README.html):

| Language | HTML Guide & Scenarios |
|---|---|
| 🏠 **Documentation Hub** | [`docs/README.html`](docs/README.html) |
| 🇬🇧 **English** | [`docs/User_Guide_EN.html`](docs/User_Guide_EN.html) |
| 🇵🇱 **Polski** | [`docs/Poradnik_PL.html`](docs/Poradnik_PL.html) |
| 🇷🇺 **Русский** | [`docs/Rukovodstvo_RU.html`](docs/Rukovodstvo_RU.html) |
| 🇨🇳 **中文** | [`docs/User_Guide_ZH.html`](docs/User_Guide_ZH.html) |

---

## 🚀 Quick Start & Building From Source

### 1. Windows (Desktop Viewer + Host)
- **Prebuilt release binary:** run `AC Mirror.exe` from [GitHub Releases](https://github.com/Jogi87playground/AC-Mirror/releases/latest) or [Chomikuj.pl](https://chomikuj.pl/dev.jogin87/AC+Mirror).
- **From this repository:** `start_ac_mirror.bat` (after installing the requirements below).
- **Run from Python 3.10+ source:**
  ```powershell
  pip install -r requirements.txt
  python desktop\ac_mirror_app.py
  ```
- **Build standalone `AC Mirror.exe`:**
  ```powershell
  desktop\build_exe.bat
  ```

### 2. Android (Client + 24/7 Server Mode APK)
- **Prebuilt APK:** install the `.apk` from [GitHub Releases](https://github.com/Jogi87playground/AC-Mirror/releases/latest) or [Chomikuj.pl](https://chomikuj.pl/dev.jogin87/AC+Mirror) (Android 8.0 / API 26+).
- **Build APK from source (JDK 17/21 + Android SDK 35):**
  ```powershell
  tools\build_apk.bat
  ```
  Output: `app/build/outputs/apk/debug/AC_Mirror_v.1.3.1.apk`.

### 3. Automated Tests
```powershell
pytest -q
```

---

## 🔒 Security Highlights
- **Constant-Time Token Verification:** Every `/api/ping`, `/api/screen`, `/api/stream`, and `/api/action` request is authenticated via `X-AC-Token` using constant-time digest comparison (`hmac.compare_digest` / `MessageDigest.isEqual`).
- **Short-Lived Pairing Codes & Instant Revocation:** QR codes and `acmirror://pair?d=...` URIs expire automatically after 10 minutes; generating a new token immediately invalidates all previous pairings.
- **100% Local Camera Scanning:** Android QR scanning runs entirely on-device via ML Kit Barcode Scanning.
- **Backward Compatibility:** Compatible with both `acmirror://pair?d=...` and `acalex://pair?d=...` (AC Remote Host).

---

## 📜 License (Open / Non-Commercial)

**AC Mirror** is open / source-available under the **[Aquarius Codex Non-Commercial License](LICENSE)**:
- ✅ **Free for personal, home, educational, and non-commercial use** (including private modifications).
- ❌ **Commercial use, business deployment, paid remote-support services, bundling, or public redistribution of modified binaries is prohibited** without a separate commercial license.
- 📧 Commercial licensing inquiries: `contact@aquariuscodex.com`
- 📦 Third-party open-source attributions: [`THIRD_PARTY_LICENSES`](THIRD_PARTY_LICENSES)

---

## 🌐 Community & Support
- 🌐 Website: [aquariuscodex.com](https://aquariuscodex.com)
- 🎵 TikTok: [@jogin87](https://www.tiktok.com/@jogin87)
- 📘 Facebook: [Aquarius Codex / Michał Chałupczak](https://www.facebook.com/profile.php?id=100024754463985)
- ☕ Support development on Ko-fi: [ko-fi.com/jogin87](https://ko-fi.com/jogin87)
