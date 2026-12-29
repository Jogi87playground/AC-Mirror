/* AC Mirror — i18n (en / pl / ru / zh). Klucze = oryginalne teksty polskie. */
(function () {
  'use strict';
  var LS_LANG = 'ac_mirror_lang';
  var SUPPORTED = ['en', 'pl', 'ru', 'zh'];

  // [pl, en, ru, zh]
  var ROWS = [
    // ---- Topbar / zakladki ----
    ['Wybierz urządzenie lub włącz Tryb Serwera', 'Select a device or enable Server Mode', 'Выберите устройство или включите режим сервера', '选择设备或启用服务器模式'],
    ['❤ Wsparcie', '❤ Support', '❤ Поддержка', '❤ 支持'],
    ['Serwer: OFF', 'Server: OFF', 'Сервер: ВЫКЛ', '服务器：关闭'],
    ['Serwer: :{0}', 'Server: :{0}', 'Сервер: :{0}', '服务器：:{0}'],
    ['🖥️ Pulpit i Urządzenia', '🖥️ Desktop & Devices', '🖥️ Рабочий стол и устройства', '🖥️ 桌面与设备'],
    ['📱 Tryb Serwera (Host)', '📱 Server Mode (Host)', '📱 Режим сервера (хост)', '📱 服务器模式（主机）'],
    ['📡 Połączenie', '📡 Connection', '📡 Подключение', '📡 连接'],

    // ---- Zakladka 1 ----
    ['Zapisane urządzenia (PC i Telefony)', 'Saved devices (PCs & phones)', 'Сохранённые устройства (ПК и телефоны)', '已保存的设备（电脑和手机）'],
    ['📷 Skanuj kod QR', '📷 Scan QR code', '📷 Сканировать QR-код', '📷 扫描二维码'],
    ['➕ Dodaj / Edytuj', '➕ Add / Edit', '➕ Добавить / Изменить', '➕ 添加 / 编辑'],
    ['Szybki podgląd aktywnego urządzenia', 'Quick preview of the active device', 'Быстрый просмотр активного устройства', '当前设备快速预览'],
    ['Dotknij „Pełny ekran” lub „Odśwież”, aby połączyć się z wybranym urządzeniem', 'Tap “Full screen” or “Refresh” to connect to the selected device', 'Нажмите «Полный экран» или «Обновить», чтобы подключиться к выбранному устройству', '点击“全屏”或“刷新”以连接所选设备'],
    ['Odśwież', 'Refresh', 'Обновить', '刷新'],
    ['Live OFF', 'Live OFF', 'Live ВЫКЛ', '实时 关'],
    ['Live ON', 'Live ON', 'Live ВКЛ', '实时 开'],
    ['⛶ Pełny ekran', '⛶ Full screen', '⛶ Полный экран', '⛶ 全屏'],
    ['Touchpad i kliknięcia', 'Touchpad & clicks', 'Тачпад и клики', '触控板与点击'],
    ['Przesuń = kursor · tap = LPM · przytrzymaj / 2 palce = PPM', 'Swipe = cursor · tap = LMB · hold / 2 fingers = RMB', 'Проведите = курсор · касание = ЛКМ · удержание / 2 пальца = ПКМ', '滑动 = 光标 · 轻触 = 左键 · 长按 / 双指 = 右键'],
    ['LPM', 'LMB', 'ЛКМ', '左键'],
    ['PPM', 'RMB', 'ПКМ', '右键'],
    ['Tekst i szybkie klawisze', 'Text & quick keys', 'Текст и быстрые клавиши', '文本与快捷键'],
    ['Tekst do wpisania na zdalnym urządzeniu...', 'Text to type on the remote device...', 'Текст для ввода на удалённом устройстве...', '要在远程设备上输入的文本...'],
    ['Tylko wpisz', 'Type only', 'Только ввести', '仅输入'],
    ['Wpisz + Enter', 'Type + Enter', 'Ввести + Enter', '输入 + 回车'],
    ['Ekran OFF', 'Screen OFF', 'Экран ВЫКЛ', '关闭屏幕'],
    ['Zablokuj', 'Lock', 'Блокировать', '锁定'],
    ['◀ Wstecz', '◀ Back', '◀ Назад', '◀ 返回'],
    ['⬤ Home', '⬤ Home', '⬤ Домой', '⬤ 主页'],
    ['▢ Ostatnie', '▢ Recents', '▢ Недавние', '▢ 最近'],
    ['🔔 Powiadom.', '🔔 Notifications', '🔔 Уведомл.', '🔔 通知'],
    ['💡 Wybudź', '💡 Wake', '💡 Разбудить', '💡 唤醒'],
    ['🔒 Zablokuj', '🔒 Lock', '🔒 Блокировать', '🔒 锁定'],

    // ---- Zakladka 2: Host ----
    ['Udostępnij ten telefon / tablet (Tryb Serwera)', 'Share this phone / tablet (Server Mode)', 'Поделиться этим телефоном / планшетом (режим сервера)', '共享此手机 / 平板（服务器模式）'],
    ['Włącz Tryb Serwera, aby móc podglądać i sterować tym telefonem z komputera Windows (AC Mirror) lub z tabletu.', 'Enable Server Mode to view and control this phone from a Windows PC (AC Mirror) or from a tablet.', 'Включите режим сервера, чтобы просматривать этот телефон и управлять им с ПК Windows (AC Mirror) или с планшета.', '启用服务器模式后，即可在 Windows 电脑（AC Mirror）或平板上查看并控制此手机。'],
    ['Status serwera', 'Server status', 'Статус сервера', '服务器状态'],
    ['Zatrzymany', 'Stopped', 'Остановлен', '已停止'],
    ['Działa :{0}', 'Running :{0}', 'Работает :{0}', '运行中 :{0}'],
    ['Przechwytywanie ekranu', 'Screen capture', 'Захват экрана', '屏幕捕获'],
    ['Nieaktywne', 'Inactive', 'Неактивно', '未激活'],
    ['Aktywne (ekran żywy)', 'Active (live screen)', 'Активно (живой экран)', '已激活（实时画面）'],
    ['Zdalne sterowanie (Ułatwienia dostępu)', 'Remote control (Accessibility)', 'Удалённое управление (Спец. возможности)', '远程控制（无障碍）'],
    ['Wyłączone', 'Disabled', 'Выключено', '已禁用'],
    ['Włączone (pełne sterowanie)', 'Enabled (full control)', 'Включено (полное управление)', '已启用（完全控制）'],
    ['Wyłączone (tylko podgląd)', 'Disabled (view only)', 'Выключено (только просмотр)', '已禁用（仅查看）'],
    ['▶ Uruchom Serwer + Ekran', '▶ Start Server + Screen', '▶ Запустить сервер + экран', '▶ 启动服务器 + 屏幕'],
    ['⏹ Zatrzymaj', '⏹ Stop', '⏹ Остановить', '⏹ 停止'],
    ['♿ Włącz Ułatwienia dostępu (sterowanie dotykiem)', '♿ Enable Accessibility (touch control)', '♿ Включить спец. возможности (сенсорное управление)', '♿ 启用无障碍（触控控制）'],
    ['ℹ Ustawienia aplikacji (Android 13+: Ograniczone ustawienia)', 'ℹ App settings (Android 13+: Restricted settings)', 'ℹ Настройки приложения (Android 13+: ограниченные настройки)', 'ℹ 应用设置（Android 13+：受限设置）'],
    ['Na Androidzie 13+ (Xiaomi/Samsung), jeśli przełącznik Ułatwień dostępu jest zablokowany: otwórz „Ustawienia aplikacji” → menu ⋮ (lub na dole) → „Zezwól na ograniczone ustawienia”, a potem włącz AC Mirror w Ułatwieniach dostępu.',
      'On Android 13+ (Xiaomi/Samsung), if the Accessibility switch is locked: open “App settings” → menu ⋮ (or at the bottom) → “Allow restricted settings”, then enable AC Mirror in Accessibility.',
      'На Android 13+ (Xiaomi/Samsung), если переключатель спец. возможностей заблокирован: откройте «Настройки приложения» → меню ⋮ (или внизу) → «Разрешить ограниченные настройки», затем включите AC Mirror в спец. возможностях.',
      '在 Android 13+（小米/三星）上，如果无障碍开关被锁定：打开“应用设置” → 菜单 ⋮（或底部）→“允许受限设置”，然后在无障碍中启用 AC Mirror。'],
    ['Kod QR tego telefonu (zeskanuj z tabletu lub wklej w Windows)', 'This phone’s QR code (scan from a tablet or paste in Windows)', 'QR-код этого телефона (отсканируйте с планшета или вставьте в Windows)', '此手机的二维码（用平板扫描或粘贴到 Windows）'],
    ['📋 Kopiuj adres parowania', '📋 Copy pairing address', '📋 Копировать адрес сопряжения', '📋 复制配对地址'],
    ['↻ Odśwież QR', '↻ Refresh QR', '↻ Обновить QR', '↻ 刷新二维码'],
    ['🔑 Wygeneruj nowy token', '🔑 Generate new token', '🔑 Создать новый токен', '🔑 生成新令牌'],
    ['Konfiguracja serwera Android', 'Android server configuration', 'Настройка сервера Android', 'Android 服务器配置'],
    ['Nazwa tego urządzenia', 'Name of this device', 'Имя этого устройства', '此设备名称'],
    ['np. Telefon-Serwer', 'e.g. Phone-Server', 'напр. Телефон-Сервер', '例如：手机服务器'],
    ['Port HTTP', 'HTTP port', 'HTTP-порт', 'HTTP 端口'],
    ['Adresy sieciowe (auto-wykryte)', 'Network addresses (auto-detected)', 'Сетевые адреса (определены автоматически)', '网络地址（自动检测）'],
    ['Własny tunel HTTPS (opcjonalnie, np. z Termux)', 'Custom HTTPS tunnel (optional, e.g. from Termux)', 'Свой HTTPS-туннель (необязательно, напр. из Termux)', '自定义 HTTPS 隧道（可选，例如来自 Termux）'],
    ['https://... (puste przy Tailscale)', 'https://... (empty with Tailscale)', 'https://... (пусто при Tailscale)', 'https://...（使用 Tailscale 时留空）'],
    ['💾 Zapisz ustawienia serwera', '💾 Save server settings', '💾 Сохранить настройки сервера', '💾 保存服务器设置'],
    ['Tunel: {0}', 'Tunnel: {0}', 'Туннель: {0}', '隧道：{0}'],
    ['Brak aktywnego Wi-Fi / Tailscale', 'No active Wi-Fi / Tailscale', 'Нет активного Wi-Fi / Tailscale', '无可用的 Wi-Fi / Tailscale'],

    // ---- Zakladka 3: Polaczenie ----
    ['Konfiguracja połączenia (jak AC Remote Host)', 'Connection setup (like AC Remote Host)', 'Настройка подключения (как в AC Remote Host)', '连接配置（同 AC Remote Host）'],
    ['Nazwa urządzenia', 'Device name', 'Имя устройства', '设备名称'],
    ['np. PC Dom lub Telefon-Serwer', 'e.g. Home PC or Phone-Server', 'напр. Домашний ПК или Телефон-Сервер', '例如：家用电脑或手机服务器'],
    ['Typ urządzenia docelowego', 'Target device type', 'Тип целевого устройства', '目标设备类型'],
    ['🖥️ Komputer Windows (AC Mirror / AC Remote Host)', '🖥️ Windows PC (AC Mirror / AC Remote Host)', '🖥️ Компьютер Windows (AC Mirror / AC Remote Host)', '🖥️ Windows 电脑（AC Mirror / AC Remote Host）'],
    ['📱 Telefon / Tablet Android (AC Mirror Host)', '📱 Android phone / tablet (AC Mirror Host)', '📱 Телефон / планшет Android (AC Mirror Host)', '📱 Android 手机 / 平板（AC Mirror Host）'],
    ['Tryb połączenia', 'Connection mode', 'Режим подключения', '连接模式'],
    ['Auto (LAN → Tailscale → Tunel)', 'Auto (LAN → Tailscale → Tunnel)', 'Авто (LAN → Tailscale → Туннель)', '自动（局域网 → Tailscale → 隧道）'],
    ['LAN / Tailscale IP', 'LAN / Tailscale IP', 'LAN / IP Tailscale', '局域网 / Tailscale IP'],
    ['IP serwera (LAN)', 'Server IP (LAN)', 'IP сервера (LAN)', '服务器 IP（局域网）'],
    ['Tailscale IP:port (zdalny dostęp z każdego miejsca)', 'Tailscale IP:port (remote access from anywhere)', 'Tailscale IP:порт (удалённый доступ откуда угодно)', 'Tailscale IP:端口（随时随地远程访问）'],
    ['URL tunelu Cloudflare (opcjonalnie)', 'Cloudflare tunnel URL (optional)', 'URL туннеля Cloudflare (необязательно)', 'Cloudflare 隧道 URL（可选）'],
    ['acm-... lub ac-...', 'acm-... or ac-...', 'acm-... или ac-...', 'acm-... 或 ac-...'],
    ['💾 Zapisz urządzenie i połącz', '💾 Save device and connect', '💾 Сохранить устройство и подключиться', '💾 保存设备并连接'],
    ['📷 Połącz przez kod QR', '📷 Connect via QR code', '📷 Подключиться по QR-коду', '📷 通过二维码连接'],
    ['🔎 Znajdź w LAN', '🔎 Find in LAN', '🔎 Найти в LAN', '🔎 在局域网中查找'],
    ['🔌 Testuj połączenie', '🔌 Test connection', '🔌 Проверить подключение', '🔌 测试连接'],
    ['Wklej adres parowania (acmirror:// lub acalex://)', 'Paste pairing address (acmirror:// or acalex://)', 'Вставьте адрес сопряжения (acmirror:// или acalex://)', '粘贴配对地址（acmirror:// 或 acalex://）'],
    ['acmirror://pair?d=... lub acalex://pair?d=...', 'acmirror://pair?d=... or acalex://pair?d=...', 'acmirror://pair?d=... или acalex://pair?d=...', 'acmirror://pair?d=... 或 acalex://pair?d=...'],
    ['Wczytaj z adresu parowania', 'Load from pairing address', 'Загрузить из адреса сопряжения', '从配对地址加载'],
    ['Gotowy', 'Ready', 'Готово', '就绪'],
    ['Sterowanie pulpitem zdalnym', 'Remote desktop control', 'Управление удалённым рабочим столом', '远程桌面控制'],
    ['Tryb sterowania', 'Control mode', 'Режим управления', '控制模式'],
    ['🖱 Trackpad', '🖱 Trackpad', '🖱 Трекпад', '🖱 触控板'],
    ['👆 Dotyk', '👆 Touch', '👆 Касание', '👆 触摸'],
    ['▣ Sam touchpad', '▣ Touchpad only', '▣ Только тачпад', '▣ 仅触控板'],
    ['▣ Touchpad', '▣ Touchpad', '▣ Тачпад', '▣ 触控板'],
    ['Trackpad: kursor na ekranie, PPM = od razu prawy klik / przytrzymanie / 2 palce. Dotyk: klik w dotknięte miejsce, przytrzymaj = PPM (na Androidzie = długie naciśnięcie).',
      'Trackpad: on-screen cursor, RMB = instant right click / hold / 2 fingers. Touch: click where you tap, hold = RMB (on Android = long press).',
      'Трекпад: курсор на экране, ПКМ = сразу правый клик / удержание / 2 пальца. Касание: клик в место касания, удержание = ПКМ (на Android = долгое нажатие).',
      '触控板：屏幕上显示光标，右键 = 立即右击 / 长按 / 双指。触摸：点击触摸位置，长按 = 右键（在 Android 上为长按）。'],
    ['Jakość obrazu (dla starszego tabletu: LITE lub SD)', 'Image quality (for older tablets: LITE or SD)', 'Качество изображения (для старого планшета: LITE или SD)', '画质（旧平板请选 LITE 或 SD）'],
    ['Limit klatek na sekundę (FPS)', 'Frame rate limit (FPS)', 'Ограничение кадров в секунду (FPS)', '帧率限制（FPS）'],
    ['Standard', 'Standard', 'Стандарт', '标准'],
    ['10 kl/s · Eko', '10 fps · Eco', '10 к/с · Эко', '10 帧/秒 · 节能'],
    ['14 kl/s', '14 fps', '14 к/с', '14 帧/秒'],
    ['30 kl/s · Max', '30 fps · Max', '30 к/с · Макс', '30 帧/秒 · 最高'],
    ['{0} kl/s', '{0} fps', '{0} к/с', '{0} 帧/秒'],
    ['Na starszym tablecie ustawienie 10 lub 14 kl/s daje procesorowi oddech i eliminuje mulenie dotyku.', 'On an older tablet, 10 or 14 fps gives the CPU room to breathe and removes touch lag.', 'На старом планшете 10 или 14 к/с разгружают процессор и устраняют задержки касаний.', '在旧平板上，设置 10 或 14 帧/秒可减轻处理器负担，消除触控卡顿。'],
    ['Tryb transmisji obrazu', 'Image streaming mode', 'Режим передачи изображения', '图像传输模式'],
    ['⚡ MJPEG (stały strumień)', '⚡ MJPEG (continuous stream)', '⚡ MJPEG (непрерывный поток)', '⚡ MJPEG（连续流）'],
    ['🖼 JPEG (klasyczny)', '🖼 JPEG (classic)', '🖼 JPEG (классический)', '🖼 JPEG（经典）'],
    ['MJPEG utrzymuje jedno połączenie bez przeładowywania pamięci w WebView (z automatycznym powrotem do JPEG na starszych serwerach).', 'MJPEG keeps a single connection without overloading WebView memory (automatically falls back to JPEG on older servers).', 'MJPEG держит одно соединение без перегрузки памяти WebView (с автоматическим возвратом к JPEG на старых серверах).', 'MJPEG 保持单一连接，不会占满 WebView 内存（在旧服务器上自动回退到 JPEG）。'],
    ['Rozmiar paska pulpitu', 'Desktop toolbar size', 'Размер панели рабочего стола', '桌面工具栏大小'],
    ['Społeczność i wsparcie', 'Community & support', 'Сообщество и поддержка', '社区与支持'],
    ['Wersja aplikacji', 'App version', 'Версия приложения', '应用版本'],

    // ---- Wsparcie ----
    ['🌐 Społeczność i wsparcie', '🌐 Community & Support', '🌐 Сообщество и поддержка', '🌐 社区与支持'],
    ['Dziękujemy za korzystanie z AC Mirror! Odwiedź nas lub wesprzyj rozwój aplikacji.', 'Thank you for using AC Mirror! Visit us or support the app’s development.', 'Спасибо, что пользуетесь AC Mirror! Заходите к нам или поддержите развитие приложения.', '感谢使用 AC Mirror！欢迎访问我们或支持应用的开发。'],
    ['Strona WWW', 'Website', 'Веб-сайт', '网站'],
    ['Wesprzyj (Ko-fi)', 'Support (Ko-fi)', 'Поддержать (Ko-fi)', '支持我们（Ko-fi）'],
    ['Zamknij', 'Close', 'Закрыть', '关闭'],

    // ---- Pelny ekran ----
    ['Sam touchpad — bez obrazu, ruch relatywny. Przytrzymaj lub 2 palce = PPM.', 'Touchpad only — no image, relative movement. Hold or 2 fingers = RMB.', 'Только тачпад — без изображения, относительное движение. Удержание или 2 пальца = ПКМ.', '仅触控板 — 无画面，相对移动。长按或双指 = 右键。'],
    ['Łączenie…', 'Connecting…', 'Подключение…', '正在连接…'],
    ['Łączenie (MJPEG)…', 'Connecting (MJPEG)…', 'Подключение (MJPEG)…', '正在连接（MJPEG）…'],
    ['⌨ Klawiatura', '⌨ Keyboard', '⌨ Клавиатура', '⌨ 键盘'],
    ['✋ Złap', '✋ Grab', '✋ Захват', '✋ 抓取'],
    ['✋ Puść', '✋ Release', '✋ Отпустить', '✋ 释放'],
    ['⤢ Dopasuj', '⤢ Fit', '⤢ Вписать', '⤢ 适应'],
    ['⟳ Auto', '⟳ Auto', '⟳ Авто', '⟳ 自动'],
    ['⟳ Poziomo', '⟳ Landscape', '⟳ Альбомная', '⟳ 横屏'],
    ['⟳ Pionowo', '⟳ Portrait', '⟳ Книжная', '⟳ 竖屏'],
    ['Przytrzymaj', 'Hold', 'Удержание', '长按'],
    ['Menedżer', 'Task Mgr', 'Диспетчер', '任务管理器'],
    ['▲ Góra', '▲ Up', '▲ Вверх', '▲ 上'],
    ['▼ Dół', '▼ Down', '▼ Вниз', '▼ 下'],
    ['◀ Lewo', '◀ Left', '◀ Влево', '◀ 左'],
    ['▶ Prawo', '▶ Right', '▶ Вправо', '▶ 右'],
    ['Scroll ▲', 'Scroll ▲', 'Прокрутка ▲', '滚动 ▲'],
    ['Scroll ▼', 'Scroll ▼', 'Прокрутка ▼', '滚动 ▼'],
    ['Scroll ◀', 'Scroll ◀', 'Прокрутка ◀', '滚动 ◀'],
    ['Scroll ▶', 'Scroll ▶', 'Прокрутка ▶', '滚动 ▶'],
    ['Przełączam na tryb JPEG…', 'Switching to JPEG mode…', 'Переключаюсь на режим JPEG…', '正在切换到 JPEG 模式…'],
    ['Strumień przerwany — ponawiam…', 'Stream interrupted — retrying…', 'Поток прерван — повтор…', '流已中断 — 正在重试…'],
    ['Brak adresu urządzenia', 'No device address', 'Нет адреса устройства', '无设备地址'],
    ['Zły token (401)', 'Wrong token (401)', 'Неверный токен (401)', '令牌错误（401）'],
    ['Oczekiwanie na obraz (uruchom ekran na telefonie)…', 'Waiting for image (start the screen on the phone)…', 'Ожидание изображения (включите экран на телефоне)…', '等待画面（请在手机上启动屏幕共享）…'],
    ['Brak połączenia — ponawiam…', 'No connection — retrying…', 'Нет соединения — повтор…', '无连接 — 正在重试…'],
    ['Złapano — przesuń palcem, aby przenieść okno; kliknij „Puść” lub stuknij ekran', 'Grabbed — swipe to move the window; tap “Release” or tap the screen', 'Захвачено — проведите пальцем, чтобы переместить окно; нажмите «Отпустить» или коснитесь экрана', '已抓取 — 滑动以移动窗口；点击“释放”或轻触屏幕'],
    ['Przesuń palcem po ekranie, aby przeciągnąć okno lub listę', 'Swipe on the screen to drag a window or list', 'Проведите по экрану, чтобы перетащить окно или список', '在屏幕上滑动以拖动窗口或列表'],
    ['Następne dotknięcie = PPM / długie naciśnięcie', 'Next tap = RMB / long press', 'Следующее касание = ПКМ / долгое нажатие', '下次触摸 = 右键 / 长按'],
    ['Najpierw dodaj lub wybierz urządzenie', 'Add or select a device first', 'Сначала добавьте или выберите устройство', '请先添加或选择设备'],
    ['Na telefonie-hoście wyłączone są Ułatwienia dostępu (AC Mirror) — włącz je, aby nim sterować', 'Accessibility (AC Mirror) is disabled on the host phone — enable it to control the phone', 'На телефоне-хосте выключены спец. возможности (AC Mirror) — включите их для управления', '主机手机上的无障碍服务（AC Mirror）已关闭 — 请启用后再进行控制'],

    // ---- Lista urzadzen / komunikaty ----
    ['brak adresu', 'no address', 'нет адреса', '无地址'],
    ['Brak adresu', 'No address', 'Нет адреса', '无地址'],
    ['Brak zapisanego urządzenia — zeskanuj QR lub dodaj', 'No saved device — scan a QR code or add one', 'Нет сохранённого устройства — отсканируйте QR или добавьте', '没有已保存的设备 — 请扫描二维码或添加'],
    ['Brak zapisanych urządzeń. Zeskanuj kod QR z komputera Windows (AC Mirror / AC Remote Host) albo z innego telefonu z AC Mirror.', 'No saved devices. Scan the QR code from a Windows PC (AC Mirror / AC Remote Host) or from another phone running AC Mirror.', 'Нет сохранённых устройств. Отсканируйте QR-код с компьютера Windows (AC Mirror / AC Remote Host) или с другого телефона с AC Mirror.', '没有已保存的设备。请扫描 Windows 电脑（AC Mirror / AC Remote Host）或另一部运行 AC Mirror 的手机上的二维码。'],
    ['Tunel', 'Tunnel', 'Туннель', '隧道'],
    ['Urządzenie', 'Device', 'Устройство', '设备'],
    ['Usunięto urządzenie', 'Device removed', 'Устройство удалено', '设备已删除'],
    ['Skaner QR wymaga aplikacji Android', 'The QR scanner requires the Android app', 'Сканеру QR нужно приложение Android', '二维码扫描需要 Android 应用'],
    ['Odrzucono polecenie — zły token (401)', 'Command rejected — wrong token (401)', 'Команда отклонена — неверный токен (401)', '命令被拒绝 — 令牌错误（401）'],
    ['Polecenie odrzucone (HTTP {0})', 'Command rejected (HTTP {0})', 'Команда отклонена (HTTP {0})', '命令被拒绝（HTTP {0}）'],
    ['Wybierz lub dodaj urządzenie', 'Select or add a device', 'Выберите или добавьте устройство', '请选择或添加设备'],
    ['Tryb serwera działa tylko w aplikacji Android', 'Server Mode works only in the Android app', 'Режим сервера работает только в приложении Android', '服务器模式仅在 Android 应用中可用'],
    ['Zapisano ustawienia serwera', 'Server settings saved', 'Настройки сервера сохранены', '服务器设置已保存'],
    ['Odświeżono kod QR', 'QR code refreshed', 'QR-код обновлён', '二维码已刷新'],
    ['Wygenerowano nowy token i kod QR', 'New token and QR code generated', 'Создан новый токен и QR-код', '已生成新的令牌和二维码'],
    ['Brak adresu parowania', 'No pairing address', 'Нет адреса сопряжения', '无配对地址'],
    ['Skopiowano adres parowania — wklej go w AC Mirror na Windows!', 'Pairing address copied — paste it into AC Mirror on Windows!', 'Адрес сопряжения скопирован — вставьте его в AC Mirror на Windows!', '已复制配对地址 — 请粘贴到 Windows 版 AC Mirror 中！'],
    ['Zapisano: {0}', 'Saved: {0}', 'Сохранено: {0}', '已保存：{0}'],
    ['Testuję połączenie (LAN → Tailscale → Tunel)…', 'Testing connection (LAN → Tailscale → Tunnel)…', 'Проверяю подключение (LAN → Tailscale → Туннель)…', '正在测试连接（局域网 → Tailscale → 隧道）…'],
    ['Połączono', 'Connected', 'Подключено', '已连接'],
    ['Połączenie działa!', 'Connection works!', 'Подключение работает!', '连接正常！'],
    ['Błąd połączenia', 'Connection error', 'Ошибка подключения', '连接错误'],
    ['Brak połączenia', 'No connection', 'Нет соединения', '无连接'],
    ['Skaner QR tylko w aplikacji Android', 'QR scanner only in the Android app', 'Сканер QR только в приложении Android', '二维码扫描仅限 Android 应用'],
    ['Wklej adres parowania', 'Paste the pairing address', 'Вставьте адрес сопряжения', '请粘贴配对地址'],
    ['Parowanie wymaga aplikacji Android', 'Pairing requires the Android app', 'Сопряжению нужно приложение Android', '配对需要 Android 应用'],
    ['Błąd parowania', 'Pairing error', 'Ошибка сопряжения', '配对错误'],
    ['Sparowano: {0}', 'Paired: {0}', 'Сопряжено: {0}', '已配对：{0}'],
    ['Anulowano', 'Cancelled', 'Отменено', '已取消'],
    ['Discovery LAN wymaga aplikacji Android', 'LAN discovery requires the Android app', 'Поиск в LAN требует приложения Android', '局域网发现需要 Android 应用'],
    ['Szukam urządzeń AC Mirror / AC Remote Host w LAN…', 'Searching for AC Mirror / AC Remote Host devices in LAN…', 'Ищу устройства AC Mirror / AC Remote Host в LAN…', '正在局域网中搜索 AC Mirror / AC Remote Host 设备…'],
    ['Nie znaleziono urządzeń w LAN', 'No devices found in LAN', 'Устройства в LAN не найдены', '局域网中未找到设备'],
    ['Brak urządzeń w LAN', 'No devices in LAN', 'Нет устройств в LAN', '局域网中无设备'],
    ['Znaleziono w LAN: {0} (nowych: {1}). Zeskanuj QR lub wpisz token.', 'Found in LAN: {0} (new: {1}). Scan the QR code or enter the token.', 'Найдено в LAN: {0} (новых: {1}). Отсканируйте QR или введите токен.', '在局域网中找到：{0}（新增：{1}）。请扫描二维码或输入令牌。'],
    ['Znaleziono w LAN: {0}', 'Found in LAN: {0}', 'Найдено в LAN: {0}', '在局域网中找到：{0}'],

    // ---- Komunikaty z warstwy natywnej (Kotlin) i z hosta Android ----
    ['Odrzucono — zły token', 'Rejected — wrong token', 'Отклонено — неверный токен', '已拒绝 — 令牌错误'],
    ['Brak odpowiedzi hosta', 'No response from host', 'Нет ответа от хоста', '主机无响应'],
    ['Brak adresu serwera', 'No server address', 'Нет адреса сервера', '无服务器地址'],
    ['Błąd sieci', 'Network error', 'Ошибка сети', '网络错误'],
    ['Błąd discovery', 'Discovery error', 'Ошибка поиска', '发现错误'],
    ['Anulowano skanowanie', 'Scan cancelled', 'Сканирование отменено', '扫描已取消'],
    ['Odrzucono zgodę na nagrywanie ekranu', 'Screen recording permission denied', 'Разрешение на запись экрана отклонено', '屏幕录制权限被拒绝'],
    ['Nieobsługiwany adres parowania', 'Unsupported pairing address', 'Неподдерживаемый адрес сопряжения', '不支持的配对地址'],
    ['Nieobsługiwana wersja kodu parowania', 'Unsupported pairing code version', 'Неподдерживаемая версия кода сопряжения', '不支持的配对码版本'],
    ['Kod wygasł — wygeneruj nowy', 'Code expired — generate a new one', 'Срок действия кода истёк — создайте новый', '二维码已过期 — 请重新生成'],
    ['Kod parowania nie zawiera tokenu', 'The pairing code contains no token', 'Код сопряжения не содержит токена', '配对码中不含令牌'],
    ['Nieprawidłowy adres LAN w kodzie parowania', 'Invalid LAN address in the pairing code', 'Неверный адрес LAN в коде сопряжения', '配对码中的局域网地址无效'],
    ['Włącz usługę Ułatwień Dostępu (AC Mirror) na telefonie-hoście, aby nim sterować', 'Enable the Accessibility service (AC Mirror) on the host phone to control it', 'Включите службу спец. возможностей (AC Mirror) на телефоне-хосте, чтобы управлять им', '请在主机手机上启用无障碍服务（AC Mirror）以进行控制'],
    ['Nieprawidłowe współrzędne dotyku', 'Invalid touch coordinates', 'Неверные координаты касания', '触摸坐标无效'],
    ['Nieprawidłowe współrzędne przesunięcia', 'Invalid swipe coordinates', 'Неверные координаты свайпа', '滑动坐标无效'],
    ['System nie nadał zgody na gesty — wyłącz i włącz ponownie AC Mirror w Ułatwieniach dostępu', 'The system did not grant gesture permission — turn AC Mirror off and on again in Accessibility', 'Система не дала разрешение на жесты — выключите и снова включите AC Mirror в спец. возможностях', '系统未授予手势权限 — 请在无障碍中关闭并重新开启 AC Mirror'],
    ['System odrzucił gest dotyku (sprawdź Ułatwienia dostępu na telefonie-hoście)', 'The system rejected the touch gesture (check Accessibility on the host phone)', 'Система отклонила жест касания (проверьте спец. возможности на телефоне-хосте)', '系统拒绝了触摸手势（请检查主机手机的无障碍设置）'],
    ['System odrzucił gest przesunięcia (sprawdź Ułatwienia dostępu)', 'The system rejected the swipe gesture (check Accessibility)', 'Система отклонила жест свайпа (проверьте спец. возможности)', '系统拒绝了滑动手势（请检查无障碍设置）'],
    ['System odrzucił gest dotyku', 'The system rejected the touch gesture', 'Система отклонила жест касания', '系统拒绝了触摸手势']
  ];

  var IDX = { en: 1, ru: 2, zh: 3 };
  var dict = {};
  function norm(s) { return String(s).replace(/\s+/g, ' ').trim(); }
  ROWS.forEach(function (r) { dict[norm(r[0])] = r; });

  function detect() {
    var l = '';
    try { l = localStorage.getItem(LS_LANG) || ''; } catch (e) {}
    if (SUPPORTED.indexOf(l) >= 0) return l;
    try {
      if (window.MirrorBridge && MirrorBridge.getLanguage) {
        var n = String(MirrorBridge.getLanguage() || '');
        if (SUPPORTED.indexOf(n) >= 0) return n;
      }
    } catch (e) {}
    var nav = String((navigator.languages && navigator.languages[0]) || navigator.language || 'en').toLowerCase();
    var p = nav.split(/[-_]/)[0];
    return SUPPORTED.indexOf(p) >= 0 ? p : 'en';
  }

  var lang = detect();

  function fmt(s, args) {
    return String(s).replace(/\{(\d+)\}/g, function (m, n) { return args[n] != null ? args[n] : m; });
  }
  function t(s) {
    var args = Array.prototype.slice.call(arguments, 1);
    if (s == null) return '';
    var src = String(s);
    var out = src;
    if (lang !== 'pl') {
      var row = dict[norm(src)];
      if (row && row[IDX[lang]]) out = row[IDX[lang]];
    }
    return fmt(out, args);
  }
  function tr(s) {
    if (lang === 'pl') return null;
    var row = dict[norm(s)];
    return row && row[IDX[lang]] ? row[IDX[lang]] : null;
  }

  function apply(root) {
    root = root || document.body;
    if (!root) return;
    document.documentElement.setAttribute('lang', lang === 'zh' ? 'zh-CN' : lang);
    if (lang === 'pl') return;
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null, false);
    var nodes = [], n;
    while ((n = walker.nextNode())) nodes.push(n);
    nodes.forEach(function (node) {
      var p = node.parentNode;
      if (!p || p.nodeName === 'SCRIPT' || p.nodeName === 'STYLE') return;
      var raw = node.nodeValue;
      if (!raw || !raw.trim()) return;
      var res = tr(raw);
      if (res != null) {
        var lead = raw.match(/^\s*/)[0], trail = raw.match(/\s*$/)[0];
        node.nodeValue = lead + res + trail;
      }
    });
    Array.prototype.forEach.call(root.querySelectorAll('[placeholder],[title],[aria-label]'), function (el) {
      ['placeholder', 'title', 'aria-label'].forEach(function (a) {
        var v = el.getAttribute(a);
        if (v) { var r = tr(v); if (r != null) el.setAttribute(a, r); }
      });
    });
  }

  function setLang(code) {
    if (SUPPORTED.indexOf(code) < 0) return;
    lang = code;
    try { localStorage.setItem(LS_LANG, code); } catch (e) {}
  }

  window.ACI18N = {
    get lang() { return lang; },
    supported: SUPPORTED.slice(),
    t: t,
    apply: apply,
    setLang: setLang,
    _rows: ROWS
  };

  // Skrypt ładowany na końcu <body> — cały statyczny DOM jest już dostępny.
  apply();
})();
