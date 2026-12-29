# -*- coding: utf-8 -*-
"""Wielojezycznosc interfejsu AC Mirror Desktop (en / pl / ru / zh).

Klucze slownika to ORYGINALNE polskie teksty zrodlowe. tr() zwraca tlumaczenie dla
biezacego jezyka, a gdy go brak - tekst polski. Teksty z polami uzywaja str.format:
    tr("Port {port} jest zajety.", port=8766)
"""
from __future__ import annotations

import locale
import os

LANGS = {"en": "English", "pl": "Polski", "ru": "Русский", "zh": "中文"}
SOURCE_LANG = "pl"

_current = "en"


def set_lang(code: str) -> str:
    global _current
    code = str(code or "").strip().lower()
    _current = code if code in LANGS else "en"
    return _current


def get_lang() -> str:
    return _current


def _map_code(raw: str) -> str:
    raw = str(raw or "").strip().lower().replace("-", "_")
    if raw.startswith("pl") or raw.startswith("polish"):
        return "pl"
    if raw.startswith("ru") or raw.startswith("russian"):
        return "ru"
    if raw.startswith("zh") or raw.startswith("chinese"):
        return "zh"
    return "en"


def detect_default_lang() -> str:
    """Jezyk interfejsu Windows (GetUserDefaultUILanguage) -> pl/ru/zh, w przeciwnym razie en."""
    if os.name == "nt":
        try:
            import ctypes
            langid = int(ctypes.windll.kernel32.GetUserDefaultUILanguage())
            primary = langid & 0x3FF
            return {0x15: "pl", 0x19: "ru", 0x04: "zh"}.get(primary, "en")
        except Exception:
            pass
    for getter in (lambda: locale.getlocale()[0], lambda: os.environ.get("LANG", "")):
        try:
            val = getter()
            if val:
                return _map_code(val)
        except Exception:
            pass
    return "en"


def tr(pl_text: str, **fmt) -> str:
    """Tlumaczy tekst polski na biezacy jezyk (fallback: tekst polski); obsluguje str.format(**fmt)."""
    text = pl_text
    if _current != SOURCE_LANG:
        entry = TRANSLATIONS.get(pl_text)
        if entry:
            text = entry.get(_current) or pl_text
    if fmt:
        try:
            return text.format(**fmt)
        except Exception:
            try:
                return pl_text.format(**fmt)
            except Exception:
                return text
    return text


# Komunikaty dynamiczne (prefiks + reszta), np. z server/pairing.py
_DYNAMIC_PREFIXES = (
    ("Uszkodzony kod parowania: ", "Uszkodzony kod parowania: {e}"),
)


def tr_msg(msg) -> str:
    """Tlumaczy gotowy komunikat (np. blad z serwera/hosta). Nieznane teksty zwraca bez zmian."""
    s = str(msg or "")
    if not s or _current == SOURCE_LANG:
        return s
    if s in TRANSLATIONS:
        return tr(s)
    for prefix, key in _DYNAMIC_PREFIXES:
        if s.startswith(prefix):
            return tr(key, e=s[len(prefix):])
    return s


TRANSLATIONS: dict[str, dict[str, str]] = {
    # ---------------------------------------------------------------- okno glowne
    "AC Mirror — Dwukierunkowy Pulpit Zdalny": {
        "en": "AC Mirror — Two-Way Remote Desktop",
        "ru": "AC Mirror — Двусторонний удалённый рабочий стол",
        "zh": "AC Mirror — 双向远程桌面",
    },
    "Dwukierunkowy Pulpit Zdalny (Windows ↔ Android ↔ Tablet)": {
        "en": "Two-Way Remote Desktop (Windows ↔ Android ↔ Tablet)",
        "ru": "Двусторонний удалённый рабочий стол (Windows ↔ Android ↔ планшет)",
        "zh": "双向远程桌面（Windows ↔ Android ↔ 平板）",
    },
    "Host: Zatrzymany": {"en": "Host: Stopped", "ru": "Хост: остановлен", "zh": "主机：已停止"},
    "Host działa :{port}": {"en": "Host running :{port}", "ru": "Хост работает :{port}", "zh": "主机运行中 :{port}"},
    "Host uruchamia się…": {"en": "Host starting…", "ru": "Хост запускается…", "zh": "主机正在启动…"},
    "AC Mirror — Host działa :{port}": {
        "en": "AC Mirror — Host running :{port}",
        "ru": "AC Mirror — Хост работает :{port}",
        "zh": "AC Mirror — 主机运行中 :{port}",
    },
    "AC Mirror — Host zatrzymany": {
        "en": "AC Mirror — Host stopped",
        "ru": "AC Mirror — Хост остановлен",
        "zh": "AC Mirror — 主机已停止",
    },
    "Język:": {"en": "Language:", "ru": "Язык:", "zh": "语言："},
    "Wsparcie": {"en": "Support", "ru": "Поддержка", "zh": "支持"},
    "Język został zmieniony. Uruchomić ponownie AC Mirror teraz, aby zastosować zmiany?": {
        "en": "The language has been changed. Restart AC Mirror now to apply the change?",
        "ru": "Язык изменён. Перезапустить AC Mirror сейчас, чтобы применить изменения?",
        "zh": "语言已更改。是否立即重新启动 AC Mirror 以应用更改？",
    },
    "Język zostanie zastosowany po ponownym uruchomieniu aplikacji.": {
        "en": "The new language will be applied the next time the app starts.",
        "ru": "Новый язык будет применён после перезапуска приложения.",
        "zh": "新语言将在下次启动应用时生效。",
    },
    # ---------------------------------------------------------------- wsparcie
    "Społeczność i wsparcie": {"en": "Community & Support", "ru": "Сообщество и поддержка", "zh": "社区与支持"},
    "Dziękujemy za korzystanie z AC Mirror! Odwiedź nas i wesprzyj rozwój projektu:": {
        "en": "Thank you for using AC Mirror! Visit us and support the project's development:",
        "ru": "Спасибо, что пользуетесь AC Mirror! Заходите к нам и поддержите развитие проекта:",
        "zh": "感谢您使用 AC Mirror！欢迎访问我们并支持项目的发展：",
    },
    "Strona WWW": {"en": "Website", "ru": "Веб-сайт", "zh": "网站"},
    "TikTok": {"en": "TikTok", "ru": "TikTok", "zh": "TikTok"},
    "Facebook": {"en": "Facebook", "ru": "Facebook", "zh": "Facebook"},
    "Wsparcie (Ko-fi)": {"en": "Support (Ko-fi)", "ru": "Поддержать (Ko-fi)", "zh": "支持我们 (Ko-fi)"},
    "Zamknij": {"en": "Close", "ru": "Закрыть", "zh": "关闭"},
    # ---------------------------------------------------------------- zakladka urzadzen
    "📱 Urządzenia (Podgląd i Sterowanie)": {
        "en": "📱 Devices (View & Control)",
        "ru": "📱 Устройства (просмотр и управление)",
        "zh": "📱 设备（查看与控制）",
    },
    "Zarządzaj zdalnymi telefonami (serwer) oraz innymi komputerami Windows. "
    "Dwuklik na urządzeniu otwiera zdalny podgląd i pełne sterowanie.": {
        "en": "Manage remote phones (server) and other Windows computers. "
              "Double-click a device to open the remote view with full control.",
        "ru": "Управляйте удалёнными телефонами (сервер) и другими компьютерами Windows. "
              "Двойной щелчок по устройству открывает удалённый просмотр и полное управление.",
        "zh": "管理远程手机（服务器）和其他 Windows 电脑。双击设备即可打开远程画面并完全控制。",
    },
    "Typ": {"en": "Type", "ru": "Тип", "zh": "类型"},
    "Nazwa": {"en": "Name", "ru": "Имя", "zh": "名称"},
    "Tunel Cloudflare": {"en": "Cloudflare Tunnel", "ru": "Туннель Cloudflare", "zh": "Cloudflare 隧道"},
    "Tryb": {"en": "Mode", "ru": "Режим", "zh": "模式"},
    "▶ Połącz i steruj": {"en": "▶ Connect & control", "ru": "▶ Подключить и управлять", "zh": "▶ 连接并控制"},
    "📋 Wklej kod QR / URI": {"en": "📋 Paste QR code / URI", "ru": "📋 Вставить QR-код / URI", "zh": "📋 粘贴二维码 / URI"},
    "➕ Dodaj ręcznie": {"en": "➕ Add manually", "ru": "➕ Добавить вручную", "zh": "➕ 手动添加"},
    "✏ Edytuj": {"en": "✏ Edit", "ru": "✏ Изменить", "zh": "✏ 编辑"},
    "🔎 Znajdź w LAN": {"en": "🔎 Find on LAN", "ru": "🔎 Найти в LAN", "zh": "🔎 在局域网中查找"},
    "🔌 Testuj": {"en": "🔌 Test", "ru": "🔌 Проверить", "zh": "🔌 测试"},
    "🗑 Usuń": {"en": "🗑 Remove", "ru": "🗑 Удалить", "zh": "🗑 删除"},
    "Jak połączyć się z każdego miejsca na świecie?": {
        "en": "How to connect from anywhere in the world?",
        "ru": "Как подключиться из любой точки мира?",
        "zh": "如何从世界任何地方连接？",
    },
    "1. Telefon-serwer + Tablet + Windows: zainstaluj bezpłatny Tailscale na wszystkich urządzeniach — "
    "AC Mirror automatycznie wykrywa adresy 100.x.y.z i wpisuje je do kodu QR (działa dwukierunkowo z każdego miejsca na świecie!).\n"
    "2. Alternatywnie dla Windows: w zakładce 'Udostępnij ten PC' włącz Cloudflare Tunnel (publiczny URL https://...trycloudflare.com).\n"
    "3. W sieci domowej Wi-Fi kliknij 'Znajdź w LAN' lub zeskanuj kod QR.": {
        "en": "1. Server phone + tablet + Windows: install the free Tailscale on all devices — "
              "AC Mirror automatically detects 100.x.y.z addresses and embeds them in the QR code (works both ways from anywhere in the world!).\n"
              "2. Alternatively for Windows: on the 'Share this PC' tab enable Cloudflare Tunnel (public URL https://...trycloudflare.com).\n"
              "3. On your home Wi-Fi network click 'Find on LAN' or scan the QR code.",
        "ru": "1. Телефон-сервер + планшет + Windows: установите бесплатный Tailscale на все устройства — "
              "AC Mirror автоматически определяет адреса 100.x.y.z и добавляет их в QR-код (работает в обе стороны из любой точки мира!).\n"
              "2. Альтернатива для Windows: на вкладке «Открыть доступ к этому ПК» включите Cloudflare Tunnel (публичный URL https://...trycloudflare.com).\n"
              "3. В домашней сети Wi-Fi нажмите «Найти в LAN» или отсканируйте QR-код.",
        "zh": "1. 服务器手机 + 平板 + Windows：在所有设备上安装免费的 Tailscale —— "
              "AC Mirror 会自动检测 100.x.y.z 地址并写入二维码（可在世界任何地方双向使用！）。\n"
              "2. Windows 的替代方案：在“共享此电脑”选项卡中启用 Cloudflare 隧道（公共网址 https://...trycloudflare.com）。\n"
              "3. 在家庭 Wi-Fi 网络中，点击“在局域网中查找”或扫描二维码。",
    },
    # ---------------------------------------------------------------- zakladka host
    "🖥️ Udostępnij ten PC (Host + Kod QR)": {
        "en": "🖥️ Share this PC (Host + QR code)",
        "ru": "🖥️ Открыть доступ к этому ПК (хост + QR-код)",
        "zh": "🖥️ 共享此电脑（主机 + 二维码）",
    },
    "Kod QR do parowania": {"en": "Pairing QR code", "ru": "QR-код для сопряжения", "zh": "配对二维码"},
    "Połączenie serwera PC": {"en": "PC server connection", "ru": "Подключение сервера ПК", "zh": "电脑服务器连接"},
    "IP (bind):": {"en": "IP (bind):", "ru": "IP (привязка):", "zh": "IP（绑定）："},
    "Port HTTP:": {"en": "HTTP port:", "ru": "HTTP-порт:", "zh": "HTTP 端口："},
    "Pokaż": {"en": "Show", "ru": "Показать", "zh": "显示"},
    "Losuj": {"en": "Generate", "ru": "Создать", "zh": "随机生成"},
    "Usługi i zdalny dostęp": {"en": "Services & remote access", "ru": "Службы и удалённый доступ", "zh": "服务与远程访问"},
    "Beacon LAN (UDP {port}) — wykrywanie w sieci lokalnej": {
        "en": "LAN beacon (UDP {port}) — discovery on the local network",
        "ru": "LAN-маяк (UDP {port}) — обнаружение в локальной сети",
        "zh": "局域网信标（UDP {port}）—— 在本地网络中被发现",
    },
    "Cloudflare Tunnel (publiczny adres HTTPS, bez Tailscale)": {
        "en": "Cloudflare Tunnel (public HTTPS address, no Tailscale needed)",
        "ru": "Cloudflare Tunnel (публичный HTTPS-адрес, без Tailscale)",
        "zh": "Cloudflare 隧道（公共 HTTPS 地址，无需 Tailscale）",
    },
    "Autostart Windows (start w zasobniku + uruchom serwer)": {
        "en": "Start with Windows (start in tray + run server)",
        "ru": "Автозапуск с Windows (в трее + запуск сервера)",
        "zh": "随 Windows 启动（在托盘中启动并运行服务器）",
    },
    "Minimalizuj do zasobnika przy starcie": {
        "en": "Minimize to tray on startup",
        "ru": "Сворачивать в трей при запуске",
        "zh": "启动时最小化到托盘",
    },
    "Wykryty tunel:": {"en": "Detected tunnel:", "ru": "Обнаруженный туннель:", "zh": "检测到的隧道："},
    "Kopiuj": {"en": "Copy", "ru": "Копировать", "zh": "复制"},
    "Adresy tego komputera": {"en": "This computer's addresses", "ru": "Адреса этого компьютера", "zh": "本机地址"},
    "▶ START Host": {"en": "▶ START Host", "ru": "▶ ЗАПУСК хоста", "zh": "▶ 启动主机"},
    "⏹ STOP": {"en": "⏹ STOP", "ru": "⏹ СТОП", "zh": "⏹ 停止"},
    "↻ Restart": {"en": "↻ Restart", "ru": "↻ Перезапуск", "zh": "↻ 重启"},
    "💾 Zapisz": {"en": "💾 Save", "ru": "💾 Сохранить", "zh": "💾 保存"},
    "Firewall": {"en": "Firewall", "ru": "Брандмауэр", "zh": "防火墙"},
    "Skrót Menu Start": {"en": "Start Menu shortcut", "ru": "Ярлык в меню «Пуск»", "zh": "开始菜单快捷方式"},
    "Zeskanuj w aplikacji Android\nAC Mirror lub AC Remote Alex:": {
        "en": "Scan with the Android app\nAC Mirror or AC Remote Alex:",
        "ru": "Отсканируйте в приложении Android\nAC Mirror или AC Remote Alex:",
        "zh": "请使用 Android 应用扫描\nAC Mirror 或 AC Remote Alex：",
    },
    "📋 Kopiuj adres parowania": {"en": "📋 Copy pairing address", "ru": "📋 Копировать адрес сопряжения", "zh": "📋 复制配对地址"},
    "↻ Odśwież kod QR": {"en": "↻ Refresh QR code", "ru": "↻ Обновить QR-код", "zh": "↻ 刷新二维码"},
    "🔑 Nowy token + QR": {"en": "🔑 New token + QR", "ru": "🔑 Новый токен + QR", "zh": "🔑 新令牌 + 二维码"},
    "📜 Logi": {"en": "📜 Logs", "ru": "📜 Журнал", "zh": "📜 日志"},
    "Wygenerowano nowy token serwera.": {
        "en": "A new server token has been generated.",
        "ru": "Создан новый токен сервера.",
        "zh": "已生成新的服务器令牌。",
    },
    "TUNEL: {url}": {"en": "TUNNEL: {url}", "ru": "ТУННЕЛЬ: {url}", "zh": "隧道：{url}"},
    "Podgląd WWW: http://127.0.0.1:{port}/": {
        "en": "Web view: http://127.0.0.1:{port}/",
        "ru": "Веб-просмотр: http://127.0.0.1:{port}/",
        "zh": "网页查看：http://127.0.0.1:{port}/",
    },
    "Tunel Cloudflare: aktywny": {"en": "Cloudflare Tunnel: active", "ru": "Туннель Cloudflare: активен", "zh": "Cloudflare 隧道：已启用"},
    "Brak modułu 'segno'.\nUżyj 'Kopiuj adres parowania'.": {
        "en": "The 'segno' module is missing.\nUse 'Copy pairing address'.",
        "ru": "Модуль 'segno' отсутствует.\nИспользуйте «Копировать адрес сопряжения».",
        "zh": "缺少“segno”模块。\n请使用“复制配对地址”。",
    },
    "Kod ważny: {mm:02d}:{ss:02d}": {
        "en": "Code valid: {mm:02d}:{ss:02d}",
        "ru": "Код действителен: {mm:02d}:{ss:02d}",
        "zh": "二维码有效期：{mm:02d}:{ss:02d}",
    },
    "Kod wygasł — kliknij Odśwież": {
        "en": "Code expired — click Refresh",
        "ru": "Код истёк — нажмите «Обновить»",
        "zh": "二维码已过期 —— 请点击刷新",
    },
    "Skopiowano adres parowania (acmirror://pair?d=...).": {
        "en": "Pairing address copied (acmirror://pair?d=...).",
        "ru": "Адрес сопряжения скопирован (acmirror://pair?d=...).",
        "zh": "已复制配对地址（acmirror://pair?d=...）。",
    },
    "Skopiowano URL tunelu: {url}": {
        "en": "Tunnel URL copied: {url}",
        "ru": "URL туннеля скопирован: {url}",
        "zh": "已复制隧道网址：{url}",
    },
    # ---------------------------------------------------------------- urzadzenia / dialogi
    "Urządzenie": {"en": "Device", "ru": "Устройство", "zh": "设备"},
    "Telefon-Serwer": {"en": "Server-Phone", "ru": "Телефон-сервер", "zh": "服务器手机"},
    "Parowanie przez adres QR": {"en": "Pairing via QR address", "ru": "Сопряжение по QR-адресу", "zh": "通过二维码地址配对"},
    "Wklej adres parowania skopiowany z telefonu (AC Mirror) lub komputera (acmirror://pair?d=... / acalex://pair?d=...):": {
        "en": "Paste the pairing address copied from the phone (AC Mirror) or computer (acmirror://pair?d=... / acalex://pair?d=...):",
        "ru": "Вставьте адрес сопряжения, скопированный с телефона (AC Mirror) или компьютера (acmirror://pair?d=... / acalex://pair?d=...):",
        "zh": "粘贴从手机（AC Mirror）或电脑复制的配对地址（acmirror://pair?d=... / acalex://pair?d=...）：",
    },
    "Dodano urządzenie przez parowanie: {name} ({type})": {
        "en": "Device added via pairing: {name} ({type})",
        "ru": "Устройство добавлено через сопряжение: {name} ({type})",
        "zh": "已通过配对添加设备：{name}（{type}）",
    },
    "Dodano urządzenie: {name}\nKliknij 'Połącz i steruj'.": {
        "en": "Device added: {name}\nClick 'Connect & control'.",
        "ru": "Устройство добавлено: {name}\nНажмите «Подключить и управлять».",
        "zh": "已添加设备：{name}\n请点击“连接并控制”。",
    },
    "Edytuj urządzenie": {"en": "Edit device", "ru": "Изменить устройство", "zh": "编辑设备"},
    "Dodaj urządzenie": {"en": "Add device", "ru": "Добавить устройство", "zh": "添加设备"},
    "Nazwa urządzenia:": {"en": "Device name:", "ru": "Имя устройства:", "zh": "设备名称："},
    "Tailscale IP:port (opcjonalnie):": {
        "en": "Tailscale IP:port (optional):",
        "ru": "Tailscale IP:порт (необязательно):",
        "zh": "Tailscale IP:端口（可选）：",
    },
    "URL tunelu (opcjonalnie):": {"en": "Tunnel URL (optional):", "ru": "URL туннеля (необязательно):", "zh": "隧道网址（可选）："},
    "Typ urządzenia:": {"en": "Device type:", "ru": "Тип устройства:", "zh": "设备类型："},
    "Tryb połączenia:": {"en": "Connection mode:", "ru": "Режим подключения:", "zh": "连接模式："},
    "Nieprawidłowy port.": {"en": "Invalid port.", "ru": "Неверный порт.", "zh": "端口无效。"},
    "Zapisz": {"en": "Save", "ru": "Сохранить", "zh": "保存"},
    "Anuluj": {"en": "Cancel", "ru": "Отмена", "zh": "取消"},
    "Zaznacz urządzenie na liście.": {
        "en": "Select a device in the list.",
        "ru": "Выберите устройство в списке.",
        "zh": "请在列表中选择一个设备。",
    },
    "Usunąć '{name}' z listy?": {
        "en": "Remove '{name}' from the list?",
        "ru": "Удалить «{name}» из списка?",
        "zh": "要从列表中删除“{name}”吗？",
    },
    "Szukam urządzeń AC Mirror / AC Remote Host w LAN (UDP {port})…": {
        "en": "Searching for AC Mirror / AC Remote Host devices on the LAN (UDP {port})…",
        "ru": "Поиск устройств AC Mirror / AC Remote Host в LAN (UDP {port})…",
        "zh": "正在局域网中搜索 AC Mirror / AC Remote Host 设备（UDP {port}）…",
    },
    "Nie znaleziono urządzeń w LAN.": {
        "en": "No devices found on the LAN.",
        "ru": "Устройства в LAN не найдены.",
        "zh": "未在局域网中找到设备。",
    },
    "Nie znaleziono innych urządzeń AC Mirror w sieci LAN.": {
        "en": "No other AC Mirror devices were found on the LAN.",
        "ru": "Другие устройства AC Mirror в сети LAN не найдены.",
        "zh": "未在局域网中找到其他 AC Mirror 设备。",
    },
    "Wykryto {n} urządzeń w LAN (nowych: {added}).": {
        "en": "Detected {n} device(s) on the LAN (new: {added}).",
        "ru": "Обнаружено устройств в LAN: {n} (новых: {added}).",
        "zh": "在局域网中检测到 {n} 台设备（新增：{added}）。",
    },
    "Znaleziono w LAN: {n} (dodano nowych: {added}).\n"
    "Upewnij się, że nowe urządzenie ma wpisany Token (Edytuj albo Wklej kod QR).": {
        "en": "Found on the LAN: {n} (newly added: {added}).\n"
              "Make sure the new device has its Token set (Edit or Paste QR code).",
        "ru": "Найдено в LAN: {n} (добавлено новых: {added}).\n"
              "Убедитесь, что для нового устройства указан токен («Изменить» или «Вставить QR-код»).",
        "zh": "在局域网中找到：{n}（新增：{added}）。\n"
              "请确保新设备已填写令牌（编辑或粘贴二维码）。",
    },
    "Testuję połączenie z {name}…": {
        "en": "Testing connection to {name}…",
        "ru": "Проверка подключения к {name}…",
        "zh": "正在测试与 {name} 的连接…",
    },
    "OK: {name} przez {base} ({dt}, ekran {scr})": {
        "en": "OK: {name} via {base} ({dt}, screen {scr})",
        "ru": "OK: {name} через {base} ({dt}, экран {scr})",
        "zh": "成功：{name}，经由 {base}（{dt}，屏幕 {scr}）",
    },
    "Połączenie OK!\nAdres: {base}\nHost: {host}\nTyp: {dt}\nEkran: {scr}": {
        "en": "Connection OK!\nAddress: {base}\nHost: {host}\nType: {dt}\nScreen: {scr}",
        "ru": "Подключение установлено!\nАдрес: {base}\nХост: {host}\nТип: {dt}\nЭкран: {scr}",
        "zh": "连接成功！\n地址：{base}\n主机：{host}\n类型：{dt}\n屏幕：{scr}",
    },
    "Test {name} nieudany: {err}": {
        "en": "Test of {name} failed: {err}",
        "ru": "Проверка {name} не удалась: {err}",
        "zh": "{name} 测试失败：{err}",
    },
    "Błąd połączenia:\n{err}": {"en": "Connection error:\n{err}", "ru": "Ошибка подключения:\n{err}", "zh": "连接错误：\n{err}"},
    "Zaznacz urządzenie na liście, aby otworzyć podgląd.": {
        "en": "Select a device in the list to open the remote view.",
        "ru": "Выберите устройство в списке, чтобы открыть просмотр.",
        "zh": "请在列表中选择设备以打开远程画面。",
    },
    "Otwieram podgląd: {name} ({dt})": {
        "en": "Opening remote view: {name} ({dt})",
        "ru": "Открываю просмотр: {name} ({dt})",
        "zh": "正在打开远程画面：{name}（{dt}）",
    },
    # ---------------------------------------------------------------- procesy / logi
    "Start {kind} (PID {pid})": {"en": "Started {kind} (PID {pid})", "ru": "Запуск {kind} (PID {pid})", "zh": "已启动 {kind}（PID {pid}）"},
    "Proces {kind} zakończony (kod {rc})": {
        "en": "Process {kind} exited (code {rc})",
        "ru": "Процесс {kind} завершён (код {rc})",
        "zh": "进程 {kind} 已退出（代码 {rc}）",
    },
    "Zatrzymano {kind} (PID {pid})": {"en": "Stopped {kind} (PID {pid})", "ru": "Остановлен {kind} (PID {pid})", "zh": "已停止 {kind}（PID {pid}）"},
    "Port {port} jest zajęty — zmień port albo zatrzymaj poprzednią instancję.": {
        "en": "Port {port} is in use — change the port or stop the previous instance.",
        "ru": "Порт {port} занят — измените порт или остановите предыдущий экземпляр.",
        "zh": "端口 {port} 已被占用 —— 请更换端口或停止之前的实例。",
    },
    "Port {port} jest zajęty.": {"en": "Port {port} is in use.", "ru": "Порт {port} занят.", "zh": "端口 {port} 已被占用。"},
    "Ustawienia zapisane.": {"en": "Settings saved.", "ru": "Настройки сохранены.", "zh": "设置已保存。"},
    "Firewall port {port}:\n{msg}": {
        "en": "Firewall port {port}:\n{msg}",
        "ru": "Брандмауэр, порт {port}:\n{msg}",
        "zh": "防火墙端口 {port}：\n{msg}",
    },
    "Wykryto URL tunelu: {url}": {"en": "Tunnel URL detected: {url}", "ru": "Обнаружен URL туннеля: {url}", "zh": "检测到隧道网址：{url}"},
    "Ikona w zasobniku niedostępna: {e}": {
        "en": "Tray icon unavailable: {e}",
        "ru": "Значок в трее недоступен: {e}",
        "zh": "托盘图标不可用：{e}",
    },
    "AC Mirror działa w tle": {"en": "AC Mirror is running in the background", "ru": "AC Mirror работает в фоне", "zh": "AC Mirror 正在后台运行"},
    "Kliknij ikonę przy zegarze, aby otworzyć okno.": {
        "en": "Click the icon next to the clock to open the window.",
        "ru": "Нажмите значок рядом с часами, чтобы открыть окно.",
        "zh": "点击时钟旁的图标即可打开窗口。",
    },
    # ---------------------------------------------------------------- autostart / skrot
    "Autostart działa tylko na Windows.": {
        "en": "Autostart works only on Windows.",
        "ru": "Автозапуск работает только в Windows.",
        "zh": "开机自启仅适用于 Windows。",
    },
    "Autostart włączony.": {"en": "Autostart enabled.", "ru": "Автозапуск включён.", "zh": "已启用开机自启。"},
    "Autostart wyłączony.": {"en": "Autostart disabled.", "ru": "Автозапуск выключен.", "zh": "已禁用开机自启。"},
    "Błąd autostartu: {e}": {"en": "Autostart error: {e}", "ru": "Ошибка автозапуска: {e}", "zh": "开机自启错误：{e}"},
    "Dostępne tylko na Windows.": {"en": "Available only on Windows.", "ru": "Доступно только в Windows.", "zh": "仅适用于 Windows。"},
    "Utworzono skrót: {lnk}": {"en": "Shortcut created: {lnk}", "ru": "Ярлык создан: {lnk}", "zh": "已创建快捷方式：{lnk}"},
    "Nie udało się utworzyć skrótu": {
        "en": "Failed to create the shortcut",
        "ru": "Не удалось создать ярлык",
        "zh": "无法创建快捷方式",
    },
    # ---------------------------------------------------------------- zasobnik
    "Pokaż AC Mirror": {"en": "Show AC Mirror", "ru": "Показать AC Mirror", "zh": "显示 AC Mirror"},
    "Restart Hosta": {"en": "Restart Host", "ru": "Перезапустить хост", "zh": "重启主机"},
    "Zakończ": {"en": "Exit", "ru": "Выход", "zh": "退出"},
    # ---------------------------------------------------------------- okno podgladu
    "Brak adresu urządzenia": {"en": "No device address", "ru": "Нет адреса устройства", "zh": "没有设备地址"},
    "Brak odpowiedzi": {"en": "No response", "ru": "Нет ответа", "zh": "无响应"},
    "Odrzucono — nieprawidłowy token": {
        "en": "Rejected — invalid token",
        "ru": "Отклонено — неверный токен",
        "zh": "已拒绝 —— 令牌无效",
    },
    "Łączenie…": {"en": "Connecting…", "ru": "Подключение…", "zh": "正在连接…"},
    "AC Mirror — {name}": {"en": "AC Mirror — {name}", "ru": "AC Mirror — {name}", "zh": "AC Mirror — {name}"},
    "Jakość: {q}": {"en": "Quality: {q}", "ru": "Качество: {q}", "zh": "画质：{q}"},
    "Std": {"en": "Std", "ru": "Станд.", "zh": "标准"},
    "{n} kl/s": {"en": "{n} fps", "ru": "{n} к/с", "zh": "{n} 帧/秒"},
    "{q} · {fps} kl/s · {ms} ms": {
        "en": "{q} · {fps} fps · {ms} ms",
        "ru": "{q} · {fps} к/с · {ms} мс",
        "zh": "{q} · {fps} 帧/秒 · {ms} 毫秒",
    },
    "PPM": {"en": "Right-click", "ru": "ПКМ", "zh": "右键"},
    "Pełny ekran (F11)": {"en": "Full screen (F11)", "ru": "Полный экран (F11)", "zh": "全屏 (F11)"},
    "Wpisz+Enter": {"en": "Type+Enter", "ru": "Ввести+Enter", "zh": "输入+回车"},
    "◀ Wstecz": {"en": "◀ Back", "ru": "◀ Назад", "zh": "◀ 返回"},
    "▢ Ostatnie": {"en": "▢ Recents", "ru": "▢ Недавние", "zh": "▢ 最近任务"},
    "🔔 Powiadom.": {"en": "🔔 Notif.", "ru": "🔔 Уведомл.", "zh": "🔔 通知"},
    "💡 Wybudź": {"en": "💡 Wake", "ru": "💡 Разбудить", "zh": "💡 唤醒"},
    "🔒 Zablokuj": {"en": "🔒 Lock", "ru": "🔒 Заблокировать", "zh": "🔒 锁定"},
    "Menedżer": {"en": "Task Mgr", "ru": "Диспетчер", "zh": "任务管理器"},
    "Mute": {"en": "Mute", "ru": "Без звука", "zh": "静音"},
    "Ekran OFF": {"en": "Screen OFF", "ru": "Экран ВЫКЛ", "zh": "关闭屏幕"},
    "Zablokuj PC": {"en": "Lock PC", "ru": "Заблокировать ПК", "zh": "锁定电脑"},
    "Odrzucono token (401)": {"en": "Token rejected (401)", "ru": "Токен отклонён (401)", "zh": "令牌被拒绝 (401)"},
    "Błąd obrazu (HTTP {status})": {"en": "Image error (HTTP {status})", "ru": "Ошибка изображения (HTTP {status})", "zh": "画面错误 (HTTP {status})"},
    "Brak połączenia — ponawiam…": {
        "en": "No connection — retrying…",
        "ru": "Нет подключения — повтор…",
        "zh": "无连接 —— 正在重试…",
    },
    # ---------------------------------------------------------------- komunikaty z server/pairing.py
    "Nieprawidłowy adres parowania (oczekiwano acmirror://pair?d=... lub acalex://pair?d=...).": {
        "en": "Invalid pairing address (expected acmirror://pair?d=... or acalex://pair?d=...).",
        "ru": "Неверный адрес сопряжения (ожидается acmirror://pair?d=... или acalex://pair?d=...).",
        "zh": "配对地址无效（应为 acmirror://pair?d=... 或 acalex://pair?d=...）。",
    },
    "Pusty kod parowania.": {"en": "Empty pairing code.", "ru": "Пустой код сопряжения.", "zh": "配对码为空。"},
    "Uszkodzony kod parowania: {e}": {
        "en": "Corrupted pairing code: {e}",
        "ru": "Повреждённый код сопряжения: {e}",
        "zh": "配对码已损坏：{e}",
    },
    "Nieprawidłowy format JSON w kodzie parowania.": {
        "en": "Invalid JSON format in the pairing code.",
        "ru": "Неверный формат JSON в коде сопряжения.",
        "zh": "配对码中的 JSON 格式无效。",
    },
    "Nieobsługiwana wersja kodu parowania.": {
        "en": "Unsupported pairing code version.",
        "ru": "Неподдерживаемая версия кода сопряжения.",
        "zh": "不支持的配对码版本。",
    },
    "Kod parowania wygasł — wygeneruj nowy.": {
        "en": "The pairing code has expired — generate a new one.",
        "ru": "Срок действия кода сопряжения истёк — создайте новый.",
        "zh": "配对码已过期 —— 请生成新的配对码。",
    },
    "Brak ważnej daty wygaśnięcia w kodzie.": {
        "en": "The code has no valid expiry date.",
        "ru": "В коде нет действительной даты истечения.",
        "zh": "配对码中没有有效的过期时间。",
    },
    "Kod parowania nie zawiera tokenu.": {
        "en": "The pairing code does not contain a token.",
        "ru": "Код сопряжения не содержит токен.",
        "zh": "配对码中不包含令牌。",
    },
    "Brak adresu LAN w kodzie parowania.": {
        "en": "No LAN address in the pairing code.",
        "ru": "В коде сопряжения нет адреса LAN.",
        "zh": "配对码中没有局域网地址。",
    },
    "Nieprawidłowy port w kodzie parowania.": {
        "en": "Invalid port in the pairing code.",
        "ru": "Неверный порт в коде сопряжения.",
        "zh": "配对码中的端口无效。",
    },
    # ---------------------------------------------------------------- komunikaty zdalnych hostow (Android / Windows)
    "Włącz usługę Ułatwień Dostępu (AC Mirror) na telefonie-hoście, aby nim sterować": {
        "en": "Enable the AC Mirror Accessibility service on the host phone to control it",
        "ru": "Включите службу специальных возможностей (AC Mirror) на телефоне-хосте, чтобы управлять им",
        "zh": "请在主机手机上启用 AC Mirror 无障碍服务以便控制它",
    },
    "System odrzucił gest dotyku": {
        "en": "The system rejected the touch gesture",
        "ru": "Система отклонила жест касания",
        "zh": "系统拒绝了触摸手势",
    },
    "System odrzucił gest dotyku (sprawdź Ułatwienia dostępu na telefonie-hoście)": {
        "en": "The system rejected the touch gesture (check Accessibility on the host phone)",
        "ru": "Система отклонила жест касания (проверьте специальные возможности на телефоне-хосте)",
        "zh": "系统拒绝了触摸手势（请检查主机手机上的无障碍设置）",
    },
    "System odrzucił gest przesunięcia (sprawdź Ułatwienia dostępu)": {
        "en": "The system rejected the swipe gesture (check Accessibility)",
        "ru": "Система отклонила жест смахивания (проверьте специальные возможности)",
        "zh": "系统拒绝了滑动手势（请检查无障碍设置）",
    },
    "System nie nadał zgody na gesty — wyłącz i włącz ponownie AC Mirror w Ułatwieniach dostępu": {
        "en": "The system has not granted gesture permission — turn AC Mirror off and on again in Accessibility",
        "ru": "Система не разрешила жесты — выключите и снова включите AC Mirror в специальных возможностях",
        "zh": "系统未授予手势权限 —— 请在无障碍设置中关闭并重新开启 AC Mirror",
    },
    "Nieprawidłowe współrzędne dotyku": {
        "en": "Invalid touch coordinates",
        "ru": "Неверные координаты касания",
        "zh": "触摸坐标无效",
    },
    "Nieprawidłowe współrzędne przesunięcia": {
        "en": "Invalid swipe coordinates",
        "ru": "Неверные координаты смахивания",
        "zh": "滑动坐标无效",
    },
    "Nieznany klawisz": {"en": "Unknown key", "ru": "Неизвестная клавиша", "zh": "未知按键"},
    "Odrzucono — zły token": {"en": "Rejected — wrong token", "ru": "Отклонено — неверный токен", "zh": "已拒绝 —— 令牌错误"},
    "Brak odpowiedzi hosta": {"en": "No response from host", "ru": "Нет ответа от хоста", "zh": "主机无响应"},
}
