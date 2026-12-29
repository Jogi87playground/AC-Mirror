/* AC Mirror 1.0 — Dwukierunkowy Pulpit Zdalny (Windows <-> Android <-> Tablet) */
(function () {
  'use strict';

  var LS_PREFS = 'ac_mirror_prefs_v1';
  var prefs = loadPrefs();
  var devices = loadDevices();
  var activeIdx = prefs.activeIdx >= 0 && prefs.activeIdx < devices.length ? prefs.activeIdx : (devices.length ? 0 : -1);
  var editingIdx = activeIdx;
  var activeBase = '';
  var liveScreenTimer = null;
  var screenUrl = null;
  var lastHostStatus = null;

  function $(id) { return document.getElementById(id); }
  var I18N = window.ACI18N || null;
  function t(s) {
    var args = Array.prototype.slice.call(arguments, 1);
    if (I18N) return I18N.t.apply(null, [s].concat(args));
    return String(s).replace(/\{(\d+)\}/g, function (m, n) { return args[n] != null ? args[n] : m; });
  }
  function escapeHtml(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function vibrate(ms) {
    if (window.MirrorBridge && MirrorBridge.vibrate) { try { MirrorBridge.vibrate(ms || 12); return; } catch (e) {} }
    if (navigator.vibrate) { try { navigator.vibrate(ms || 12); } catch (e) {} }
  }
  var toastT = null;
  function toast(msg) {
    var el = $('ac-toast');
    el.textContent = t(msg);
    el.classList.add('show');
    clearTimeout(toastT);
    toastT = setTimeout(function () { el.classList.remove('show'); }, 2400);
  }

  function loadPrefs() {
    var d = { activeIdx: 0, rdMode: 'trackpad', rdModeAndroid: 'touch', rdQuality: 'HD', rdFps: 'auto', rdStream: 'mjpeg', rdOrient: 'auto', rdScale: 1 };
    try {
      var raw = localStorage.getItem(LS_PREFS);
      if (raw) {
        var p = JSON.parse(raw);
        for (var k in d) if (k in p) d[k] = p[k];
      }
    } catch (e) {}
    return d;
  }
  function savePrefs() {
    try { localStorage.setItem(LS_PREFS, JSON.stringify(prefs)); } catch (e) {}
  }

  function loadDevices() {
    try {
      if (window.MirrorBridge && MirrorBridge.getDevices) {
        var arr = JSON.parse(MirrorBridge.getDevices() || '[]');
        if (Array.isArray(arr)) return arr;
      }
      var raw = localStorage.getItem('ac_mirror_devices_fallback');
      if (raw) { var a = JSON.parse(raw); if (Array.isArray(a)) return a; }
    } catch (e) {}
    return [];
  }
  function saveDevices() {
    var s = JSON.stringify(devices);
    try {
      if (window.MirrorBridge && MirrorBridge.saveDevices) MirrorBridge.saveDevices(s);
      else localStorage.setItem('ac_mirror_devices_fallback', s);
    } catch (e) {}
  }

  function currentDevice() {
    return (activeIdx >= 0 && activeIdx < devices.length) ? devices[activeIdx] : null;
  }
  function isTargetAndroid() {
    var d = currentDevice();
    return !!(d && d.device_type === 'android');
  }

  // ================= ADRESY I FALLBACK (LAN -> Tailscale -> Tunel) =================
  function normTunnel(t) {
    var s = String(t || '').trim();
    if (!s) return '';
    return s.indexOf('http') === 0 ? s.replace(/\/+$/, '') : ('https://' + s).replace(/\/+$/, '');
  }
  function normTailscale(ts, defaultPort) {
    var s = String(ts || '').trim().replace(/^https?:\/\//i, '').replace(/\/+$/, '');
    if (!s) return '';
    if (s.indexOf(':') === -1) s += ':' + (defaultPort || '8766');
    return 'http://' + s;
  }
  function candidateBasesFor(dev) {
    if (!dev) return [];
    var bases = [];
    function push(u) { if (u && bases.indexOf(u) === -1) bases.push(u); }
    var mode = dev.mode || 'auto';
    var ip = (dev.ip || '').trim();
    var port = String(dev.port || '8766').trim() || '8766';
    var lanUrl = ip ? ('http://' + ip + ':' + port) : '';
    var tsUrl = normTailscale(dev.tailscale, port);
    var tunUrl = normTunnel(dev.tunnel);
    if (mode === 'lan') { push(lanUrl); push(tsUrl); }
    else if (mode === 'tunnel') { push(tunUrl); }
    else {
      if (activeBase && (activeBase === lanUrl || activeBase === tsUrl || activeBase === tunUrl)) push(activeBase);
      push(lanUrl); push(tsUrl); push(tunUrl);
    }
    return bases;
  }
  function authToken() {
    var d = currentDevice();
    return d ? String(d.token || '') : '';
  }

  // ================= NAWIGACJA ZAKLADEK =================
  function switchTab(tabId) {
    Array.prototype.forEach.call(document.querySelectorAll('.nav-tab'), function (el) {
      el.classList.toggle('active', el.getAttribute('data-tab') === tabId);
    });
    Array.prototype.forEach.call(document.querySelectorAll('.tab-panel'), function (el) {
      el.classList.toggle('active', el.id === tabId);
    });
    if (tabId === 'panel-host') refreshHostStatus();
  }
  $('navTabs').addEventListener('click', function (ev) {
    var tab = ev.target.closest('.nav-tab');
    if (tab) switchTab(tab.getAttribute('data-tab'));
  });
  $('hostStatusPill').addEventListener('click', function () { switchTab('panel-host'); });

  // ================= LISTA URZADZEN =================
  function renderDevices() {
    var box = $('devicesList');
    var cur = currentDevice();
    $('activeDeviceLabel').textContent = cur
      ? ((cur.device_type === 'android' ? '📱 ' : '🖥️ ') + cur.name + ' · ' + (cur.ip || cur.tailscale || cur.tunnel || t('brak adresu')))
      : t('Brak zapisanego urządzenia — zeskanuj QR lub dodaj');
    $('quickKeysWin').style.display = isTargetAndroid() ? 'none' : 'flex';
    $('quickKeysAndroid').style.display = isTargetAndroid() ? 'flex' : 'none';
    $('rdKeysWin').style.display = isTargetAndroid() ? 'none' : 'flex';
    $('rdKeysAndroid').style.display = isTargetAndroid() ? 'flex' : 'none';

    if (!devices.length) {
      box.innerHTML = '<div class="hint" style="padding:8px 2px">' + escapeHtml(t('Brak zapisanych urządzeń. Zeskanuj kod QR z komputera Windows (AC Mirror / AC Remote Host) albo z innego telefonu z AC Mirror.')) + '</div>';
      return;
    }
    var h = '';
    devices.forEach(function (d, i) {
      var ico = d.device_type === 'android' ? '📱' : '🖥️';
      var addrs = [];
      if (d.ip) addrs.push(d.ip + ':' + (d.port || 8766));
      if (d.tailscale) addrs.push('TS:' + d.tailscale);
      if (d.tunnel) addrs.push(t('Tunel'));
      h += '<div class="dev-card' + (i === activeIdx ? ' active' : '') + '" data-dev-idx="' + i + '">' +
        '<div class="dev-ico">' + ico + '</div>' +
        '<div class="dev-info">' +
        '<div class="dev-name">' + escapeHtml(d.name || t('Urządzenie')) + '</div>' +
        '<div class="dev-meta">' + escapeHtml(addrs.join(' · ') || t('Brak adresu')) + '</div>' +
        '</div>' +
        '<div class="dev-acts">' +
        '<div class="mini-btn go" data-dev-open="' + i + '">▶</div>' +
        '<div class="mini-btn" data-dev-edit="' + i + '">⚙</div>' +
        '<div class="mini-btn del" data-dev-del="' + i + '">✕</div>' +
        '</div></div>';
    });
    box.innerHTML = h;
  }

  function selectDevice(idx) {
    if (idx < 0 || idx >= devices.length) return;
    activeIdx = idx;
    editingIdx = idx;
    activeBase = '';
    prefs.activeIdx = idx;
    savePrefs();
    fillConnForm(devices[idx]);
    renderDevices();
  }

  $('devicesList').addEventListener('click', function (ev) {
    var openBtn = ev.target.closest('[data-dev-open]');
    if (openBtn) {
      ev.stopPropagation();
      selectDevice(parseInt(openBtn.getAttribute('data-dev-open'), 10));
      rd.open();
      return;
    }
    var editBtn = ev.target.closest('[data-dev-edit]');
    if (editBtn) {
      ev.stopPropagation();
      editingIdx = parseInt(editBtn.getAttribute('data-dev-edit'), 10);
      fillConnForm(devices[editingIdx]);
      switchTab('panel-conn');
      return;
    }
    var delBtn = ev.target.closest('[data-dev-del]');
    if (delBtn) {
      ev.stopPropagation();
      var di = parseInt(delBtn.getAttribute('data-dev-del'), 10);
      devices.splice(di, 1);
      if (activeIdx >= devices.length) activeIdx = devices.length - 1;
      editingIdx = activeIdx;
      saveDevices();
      renderDevices();
      toast('Usunięto urządzenie');
      return;
    }
    var card = ev.target.closest('[data-dev-idx]');
    if (card) {
      selectDevice(parseInt(card.getAttribute('data-dev-idx'), 10));
      vibrate(10);
    }
  });

  $('quickQrBtn').addEventListener('click', function () {
    switchTab('panel-conn');
    if (window.MirrorBridge && MirrorBridge.scanQr) MirrorBridge.scanQr();
    else toast('Skaner QR wymaga aplikacji Android');
  });
  $('quickAddBtn').addEventListener('click', function () {
    editingIdx = -1;
    fillConnForm({ name: '', device_type: 'windows', mode: 'auto', ip: '', port: '8766', tailscale: '', tunnel: '', token: '' });
    switchTab('panel-conn');
  });

  // ================= PODGLAD I AKCJE =================
  var lastActionErrT = 0;
  function reportActionError(xhr) {
    var now = Date.now();
    if (now - lastActionErrT < 2500) return;
    lastActionErrT = now;
    var msg = '';
    if (xhr.status === 401) {
      msg = 'Odrzucono polecenie — zły token (401)';
    } else {
      try {
        var j = JSON.parse(xhr.responseText || '{}');
        msg = j.message || j.error || '';
      } catch (e) {}
      msg = msg ? t(msg) : t('Polecenie odrzucone (HTTP {0})', xhr.status);
    }
    toast(msg);
  }

  function sendAction(action, params) {
    var dev = currentDevice();
    var bases = candidateBasesFor(dev);
    if (!bases.length) return;
    var payload = JSON.stringify({ action: action, params: params || {} });
    var idx = 0;
    function attempt() {
      if (idx >= bases.length) return;
      var base = bases[idx++];
      var xhr = new XMLHttpRequest();
      xhr.open('POST', base + '/api/action', true);
      xhr.timeout = 5000;
      var tk = authToken();
      if (tk) xhr.setRequestHeader('X-AC-Token', tk);
      xhr.setRequestHeader('Content-Type', 'application/json');
      xhr.onreadystatechange = function () {
        if (xhr.readyState !== 4) return;
        if (xhr.status >= 200 && xhr.status < 300) activeBase = base;
        else if (xhr.status === 0 || xhr.status >= 500) { if (activeBase === base) activeBase = ''; attempt(); }
        else reportActionError(xhr);
      };
      try { xhr.send(payload); } catch (e) { attempt(); }
    }
    attempt();
  }

  function fetchScreen() {
    var dev = currentDevice();
    var bases = candidateBasesFor(dev);
    if (!bases.length) { toast('Wybierz lub dodaj urządzenie'); return; }
    var idx = 0;
    function attempt() {
      if (idx >= bases.length) return;
      var base = bases[idx++];
      var xhr = new XMLHttpRequest();
      xhr.open('GET', base + '/api/screen?w=1024&q=65&cursor=1', true);
      xhr.responseType = 'blob';
      xhr.timeout = 8000;
      var tk = authToken();
      if (tk) xhr.setRequestHeader('X-AC-Token', tk);
      xhr.onreadystatechange = function () {
        if (xhr.readyState !== 4) return;
        if (xhr.status === 200 && xhr.response) {
          activeBase = base;
          if (screenUrl) URL.revokeObjectURL(screenUrl);
          screenUrl = URL.createObjectURL(xhr.response);
          $('screenImg').src = screenUrl;
          $('screenImg').style.display = 'block';
          $('screenPlaceholder').style.display = 'none';
        } else if (xhr.status !== 401) {
          if (activeBase === base) activeBase = '';
          attempt();
        }
      };
      xhr.send();
    }
    attempt();
  }

  $('screenRefreshBtn').addEventListener('click', fetchScreen);
  $('screenLiveBtn').addEventListener('click', function () {
    if (liveScreenTimer) {
      clearInterval(liveScreenTimer); liveScreenTimer = null;
      $('screenLiveBtn').textContent = t('Live OFF');
    } else {
      fetchScreen();
      liveScreenTimer = setInterval(fetchScreen, 1200);
      $('screenLiveBtn').textContent = t('Live ON');
    }
  });
  $('screenImg').addEventListener('click', function () { rd.open(); });
  $('screenFullBtn').addEventListener('click', function () { rd.open(); });

  // Maly touchpad (z przytrzymaniem i 2-palcowym PPM)
  (function initTouchpad() {
    var tp = $('touchpad');
    var pts = {}, sx = 0, sy = 0, lx = 0, ly = 0, maxD = 0, longT = null, longF = false, twoT = 0, twoF = false, btn0 = 0;
    tp.addEventListener('pointerdown', function (ev) {
      ev.preventDefault();
      try { tp.setPointerCapture(ev.pointerId); } catch (e) {}
      pts[ev.pointerId] = { x: ev.clientX, y: ev.clientY };
      var cnt = Object.keys(pts).length;
      if (cnt === 1) {
        sx = lx = ev.clientX; sy = ly = ev.clientY; maxD = 0; longF = false; twoF = false; btn0 = ev.button || 0;
        clearTimeout(longT);
        if (ev.pointerType !== 'mouse') {
          longT = setTimeout(function () {
            if (Object.keys(pts).length === 1 && maxD < 14) {
              longF = true; sendAction('mouse_click', { button: 'right' }); vibrate(30);
            }
          }, 520);
        }
      } else if (cnt === 2) { clearTimeout(longT); twoT = Date.now(); twoF = false; }
    });
    tp.addEventListener('pointermove', function (ev) {
      if (!pts[ev.pointerId]) return;
      if (!ev.buttons && ev.pointerType === 'mouse') return;
      var dx = ev.clientX - lx, dy = ev.clientY - ly;
      pts[ev.pointerId] = { x: ev.clientX, y: ev.clientY };
      if (Object.keys(pts).length === 1) {
        lx = ev.clientX; ly = ev.clientY;
        var d0 = Math.hypot(ev.clientX - sx, ev.clientY - sy);
        if (d0 > maxD) maxD = d0;
        if (maxD > 14) clearTimeout(longT);
        if (maxD > 6 && !longF) sendAction('mouse_move', { dx: Math.round(dx * 1.6), dy: Math.round(dy * 1.6) });
      }
    });
    function end(ev, canc) {
      if (!pts[ev.pointerId]) return;
      var wasTwo = Object.keys(pts).length >= 2;
      delete pts[ev.pointerId];
      clearTimeout(longT);
      if (!canc && wasTwo && !twoF && Date.now() - twoT < 450) {
        twoF = true; sendAction('mouse_click', { button: 'right' }); vibrate(20);
      } else if (!canc && !twoF && !longF && Object.keys(pts).length === 0 && maxD <= 12) {
        sendAction('mouse_click', { button: btn0 === 2 ? 'right' : 'left' });
      }
    }
    tp.addEventListener('pointerup', function (ev) { end(ev, false); });
    tp.addEventListener('pointercancel', function (ev) { end(ev, true); });
    tp.addEventListener('contextmenu', function (ev) { ev.preventDefault(); });
  })();

  $('tpadLpm').addEventListener('click', function () { sendAction('mouse_click', { button: 'left' }); });
  $('tpadPpm').addEventListener('click', function () { sendAction('mouse_click', { button: 'right' }); });
  $('tpadScrollUp').addEventListener('click', function () { sendAction('mouse_scroll', { delta: 1 }); });
  $('tpadScrollDown').addEventListener('click', function () { sendAction('mouse_scroll', { delta: -1 }); });
  $('pcTypeBtn').addEventListener('click', function () { var t = $('pcTextInput').value; if (t) { sendAction('type_text', { text: t, enter: false }); $('pcTextInput').value = ''; } });
  $('pcTypeEnterBtn').addEventListener('click', function () { var t = $('pcTextInput').value; if (t) { sendAction('type_text', { text: t, enter: true }); $('pcTextInput').value = ''; } });
  $('keyEnter').addEventListener('click', function () { sendAction('key', { key: 'enter' }); });
  $('keyEsc').addEventListener('click', function () { sendAction('key', { key: 'esc' }); });
  $('keyBksp').addEventListener('click', function () { sendAction('key', { key: 'backspace' }); });
  $('keyAltTab').addEventListener('click', function () { sendAction('key', { key: 'alt_tab' }); });
  $('sysVolDown').addEventListener('click', function () { sendAction('key', { key: 'vol_down' }); });
  $('sysMute').addEventListener('click', function () { sendAction('key', { key: 'vol_mute' }); });
  $('sysVolUp').addEventListener('click', function () { sendAction('key', { key: 'vol_up' }); });
  $('sysMonitorOff').addEventListener('click', function () { sendAction('monitor_off', {}); });
  $('sysLockPc').addEventListener('click', function () { sendAction('lock_pc', {}); });
  $('andBack').addEventListener('click', function () { sendAction('key', { key: 'android_back' }); });
  $('andHome').addEventListener('click', function () { sendAction('key', { key: 'android_home' }); });
  $('andRecents').addEventListener('click', function () { sendAction('key', { key: 'android_recents' }); });
  $('andNotif').addEventListener('click', function () { sendAction('key', { key: 'android_notifications' }); });
  $('andWake').addEventListener('click', function () { sendAction('key', { key: 'android_wake' }); });
  $('andLock').addEventListener('click', function () { sendAction('key', { key: 'android_lock' }); });

  // ================= PELNOEKRANOWY PULPIT ZDALNY =================
  var rd = (function () {
    var view = $('rdView'), stage = $('rdStage'), img = $('rdImg'), curEl = $('rdCursor');
    var bar = $('rdBar'), statusEl = $('rdStatus'), input = $('rdInput');
    var BLANK_GIF = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
    var QUALITY = {
      LITE: { w: 720, q: 48 },
      SD: { w: 960, q: 55 },
      HD: { w: 1440, q: 66 },
      FHD: { w: 1920, q: 78 }
    };
    var QORDER = ['LITE', 'SD', 'HD', 'FHD'];
    var FPS_PRESETS = {
      auto: { fps: 18, targetMs: 0, minRest: 35, label: 'Std' },
      '10': { fps: 10, targetMs: 100, minRest: 45, label: t('{0} kl/s', 10) },
      '14': { fps: 14, targetMs: 71, minRest: 30, label: t('{0} kl/s', 14) },
      '30': { fps: 30, targetMs: 33, minRest: 8, label: t('{0} kl/s', 30) }
    };
    var FPS_ORDER = ['auto', '10', '14', '30'];
    var STREAM_MODES = ['mjpeg', 'jpeg'];
    var MODES = ['trackpad', 'touch', 'pad'];
    var ORIENTS = ['auto', 'landscape', 'portrait'];
    var mode = MODES.indexOf(prefs.rdMode) >= 0 ? prefs.rdMode : 'trackpad';
    var quality = QUALITY[prefs.rdQuality] ? prefs.rdQuality : 'HD';
    var fpsCap = FPS_PRESETS[String(prefs.rdFps)] ? String(prefs.rdFps) : 'auto';
    var streamMode = STREAM_MODES.indexOf(prefs.rdStream) >= 0 ? prefs.rdStream : 'mjpeg';
    var orient = ORIENTS.indexOf(prefs.rdOrient) >= 0 ? prefs.rdOrient : 'auto';
    var isOpen = false, frameUrl = null, frameXhr = null, frameTimer = null, statusTimer = null;
    var mjpegActive = false, mjpegLoaded = false, mjpegFallback = false, mjpegWatchdog = null, mjpegPoll = null;
    var imgW = 0, imgH = 0, baseW = 0, baseH = 0, zoom = 1, tx = 0, ty = 0;
    var cur = { x: 0.5, y: 0.5 }, lastLocalInput = 0, rightNext = false;
    var fpsCount = 0, fpsT = Date.now(), fps = 0, lastLatency = 0, statusErr = '', frameBaseIdx = 0;
    var q = [], qBusy = false, moveTimer = null;

    function tp() { return mode !== 'touch'; }
    function clamp01(v) { return v < 0 ? 0 : v > 1 ? 1 : v; }
    function preferredModeForCurrent() {
      var m = isTargetAndroid() ? prefs.rdModeAndroid : prefs.rdMode;
      return MODES.indexOf(m) >= 0 ? m : (isTargetAndroid() ? 'touch' : 'trackpad');
    }
    function persist() {
      if (isTargetAndroid()) prefs.rdModeAndroid = mode;
      else prefs.rdMode = mode;
      prefs.rdQuality = quality; prefs.rdFps = fpsCap;
      prefs.rdStream = streamMode; prefs.rdOrient = orient;
      savePrefs(); syncCtrlChips();
    }
    function bridgeFull(on) {
      if (window.MirrorBridge && MirrorBridge.setDesktopFullscreen) {
        try { MirrorBridge.setDesktopFullscreen(!!on, orient); } catch (e) {}
      }
    }
    function showRipple(px, py, isRight) {
      var el = document.createElement('div');
      el.className = 'rd-ripple' + (isRight ? ' right' : '');
      el.style.left = Math.round(px) + 'px'; el.style.top = Math.round(py) + 'px';
      stage.appendChild(el);
      setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 420);
    }
    function cursorStagePos() { return { x: tx + cur.x * baseW * zoom, y: ty + cur.y * baseH * zoom }; }

    function rdSend(action, params) {
      var last = q.length ? q[q.length - 1] : null;
      if (last && action === 'mouse_move_abs' && last.action === 'mouse_move_abs') last.params = params;
      else if (last && action === 'mouse_move' && last.action === 'mouse_move') { last.params.dx += params.dx; last.params.dy += params.dy; }
      else if (last && action === 'mouse_scroll' && last.action === 'mouse_scroll') last.params.delta += params.delta;
      else q.push({ action: action, params: params || {} });
      pump();
    }
    function pump() {
      if (qBusy || !q.length) return;
      var bases = candidateBasesFor(currentDevice());
      if (!bases.length) { q = []; return; }
      var item = q.shift();
      qBusy = true;
      var payload = JSON.stringify(item), idx = 0;
      function attempt() {
        if (idx >= bases.length) { qBusy = false; pump(); return; }
        var base = bases[idx++];
        var xhr = new XMLHttpRequest();
        xhr.open('POST', base + '/api/action', true);
        xhr.timeout = 4000;
        var tk = authToken();
        if (tk) xhr.setRequestHeader('X-AC-Token', tk);
        xhr.setRequestHeader('Content-Type', 'application/json');
        xhr.onloadend = function () {
          if (xhr.status >= 200 && xhr.status < 300) { activeBase = base; qBusy = false; pump(); }
          else if (xhr.status === 0 || xhr.status >= 500) { if (activeBase === base) activeBase = ''; attempt(); }
          else { reportActionError(xhr); qBusy = false; pump(); }
        };
        try { xhr.send(payload); } catch (e) { attempt(); }
      }
      attempt();
    }
    function queueMove() {
      if (moveTimer) return;
      moveTimer = setTimeout(function () {
        moveTimer = null;
        if (mode !== 'pad' && !isTargetAndroid()) rdSend('mouse_move_abs', { nx: cur.x, ny: cur.y });
      }, 30);
    }
    function flushMove() {
      if (moveTimer) {
        clearTimeout(moveTimer); moveTimer = null;
        if (mode !== 'pad' && !isTargetAndroid()) rdSend('mouse_move_abs', { nx: cur.x, ny: cur.y });
      }
    }

    function stopVideo() {
      clearTimeout(frameTimer); frameTimer = null;
      clearTimeout(mjpegWatchdog); mjpegWatchdog = null;
      clearInterval(mjpegPoll); mjpegPoll = null;
      if (frameXhr) { try { frameXhr.abort(); } catch (e) {} frameXhr = null; }
      img.onload = null;
      img.onerror = null;
      if (mjpegActive) {
        mjpegActive = false;
        mjpegLoaded = false;
        try { img.src = BLANK_GIF; } catch (e) {}
      }
      if (frameUrl) {
        try { URL.revokeObjectURL(frameUrl); } catch (e) {}
        frameUrl = null;
      }
    }

    function ensureLayout() {
      if (mode === 'pad') {
        if (!baseW || !baseH) layout(true);
        return;
      }
      var nw = img.naturalWidth || 0, nh = img.naturalHeight || 0;
      if (nw > 1 && nh > 1) {
        if (mjpegActive && !mjpegLoaded) {
          clearTimeout(mjpegWatchdog); mjpegWatchdog = null;
          clearInterval(mjpegPoll); mjpegPoll = null;
          mjpegLoaded = true;
          statusErr = '';
        }
        if (nw !== imgW || nh !== imgH || !baseW || !baseH) {
          imgW = nw; imgH = nh; layout(!baseW || !baseH);
        }
      }
    }

    function startVideo() {
      stopVideo();
      if (!isOpen || mode === 'pad') return;
      if (streamMode === 'mjpeg' && !mjpegFallback) startMjpeg();
      else loadFrame();
    }

    function nextFrame(delay) {
      clearTimeout(frameTimer);
      if (isOpen && mode !== 'pad') {
        frameTimer = setTimeout(function () {
          if (streamMode === 'mjpeg' && !mjpegFallback) startMjpeg();
          else loadFrame();
        }, delay);
      }
    }

    function startMjpeg() {
      if (!isOpen || mode === 'pad') return;
      var bases = candidateBasesFor(currentDevice());
      if (!bases.length) { statusErr = t('Brak adresu urządzenia'); renderStatus(); return; }
      var base = bases[frameBaseIdx % bases.length];
      var p = QUALITY[quality];
      var fp = FPS_PRESETS[fpsCap] || FPS_PRESETS.auto;
      var tk = authToken();
      var url = base + '/api/stream?w=' + p.w + '&q=' + p.q + '&fps=' + fp.fps +
        '&cursor=' + (mode === 'touch' ? 1 : 0) +
        (tk ? '&token=' + encodeURIComponent(tk) : '') +
        '&_t=' + Date.now();
      mjpegActive = true;
      mjpegLoaded = false;
      statusErr = t('Łączenie (MJPEG)…');
      renderStatus();
      clearTimeout(mjpegWatchdog);
      clearInterval(mjpegPoll);
      // W starszym WebView <img src=".../api/stream"> czasem renderuje MJPEG bez zdarzenia onload — wykrywamy naturalWidth
      mjpegPoll = setInterval(function () {
        if (!isOpen || !mjpegActive) { clearInterval(mjpegPoll); mjpegPoll = null; return; }
        if (img.naturalWidth > 1 && img.naturalHeight > 1) {
          activeBase = base;
          frameBaseIdx = 0;
          ensureLayout();
          renderStatus();
        }
      }, 180);
      mjpegWatchdog = setTimeout(function () {
        if (!isOpen || !mjpegActive || mjpegLoaded) return;
        if (img.naturalWidth > 1 && img.naturalHeight > 1) {
          activeBase = base;
          frameBaseIdx = 0;
          ensureLayout();
          renderStatus();
          return;
        }
        // Brak pierwszej klatki w 4.5s — sprawdz JPEG fallback lub nastepna trase
        stopVideo();
        mjpegFallback = true;
        statusErr = t('Przełączam na tryb JPEG…');
        renderStatus();
        loadFrame();
      }, 4500);
      img.onload = function () {
        if (!isOpen || !mjpegActive) return;
        clearTimeout(mjpegWatchdog); mjpegWatchdog = null;
        clearInterval(mjpegPoll); mjpegPoll = null;
        activeBase = base;
        frameBaseIdx = 0;
        mjpegLoaded = true;
        statusErr = '';
        ensureLayout();
        renderStatus();
      };
      img.onerror = function () {
        if (!isOpen || !mjpegActive) return;
        clearTimeout(mjpegWatchdog); mjpegWatchdog = null;
        var wasLoaded = mjpegLoaded;
        stopVideo();
        if (!wasLoaded) {
          // Starszy serwer bez /api/stream albo nieosiagalny pierwszy adres -> automatyczny fallback na JPEG
          mjpegFallback = true;
          statusErr = t('Przełączam na tryb JPEG…');
          renderStatus();
          loadFrame();
        } else {
          statusErr = t('Strumień przerwany — ponawiam…');
          renderStatus();
          nextFrame(900);
        }
      };
      img.src = url;
    }

    function loadFrame() {
      if (!isOpen || mode === 'pad') return;
      var bases = candidateBasesFor(currentDevice());
      if (!bases.length) { statusErr = t('Brak adresu urządzenia'); renderStatus(); return; }
      var base = bases[frameBaseIdx % bases.length];
      var p = QUALITY[quality], t0 = Date.now();
      var fp = FPS_PRESETS[fpsCap] || FPS_PRESETS.auto;
      var xhr = new XMLHttpRequest();
      frameXhr = xhr;
      xhr.open('GET', base + '/api/screen?w=' + p.w + '&q=' + p.q + '&cursor=' + (mode === 'touch' ? 1 : 0), true);
      xhr.responseType = 'blob';
      xhr.timeout = 8000;
      var tk = authToken();
      if (tk) xhr.setRequestHeader('X-AC-Token', tk);
      xhr.onloadend = function () {
        if (frameXhr !== xhr) return;
        frameXhr = null;
        if (!isOpen || mode === 'pad') return;
        if (xhr.status === 200 && xhr.response) {
          activeBase = base; frameBaseIdx = 0; lastLatency = Date.now() - t0; statusErr = '';
          var ch = xhr.getResponseHeader('X-Cursor');
          if (ch && mode === 'trackpad' && !drag && Date.now() - lastLocalInput >= 900) {
            var a = ch.split(','), cx = parseFloat(a[0]), cy = parseFloat(a[1]);
            if (isFinite(cx) && isFinite(cy)) { cur.x = clamp01(cx); cur.y = clamp01(cy); placeCursor(); }
          }
          var url = URL.createObjectURL(xhr.response);
          img.onload = function () {
            if (frameUrl && frameUrl !== url) URL.revokeObjectURL(frameUrl);
            frameUrl = url;
            if (img.naturalWidth !== imgW || img.naturalHeight !== imgH) {
              imgW = img.naturalWidth; imgH = img.naturalHeight; layout(true);
            }
            fpsCount++;
            var elapsed = Date.now() - t0;
            var delay = fp.targetMs > 0 ? Math.max(fp.minRest, fp.targetMs - elapsed) : fp.minRest;
            nextFrame(delay);
          };
          img.onerror = function () { URL.revokeObjectURL(url); nextFrame(600); };
          img.src = url;
        } else {
          if (xhr.status !== 401 && bases.length > 1) {
            if (activeBase === base) activeBase = '';
            frameBaseIdx = (frameBaseIdx + 1) % bases.length;
          }
          statusErr = xhr.status === 401 ? t('Zły token (401)') :
            xhr.status === 503 ? t('Oczekiwanie na obraz (uruchom ekran na telefonie)…') : t('Brak połączenia — ponawiam…');
          renderStatus();
          nextFrame(bases.length > 1 && xhr.status === 0 ? 350 : 1200);
        }
      };
      try { xhr.send(); } catch (e) { nextFrame(1200); }
    }

    function renderStatus() {
      var now = Date.now();
      if (now - fpsT >= 1000) { fps = Math.round(fpsCount * 1000 / (now - fpsT)); fpsCount = 0; fpsT = now; }
      ensureLayout();
      statusEl.classList.toggle('err', !!statusErr);
      if (mode === 'pad' && !statusErr) { statusEl.textContent = t('▣ Sam touchpad'); return; }
      if (mjpegActive && !statusErr) {
        var fp = FPS_PRESETS[fpsCap] || FPS_PRESETS.auto;
        statusEl.textContent = quality + ' · MJPEG · ' + fp.label + (zoom > 1.01 ? ' · ' + zoom.toFixed(1) + '×' : '');
        return;
      }
      statusEl.textContent = statusErr || (quality + ' · ' + t('{0} kl/s', fps) + ' · ' + lastLatency + ' ms' + (zoom > 1.01 ? ' · ' + zoom.toFixed(1) + '×' : ''));
    }

    function stageSize() { return { w: stage.clientWidth, h: stage.clientHeight }; }
    function layout(resetZoom) {
      var s = stageSize();
      if (mode === 'pad') { baseW = s.w || 1; baseH = s.h || 1; zoom = 1; tx = 0; ty = 0; placeCursor(); return; }
      if (!imgW || !imgH || !s.w || !s.h) return;
      var k = Math.min(s.w / imgW, s.h / imgH);
      baseW = imgW * k; baseH = imgH * k;
      img.style.width = baseW + 'px'; img.style.height = baseH + 'px';
      if (resetZoom) zoom = 1;
      clampPan(); apply();
    }
    function clampPan() {
      var s = stageSize(), w = baseW * zoom, h = baseH * zoom;
      tx = w <= s.w ? (s.w - w) / 2 : Math.min(0, Math.max(s.w - w, tx));
      ty = h <= s.h ? (s.h - h) / 2 : Math.min(0, Math.max(s.h - h, ty));
    }
    function apply() { img.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + zoom + ')'; placeCursor(); }
    function placeCursor() {
      if (mode !== 'trackpad' || !baseW) { curEl.style.display = 'none'; return; }
      curEl.style.display = 'block';
      curEl.style.transform = 'translate(' + (tx + cur.x * baseW * zoom) + 'px,' + (ty + cur.y * baseH * zoom) + 'px)';
    }
    function toNorm(px, py) {
      ensureLayout();
      if (baseW > 0 && baseH > 0) {
        var nx = clamp01((px - tx) / (baseW * zoom));
        var ny = clamp01((py - ty) / (baseH * zoom));
        if (isFinite(nx) && isFinite(ny)) return { x: nx, y: ny };
      }
      var sr = stage.getBoundingClientRect();
      var ir = img.getBoundingClientRect();
      if (ir.width > 1 && ir.height > 1) {
        return {
          x: clamp01((px + sr.left - ir.left) / ir.width),
          y: clamp01((py + sr.top - ir.top) / ir.height)
        };
      }
      var s = stageSize();
      return {
        x: clamp01(s.w > 0 ? px / s.w : 0.5),
        y: clamp01(s.h > 0 ? py / s.h : 0.5)
      };
    }
    function zoomAt(z, px, py) {
      z = Math.max(1, Math.min(5, z));
      var ix = (px - tx) / zoom, iy = (py - ty) / zoom;
      zoom = z; tx = px - ix * zoom; ty = py - iy * zoom;
      clampPan(); apply();
    }
    function followCursor() {
      if (zoom <= 1.01) return;
      var s = stageSize(), m = 48, cx = tx + cur.x * baseW * zoom, cy = ty + cur.y * baseH * zoom;
      if (cx < m) tx += m - cx; else if (cx > s.w - m) tx -= cx - (s.w - m);
      if (cy < m) ty += m - cy; else if (cy > s.h - m) ty -= cy - (s.h - m);
      clampPan(); apply();
    }

    // ---- Gesty (z naprawionym PPM i obsluga Android touch_swipe/touch_tap) ----
    var pts = {}, g = null, drag = false, dragLock = false, dragStartNorm = null, longTimer = null, pendingTap = null;
    function pcount() { return Object.keys(pts).length; }
    function rel(ev) { var r = stage.getBoundingClientRect(); return { x: ev.clientX - r.left, y: ev.clientY - r.top }; }
    function twoPts() { var k = Object.keys(pts); return k.length >= 2 ? [pts[k[0]], pts[k[1]]] : null; }
    function dist(ps) { return Math.hypot(ps[0].x - ps[1].x, ps[0].y - ps[1].y) || 1; }
    function mid(ps) { return { x: (ps[0].x + ps[1].x) / 2, y: (ps[0].y + ps[1].y) / 2 }; }
    function setRight(on) { rightNext = on; $('rdRight').classList.toggle('on', on); }
    function setDragLock(on, silent) {
      var want = !!on;
      if (want === dragLock) return;
      dragLock = want;
      var btn = $('rdDrag');
      btn.classList.toggle('on', dragLock);
      btn.textContent = dragLock ? t('✋ Puść') : t('✋ Złap');
      if (dragLock) {
        setRight(false);
        if (!isTargetAndroid()) {
          flushMove();
          if (mode === 'pad') rdSend('mouse_button', { button: 'left', down: true });
          else rdSend('mouse_button', { button: 'left', down: true, nx: cur.x, ny: cur.y });
          if (!silent) toast('Złapano — przesuń palcem, aby przenieść okno; kliknij „Puść” lub stuknij ekran');
        } else {
          if (!silent) toast('Przesuń palcem po ekranie, aby przeciągnąć okno lub listę');
        }
        vibrate(14);
      } else {
        if (drag) endDrag();
        if (!isTargetAndroid()) {
          flushMove();
          if (mode === 'pad') rdSend('mouse_button', { button: 'left', down: false });
          else rdSend('mouse_button', { button: 'left', down: false, nx: cur.x, ny: cur.y });
        }
        vibrate(10);
      }
    }

    function clickAt(btn, nx, ny, dbl) {
      if (pendingTap) { clearTimeout(pendingTap); pendingTap = null; }
      flushMove();
      if (isTargetAndroid()) {
        rdSend('touch_tap', { nx: nx == null ? cur.x : nx, ny: ny == null ? cur.y : ny, long: btn === 'right', double: !!dbl });
      } else if (mode === 'pad') {
        rdSend('mouse_click', { button: btn, double: !!dbl });
      } else {
        rdSend('mouse_click', { button: btn, nx: nx, ny: ny, double: !!dbl });
      }
    }
    function fireRightClick(stagePt) {
      setRight(false);
      if (mode === 'touch') {
        var nn = toNorm(stagePt.x, stagePt.y); cur.x = nn.x; cur.y = nn.y;
        clickAt('right', nn.x, nn.y); showRipple(stagePt.x, stagePt.y, true);
      } else if (mode === 'pad') {
        clickAt('right', null, null);
        showRipple(stagePt ? stagePt.x : stage.clientWidth / 2, stagePt ? stagePt.y : stage.clientHeight / 2, true);
      } else {
        clickAt('right', cur.x, cur.y);
        var cp = cursorStagePos(); showRipple(cp.x, cp.y, true);
      }
      vibrate(32);
    }
    function startDrag(nx, ny) {
      if (pendingTap) { clearTimeout(pendingTap); pendingTap = null; }
      flushMove();
      dragStartNorm = { x: nx, y: ny, t: Date.now() };
      if (!isTargetAndroid()) {
        if (mode === 'pad') rdSend('mouse_button', { button: 'left', down: true });
        else rdSend('mouse_button', { button: 'left', down: true, nx: nx, ny: ny });
      }
      drag = true; vibrate(12);
    }
    function endDrag() {
      if (!drag) return;
      if (moveTimer) { clearTimeout(moveTimer); moveTimer = null; }
      if (isTargetAndroid() && dragStartNorm) {
        var dur = Math.max(120, Math.min(900, Date.now() - dragStartNorm.t));
        rdSend('touch_swipe', { x1: dragStartNorm.x, y1: dragStartNorm.y, x2: cur.x, y2: cur.y, duration_ms: dur });
      } else if (mode === 'pad') {
        rdSend('mouse_button', { button: 'left', down: false });
      } else {
        rdSend('mouse_button', { button: 'left', down: false, nx: cur.x, ny: cur.y });
      }
      drag = false; dragStartNorm = null;
    }

    stage.addEventListener('pointerdown', function (ev) {
      ev.preventDefault();
      try { stage.setPointerCapture(ev.pointerId); } catch (e) {}
      var p = rel(ev), now = Date.now();
      pts[ev.pointerId] = { x: p.x, y: p.y, sx: p.x, sy: p.y };
      var n = pcount();
      if (n === 1) {
        var ptrBtn = ev.button === 2 ? 'right' : (ev.button === 1 ? 'middle' : 'left');
        g = { kind: 'one', t0: now, maxDist: 0, sx: p.x, sy: p.y, afterTap: !!pendingTap, ptrBtn: ptrBtn };
        clearTimeout(longTimer);
        if (ptrBtn === 'left' && ev.pointerType !== 'mouse' && !g.afterTap) {
          longTimer = setTimeout(function () {
            if (g && g.kind === 'one' && g.maxDist < 22 && !drag) { g.kind = 'done'; fireRightClick(p); }
          }, 520);
        }
      } else if (n === 2) {
        clearTimeout(longTimer); if (drag) endDrag();
        var ps = twoPts();
        g = { kind: 'two', t0: g && g.kind === 'one' ? g.t0 : now, t2: now, decided: null,
              d0: dist(ps), m0: mid(ps), lastD: dist(ps), lastM: mid(ps), acc: 0 };
      } else { clearTimeout(longTimer); g = { kind: 'done' }; }
    });

    stage.addEventListener('pointermove', function (ev) {
      var pt = pts[ev.pointerId]; if (!pt || !g) return;
      var p = rel(ev), dx = p.x - pt.x, dy = p.y - pt.y;
      pt.x = p.x; pt.y = p.y;
      if (g.kind === 'one') {
        var d0 = Math.hypot(p.x - g.sx, p.y - g.sy);
        if (d0 > g.maxDist) g.maxDist = d0;
        if (g.maxDist >= 22) clearTimeout(longTimer);
        if (tp()) {
          if (g.maxDist < 8) return;
          if ((g.afterTap || (dragLock && isTargetAndroid())) && !drag) startDrag(cur.x, cur.y);
          var acc = 1 + Math.min(2.2, Math.hypot(dx, dy) / 10);
          if (mode === 'pad') rdSend('mouse_move', { dx: Math.round(dx * acc * 1.4), dy: Math.round(dy * acc * 1.4) });
          else {
            ensureLayout();
            var bw = baseW > 0 ? baseW : (stage.clientWidth || 1);
            var bh = baseH > 0 ? baseH : (stage.clientHeight || 1);
            cur.x = clamp01(cur.x + dx * acc / (bw * zoom));
            cur.y = clamp01(cur.y + dy * acc / (bh * zoom));
            lastLocalInput = Date.now(); placeCursor(); followCursor(); queueMove();
          }
        } else {
          if (dragLock && !isTargetAndroid()) {
            var nnL = toNorm(p.x, p.y); cur.x = nnL.x; cur.y = nnL.y; lastLocalInput = Date.now(); queueMove();
          } else {
            if (g.maxDist >= 22 && !drag && g.ptrBtn === 'left') {
              clearTimeout(longTimer);
              var s0 = toNorm(g.sx, g.sy); cur.x = s0.x; cur.y = s0.y; startDrag(s0.x, s0.y);
            }
            if (drag) { var nn = toNorm(p.x, p.y); cur.x = nn.x; cur.y = nn.y; lastLocalInput = Date.now(); queueMove(); }
          }
        }
      } else if (g.kind === 'two') {
        var ps = twoPts(); if (!ps) return;
        var d = dist(ps), m = mid(ps);
        if (!g.decided) {
          var dd = Math.abs(d - g.d0), dm = Math.hypot(m.x - g.m0.x, m.y - g.m0.y);
          if (dd > 30 && dd > dm && mode !== 'pad') g.decided = 'pinch';
          else if (dm > 26) g.decided = 'scroll';
        }
        if (g.decided === 'pinch') {
          zoomAt(zoom * d / g.lastD, m.x, m.y); tx += m.x - g.lastM.x; ty += m.y - g.lastM.y; clampPan(); apply();
        } else if (g.decided === 'scroll') {
          g.acc += m.y - g.lastM.y;
          while (Math.abs(g.acc) >= 30) {
            var st = g.acc > 0 ? 1 : -1;
            rdSend('mouse_scroll', { delta: st }); g.acc -= st * 30;
          }
        }
        g.lastD = d; g.lastM = m;
      }
    });

    function onUp(ev, canc) {
      var pt = pts[ev.pointerId]; if (!pt) return;
      delete pts[ev.pointerId];
      var n = pcount(), now = Date.now(); if (!g) return;
      if (g.kind === 'one') {
        clearTimeout(longTimer);
        if (drag) {
          endDrag();
          if (dragLock && isTargetAndroid()) setDragLock(false, true);
        } else if (dragLock && !isTargetAndroid()) {
          if (!tp() || (!canc && g.maxDist < 22)) setDragLock(false, true);
        } else if (!canc && g.maxDist < 22 && (g.ptrBtn === 'right' || now - g.t0 < 540)) {
          var btn = (g.ptrBtn === 'right' || rightNext) ? 'right' : (g.ptrBtn === 'middle' ? 'middle' : 'left');
          if (btn === 'right') fireRightClick(pt);
          else if (tp()) {
            if (pendingTap) {
              clearTimeout(pendingTap); pendingTap = null;
              clickAt('left', cur.x, cur.y, true);
              var cp2 = mode === 'pad' ? pt : cursorStagePos(); showRipple(cp2.x, cp2.y, false);
            } else {
              var tapPt = { x: pt.x, y: pt.y };
              pendingTap = setTimeout(function () {
                pendingTap = null; clickAt(btn, cur.x, cur.y);
                var cp1 = mode === 'pad' ? tapPt : cursorStagePos(); showRipple(cp1.x, cp1.y, false);
              }, 220);
            }
            vibrate(8);
          } else {
            var nn = toNorm(pt.x, pt.y); cur.x = nn.x; cur.y = nn.y;
            clickAt(btn, nn.x, nn.y); showRipple(pt.x, pt.y, false); vibrate(8);
          }
        }
        if (n === 0) g = null;
      } else if (g.kind === 'two') {
        if (!canc && !g.decided && !g.tapped && now - (g.t2 || g.t0) < 460) {
          g.tapped = true; fireRightClick(g.m0);
        }
        if (n === 0) g = null;
      } else if (n === 0) g = null;
    }
    stage.addEventListener('pointerup', function (ev) { onUp(ev, false); });
    stage.addEventListener('pointercancel', function (ev) { onUp(ev, true); });
    stage.addEventListener('contextmenu', function (ev) { ev.preventDefault(); });

    // Klawiatura
    var prevVal = '';
    input.addEventListener('input', function () {
      var v = input.value, i = 0;
      while (i < v.length && i < prevVal.length && v.charAt(i) === prevVal.charAt(i)) i++;
      var del = prevVal.length - i, add = v.slice(i);
      for (var k = 0; k < del; k++) rdSend('key', { key: 'backspace' });
      if (add) rdSend('type_text', { text: add, enter: false });
      prevVal = v;
      if (v.length > 48 && /\s$/.test(v)) { input.value = ''; prevVal = ''; }
    });
    input.addEventListener('keydown', function (ev) {
      if (ev.key === 'Enter' || ev.keyCode === 13) { ev.preventDefault(); rdSend('key', { key: 'enter' }); input.value = ''; prevVal = ''; }
      else if ((ev.key === 'Backspace' || ev.keyCode === 8) && input.value === '') { ev.preventDefault(); rdSend('key', { key: 'backspace' }); }
    });

    // Pasek narzedzi
    var MODE_LBL = { trackpad: t('🖱 Trackpad'), touch: t('👆 Dotyk'), pad: t('▣ Touchpad') };
    var ORI_LBL = { auto: t('⟳ Auto'), landscape: t('⟳ Poziomo'), portrait: t('⟳ Pionowo') };
    var STREAM_LBL = { mjpeg: '⚡ MJPEG', jpeg: '🖼 JPEG' };
    function renderBar() {
      var isAnd = isTargetAndroid();
      $('rdMode').textContent = MODE_LBL[mode];
      $('rdQuality').textContent = quality;
      $('rdFps').textContent = (FPS_PRESETS[fpsCap] || FPS_PRESETS.auto).label;
      $('rdStream').textContent = STREAM_LBL[streamMode] || '⚡ MJPEG';
      $('rdRotate').textContent = ORI_LBL[orient];
      $('rdRight').textContent = isAnd ? t('Przytrzymaj') : t('PPM');
      $('rdKeysWin').style.display = isAnd ? 'none' : 'flex';
      $('rdKeysAndroid').style.display = isAnd ? 'flex' : 'none';
      placeCursor();
    }
    function probeHost() {
      var dev = currentDevice();
      var bases = candidateBasesFor(dev);
      if (!dev || !bases.length) return;
      var idx = 0;
      function attempt() {
        if (!isOpen || idx >= bases.length) return;
        var base = bases[idx++];
        var xhr = new XMLHttpRequest();
        xhr.open('GET', base + '/api/ping', true);
        xhr.timeout = 4000;
        var tk = authToken();
        if (tk) xhr.setRequestHeader('X-AC-Token', tk);
        xhr.onloadend = function () {
          if (!isOpen) return;
          if (xhr.status === 200) {
            activeBase = base;
            try {
              var info = JSON.parse(xhr.responseText || '{}');
              var dt = String(info.device_type || '').toLowerCase();
              if ((dt === 'android' || dt === 'windows') && dev.device_type !== dt) {
                dev.device_type = dt;
                saveDevices();
                renderDevices();
                mode = preferredModeForCurrent();
                renderBar();
              }
              if (dt === 'android' && info.capabilities && info.capabilities.control === false) {
                toast('Na telefonie-hoście wyłączone są Ułatwienia dostępu (AC Mirror) — włącz je, aby nim sterować');
              }
            } catch (e) {}
          } else if (xhr.status === 0 || xhr.status >= 500) {
            attempt();
          }
        };
        try { xhr.send(); } catch (e) { attempt(); }
      }
      attempt();
    }
    function setMode(m) {
      if (MODES.indexOf(m) < 0) return;
      var prevMode = mode;
      setDragLock(false, true);
      mode = m; setRight(false); persist();
      view.classList.toggle('pad', mode === 'pad');
      if (isOpen) {
        if (mode === 'pad') { stopVideo(); layout(true); }
        else if (prevMode === 'pad' || mjpegActive) {
          if (prevMode === 'pad') { imgW = 0; imgH = 0; }
          startVideo();
        }
      }
      renderBar(); renderStatus();
    }
    function setQuality(qVal) {
      if (!QUALITY[qVal]) return;
      quality = qVal; persist(); renderBar(); renderStatus();
      if (isOpen && mode !== 'pad' && mjpegActive) startVideo();
    }
    function setFps(fVal) {
      var k = String(fVal);
      if (!FPS_PRESETS[k]) return;
      fpsCap = k; persist(); renderBar(); renderStatus();
      if (isOpen && mode !== 'pad' && mjpegActive) startVideo();
    }
    function setStream(sVal) {
      if (STREAM_MODES.indexOf(sVal) < 0) return;
      streamMode = sVal;
      mjpegFallback = false;
      persist(); renderBar(); renderStatus();
      if (isOpen && mode !== 'pad') startVideo();
    }
    $('rdClose').addEventListener('click', close);
    $('rdFab').addEventListener('click', function () { bar.classList.toggle('hidden'); });
    $('rdMode').addEventListener('click', function () { setMode(MODES[(MODES.indexOf(mode) + 1) % MODES.length]); });
    $('rdKbd').addEventListener('click', function () { input.value = ''; prevVal = ''; input.focus(); try { input.click(); } catch (e) {} });
    $('rdDrag').addEventListener('click', function () { setDragLock(!dragLock, false); });
    $('rdRight').addEventListener('click', function () {
      if (tp()) fireRightClick(mode === 'pad' ? { x: stage.clientWidth / 2, y: stage.clientHeight / 2 } : cursorStagePos());
      else { setRight(!rightNext); if (rightNext) toast('Następne dotknięcie = PPM / długie naciśnięcie'); }
    });
    $('rdFit').addEventListener('click', function () { zoom = 1; clampPan(); apply(); renderStatus(); });
    $('rdQuality').addEventListener('click', function () { setQuality(QORDER[(QORDER.indexOf(quality) + 1) % QORDER.length]); });
    $('rdFps').addEventListener('click', function () { setFps(FPS_ORDER[(FPS_ORDER.indexOf(fpsCap) + 1) % FPS_ORDER.length]); });
    $('rdStream').addEventListener('click', function () { setStream(STREAM_MODES[(STREAM_MODES.indexOf(streamMode) + 1) % STREAM_MODES.length]); });
    $('rdRotate').addEventListener('click', function () { orient = ORIENTS[(ORIENTS.indexOf(orient) + 1) % ORIENTS.length]; persist(); renderBar(); bridgeFull(true); });
    $('rdSmall').addEventListener('click', function () { bumpRdScale(-0.1); });
    $('rdBig').addEventListener('click', function () { bumpRdScale(0.1); });
    function bindKeys(el) {
      el.addEventListener('click', function (ev) {
        var b = ev.target.closest('.rd-key'); if (!b) return;
        vibrate(10);
        var sc = b.getAttribute('data-scroll');
        if (sc) {
          if (sc === 'up') rdSend('mouse_scroll', { delta: 3, horizontal: false });
          else if (sc === 'down') rdSend('mouse_scroll', { delta: -3, horizontal: false });
          else if (sc === 'left') rdSend('mouse_scroll', { delta: -3, horizontal: true });
          else if (sc === 'right') rdSend('mouse_scroll', { delta: 3, horizontal: true });
          return;
        }
        var combo = b.getAttribute('data-combo');
        if (combo) rdSend('key_combo', { keys: combo.split('+') });
        else rdSend('key', { key: b.getAttribute('data-key') });
      });
    }
    bindKeys($('rdKeysWin')); bindKeys($('rdKeysAndroid'));
    window.addEventListener('resize', function () { if (isOpen) setTimeout(function () { layout(false); }, 60); });

    function open() {
      var dev = currentDevice();
      if (!dev || !candidateBasesFor(dev).length) { toast('Najpierw dodaj lub wybierz urządzenie'); switchTab('panel-conn'); return; }
      if (liveScreenTimer) { clearInterval(liveScreenTimer); liveScreenTimer = null; $('screenLiveBtn').textContent = t('Live OFF'); }
      mode = preferredModeForCurrent();
      isOpen = true; imgW = 0; imgH = 0; mjpegFallback = false;
      view.classList.add('open'); view.setAttribute('aria-hidden', 'false');
      bar.classList.remove('hidden');
      bridgeFull(true); renderBar(); syncCtrlChips();
      statusErr = t('Łączenie…'); renderStatus();
      clearInterval(statusTimer); statusTimer = setInterval(renderStatus, 1000);
      view.classList.toggle('pad', mode === 'pad');
      setTimeout(function () { layout(false); }, 80);
      probeHost();
      if (mode === 'pad') { statusErr = ''; renderStatus(); } else startVideo();
    }
    function close() {
      if (!isOpen) return;
      isOpen = false;
      stopVideo();
      clearInterval(statusTimer); clearTimeout(longTimer);
      if (pendingTap) { clearTimeout(pendingTap); pendingTap = null; }
      setDragLock(false, true);
      endDrag(); pts = {}; g = null;
      try { input.blur(); } catch (e) {}
      view.classList.remove('open'); view.setAttribute('aria-hidden', 'true');
      bridgeFull(false);
    }
    window.acDesktopBack = close;
    return {
      open: open, close: close,
      setMode: setMode, getMode: function () { return mode; },
      setQuality: setQuality, getQuality: function () { return quality; },
      setFps: setFps, getFps: function () { return fpsCap; },
      setStream: setStream, getStream: function () { return streamMode; }
    };
  })();

  // ================= TRYB SERWERA (ANDROID HOST + QR) =================
  function refreshHostStatus() {
    if (!window.MirrorBridge || !MirrorBridge.getHostStatus) return;
    try {
      var st = JSON.parse(MirrorBridge.getHostStatus());
      lastHostStatus = st;
      var pill = $('hostStatusPill');
      pill.textContent = st.running ? t('Serwer: :{0}', st.port) : t('Serwer: OFF');
      pill.classList.toggle('on', !!st.running);

      $('hostRunBadge').textContent = st.running ? t('Działa :{0}', st.port) : t('Zatrzymany');
      $('hostRunBadge').className = 'badge ' + (st.running ? 'ok' : 'off');
      $('hostProjBadge').textContent = st.projection ? t('Aktywne (ekran żywy)') : t('Nieaktywne');
      $('hostProjBadge').className = 'badge ' + (st.projection ? 'ok' : 'off');
      $('hostAccBadge').textContent = st.accessibility ? t('Włączone (pełne sterowanie)') : t('Wyłączone (tylko podgląd)');
      $('hostAccBadge').className = 'badge ' + (st.accessibility ? 'ok' : 'warn');

      if (document.activeElement !== $('hostNameInput')) $('hostNameInput').value = st.name || '';
      if (document.activeElement !== $('hostPortInput')) $('hostPortInput').value = String(st.port || 8766);
      if (document.activeElement !== $('hostTunnelInput')) $('hostTunnelInput').value = st.tunnel || '';

      var ips = [];
      if (st.lan_ip) ips.push('LAN: http://' + st.lan_ip + ':' + st.port);
      if (st.tailscale_ip) ips.push('Tailscale: http://' + st.tailscale_ip + ':' + st.port);
      if (st.tunnel) ips.push(t('Tunel: {0}', st.tunnel));
      if (!ips.length) ips.push(t('Brak aktywnego Wi-Fi / Tailscale'));
      $('hostIpsHint').textContent = ips.join(' · ');

      if (window.ACQr && st.pair_uri) {
        $('hostQrSvg').innerHTML = ACQr.toSvg(st.pair_uri, 230);
        $('hostQrInfo').textContent = ips.join('\n') + '\nToken: ' + (st.token_mask || '—');
      }
    } catch (e) {}
  }

  $('hostStartBtn').addEventListener('click', function () {
    if (window.MirrorBridge && MirrorBridge.startAndroidHost) {
      saveHostCfgSilent();
      MirrorBridge.startAndroidHost();
    } else toast('Tryb serwera działa tylko w aplikacji Android');
  });
  $('hostStopBtn').addEventListener('click', function () {
    if (window.MirrorBridge && MirrorBridge.stopAndroidHost) MirrorBridge.stopAndroidHost();
  });
  $('hostAccBtn').addEventListener('click', function () {
    if (window.MirrorBridge && MirrorBridge.openAccessibilitySettings) MirrorBridge.openAccessibilitySettings();
  });
  $('hostAppInfoBtn').addEventListener('click', function () {
    if (window.MirrorBridge && MirrorBridge.openAppInfoSettings) MirrorBridge.openAppInfoSettings();
  });
  function saveHostCfgSilent() {
    if (window.MirrorBridge && MirrorBridge.saveHostConfig) {
      var p = parseInt($('hostPortInput').value, 10) || 8766;
      MirrorBridge.saveHostConfig($('hostNameInput').value.trim(), p, $('hostTunnelInput').value.trim());
    }
  }
  $('hostSaveCfgBtn').addEventListener('click', function () {
    saveHostCfgSilent();
    refreshHostStatus();
    toast('Zapisano ustawienia serwera');
  });
  $('hostRefreshQrBtn').addEventListener('click', function () { refreshHostStatus(); toast('Odświeżono kod QR'); });
  $('hostRotateTokBtn').addEventListener('click', function () {
    if (window.MirrorBridge && MirrorBridge.rotateHostToken) {
      MirrorBridge.rotateHostToken();
      refreshHostStatus();
      toast('Wygenerowano nowy token i kod QR');
    }
  });
  $('hostCopyUriBtn').addEventListener('click', function () {
    var uri = lastHostStatus && lastHostStatus.pair_uri;
    if (!uri) { toast('Brak adresu parowania'); return; }
    copyText(uri, 'Skopiowano adres parowania — wklej go w AC Mirror na Windows!');
  });
  function copyText(txt, okMsg) {
    function fallback() {
      var ta = document.createElement('textarea');
      ta.value = txt; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      var ok = document.execCommand('copy'); document.body.removeChild(ta);
      if (ok) toast(okMsg);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(function () { toast(okMsg); }, fallback);
    } else fallback();
  }
  window.onHostStatusChanged = function (err) {
    if (err) toast(err);
    refreshHostStatus();
  };

  // ================= POLACZENIE I PAROWANIE =================
  function fillConnForm(d) {
    if (!d) return;
    $('connName').value = d.name || '';
    $('connDeviceType').value = d.device_type || 'windows';
    $('connMode').value = d.mode || 'auto';
    $('connIp').value = d.ip || '';
    $('connPort').value = String(d.port || '8766');
    $('connTailscale').value = d.tailscale || '';
    $('connTunnel').value = d.tunnel || '';
    $('connToken').value = d.token || '';
  }

  function upsertDevice(rec, idx) {
    if (idx != null && idx >= 0 && idx < devices.length) {
      devices[idx] = rec;
      activeIdx = idx;
    } else {
      var found = -1;
      for (var i = 0; i < devices.length; i++) {
        if (rec.ip && devices[i].ip === rec.ip && String(devices[i].port) === String(rec.port)) { found = i; break; }
      }
      if (found >= 0) { devices[found] = rec; activeIdx = found; }
      else { devices.push(rec); activeIdx = devices.length - 1; }
    }
    editingIdx = activeIdx;
    activeBase = '';
    prefs.activeIdx = activeIdx;
    saveDevices(); savePrefs(); renderDevices();
  }

  $('connSaveBtn').addEventListener('click', function () {
    var rec = {
      name: $('connName').value.trim() || ($('connIp').value.trim() || 'Urządzenie'),
      device_type: $('connDeviceType').value || 'windows',
      mode: $('connMode').value || 'auto',
      ip: $('connIp').value.trim(),
      port: $('connPort').value.trim() || '8766',
      tailscale: $('connTailscale').value.trim(),
      tunnel: $('connTunnel').value.trim(),
      token: $('connToken').value.trim()
    };
    upsertDevice(rec, editingIdx);
    toast(t('Zapisano: {0}', rec.name));
    runConnTest(rec);
  });

  function runConnTest(rec) {
    if (!window.MirrorBridge || !MirrorBridge.testConnection) return;
    $('connStatus').textContent = t('Testuję połączenie (LAN → Tailscale → Tunel)…');
    MirrorBridge.testConnection(rec.mode, rec.ip, String(rec.port), rec.tailscale, rec.tunnel, rec.token);
  }
  $('connTestBtn').addEventListener('click', function () {
    runConnTest({
      mode: $('connMode').value, ip: $('connIp').value.trim(), port: $('connPort').value.trim() || '8766',
      tailscale: $('connTailscale').value.trim(), tunnel: $('connTunnel').value.trim(), token: $('connToken').value.trim()
    });
  });
  window.onConnectionTest = function (jsonStr) {
    try {
      var d = JSON.parse(jsonStr);
      if (d.state === 'ok') {
        $('connStatus').textContent = 'OK — ' + (d.hostname || t('Połączono')) + ' (' + (d.device_type || '?') + (d.screen ? ', ' + d.screen : '') + ') · ' + d.base;
        if (d.device_type && currentDevice()) {
          currentDevice().device_type = d.device_type;
          $('connDeviceType').value = d.device_type;
          saveDevices(); renderDevices();
        }
        toast('Połączenie działa!');
      } else {
        $('connStatus').textContent = d.error ? t(d.error) : t('Błąd połączenia');
        toast(d.error || 'Brak połączenia');
      }
    } catch (e) {}
  };

  $('connQrBtn').addEventListener('click', function () {
    if (window.MirrorBridge && MirrorBridge.scanQr) MirrorBridge.scanQr();
    else toast('Skaner QR tylko w aplikacji Android');
  });

  function applyPairingUri(raw) {
    if (!raw) { toast('Wklej adres parowania'); return; }
    if (!window.MirrorBridge || !MirrorBridge.parsePairing) { toast('Parowanie wymaga aplikacji Android'); return; }
    try {
      var d = JSON.parse(MirrorBridge.parsePairing(raw));
      if (!d.ok) { $('connStatus').textContent = t(d.error || 'Błąd parowania'); toast(d.error || 'Błąd parowania'); return; }
      var rec = {
        name: d.name || 'Urządzenie',
        device_type: d.device_type || 'windows',
        mode: d.mode || 'auto',
        ip: d.ip || '',
        port: String(d.port || '8766'),
        tailscale: d.tailscale || '',
        tunnel: d.tunnel || '',
        token: d.token || ''
      };
      editingIdx = -1;
      upsertDevice(rec, -1);
      fillConnForm(rec);
      $('connPairPaste').value = '';
      $('connStatus').textContent = t('Sparowano: {0}', rec.name) + ' (' + rec.device_type + ')';
      toast(t('Sparowano: {0}', rec.name));
      runConnTest(rec);
    } catch (e) { $('connStatus').textContent = t('Błąd parowania'); }
  }
  $('connPairApplyBtn').addEventListener('click', function () { applyPairingUri($('connPairPaste').value.trim()); });
  window.onQrScanResult = function (jsonStr) {
    try {
      var d = JSON.parse(jsonStr);
      if (!d.ok) { toast(d.error || 'Anulowano'); return; }
      applyPairingUri(d.raw);
    } catch (e) {}
  };

  $('connDiscoverBtn').addEventListener('click', function () {
    if (!window.MirrorBridge || !MirrorBridge.discoverLan) { toast('Discovery LAN wymaga aplikacji Android'); return; }
    $('connStatus').textContent = t('Szukam urządzeń AC Mirror / AC Remote Host w LAN…');
    var toks = devices.map(function (x) { return x.token || ''; }).filter(Boolean);
    MirrorBridge.discoverLan(JSON.stringify(toks));
  });
  window.onLanDiscovery = function (jsonStr) {
    try {
      var d = JSON.parse(jsonStr);
      var hosts = d.hosts || [];
      if (!hosts.length) { $('connStatus').textContent = t('Nie znaleziono urządzeń w LAN'); toast('Brak urządzeń w LAN'); return; }
      var added = 0;
      hosts.forEach(function (h) {
        var exists = devices.some(function (x) { return x.ip === h.ip && String(x.port) === String(h.port); });
        if (!exists) {
          devices.push({ name: h.name || h.ip, device_type: h.device_type || 'windows', mode: 'auto',
                         ip: h.ip, port: String(h.port), tailscale: '', tunnel: '', token: '' });
          added++;
        }
      });
      if (added) { saveDevices(); if (activeIdx < 0) activeIdx = 0; renderDevices(); }
      $('connStatus').textContent = t('Znaleziono w LAN: {0} (nowych: {1}). Zeskanuj QR lub wpisz token.', hosts.length, added);
      toast(t('Znaleziono w LAN: {0}', hosts.length));
    } catch (e) {}
  };

  // ================= SKALA I TRYB STEROWANIA =================
  function applyRdScale() {
    prefs.rdScale = Math.round(Math.max(0.6, Math.min(1.6, parseFloat(prefs.rdScale) || 1)) * 100) / 100;
    document.documentElement.style.setProperty('--rd-scale', String(prefs.rdScale));
    $('rdScaleVal').textContent = Math.round(prefs.rdScale * 100) + '%';
  }
  function bumpRdScale(delta) { prefs.rdScale = (parseFloat(prefs.rdScale) || 1) + delta; applyRdScale(); savePrefs(); vibrate(10); }
  $('rdScaleDown').addEventListener('click', function () { bumpRdScale(-0.1); });
  $('rdScaleUp').addEventListener('click', function () { bumpRdScale(0.1); });

  function syncCtrlChips() {
    var m = rd.getMode();
    Array.prototype.forEach.call(document.querySelectorAll('#ctrlModeChips .ui-chip'), function (c) {
      c.classList.toggle('on', c.getAttribute('data-mode') === m);
    });
    var qv = rd.getQuality();
    Array.prototype.forEach.call(document.querySelectorAll('#rdQualityChips .ui-chip'), function (c) {
      c.classList.toggle('on', c.getAttribute('data-quality') === qv);
    });
    var fv = rd.getFps();
    Array.prototype.forEach.call(document.querySelectorAll('#rdFpsChips .ui-chip'), function (c) {
      c.classList.toggle('on', c.getAttribute('data-fps') === fv);
    });
    var sv = rd.getStream();
    Array.prototype.forEach.call(document.querySelectorAll('#rdStreamChips .ui-chip'), function (c) {
      c.classList.toggle('on', c.getAttribute('data-stream') === sv);
    });
  }
  $('ctrlModeChips').addEventListener('click', function (ev) {
    var c = ev.target.closest('.ui-chip');
    if (c) rd.setMode(c.getAttribute('data-mode'));
  });
  $('rdQualityChips').addEventListener('click', function (ev) {
    var c = ev.target.closest('.ui-chip');
    if (c) { rd.setQuality(c.getAttribute('data-quality')); vibrate(8); }
  });
  $('rdFpsChips').addEventListener('click', function (ev) {
    var c = ev.target.closest('.ui-chip');
    if (c) { rd.setFps(c.getAttribute('data-fps')); vibrate(8); }
  });
  $('rdStreamChips').addEventListener('click', function (ev) {
    var c = ev.target.closest('.ui-chip');
    if (c) { rd.setStream(c.getAttribute('data-stream')); vibrate(8); }
  });

  // ================= JEZYK I WSPARCIE =================
  function currentLang() { return I18N ? I18N.lang : 'pl'; }
  function changeLang(code) {
    if (!I18N || code === I18N.lang) return;
    I18N.setLang(code);
    if (window.MirrorBridge && MirrorBridge.setLanguage) { try { MirrorBridge.setLanguage(code); } catch (e) {} }
    location.reload();
  }
  ['langSelect', 'langSelectTop'].forEach(function (id) {
    var el = $(id);
    if (!el) return;
    el.value = currentLang();
    el.addEventListener('change', function () { changeLang(el.value); });
  });
  if (window.MirrorBridge && MirrorBridge.setLanguage) { try { MirrorBridge.setLanguage(currentLang()); } catch (e) {} }

  function openUrl(url) {
    if (window.MirrorBridge && MirrorBridge.openUrl) { try { MirrorBridge.openUrl(url); return; } catch (e) {} }
    try { window.open(url, '_blank'); } catch (e) {}
  }
  function showSupport(on) {
    var m = $('supportModal');
    m.classList.toggle('open', !!on);
    m.setAttribute('aria-hidden', on ? 'false' : 'true');
  }
  $('supportBtn').addEventListener('click', function () { showSupport(true); vibrate(10); });
  $('supportBtn2').addEventListener('click', function () { showSupport(true); vibrate(10); });
  $('supportCloseBtn').addEventListener('click', function () { showSupport(false); });
  $('supportModal').addEventListener('click', function (ev) {
    var it = ev.target.closest('[data-url]');
    if (it) { openUrl(it.getAttribute('data-url')); vibrate(10); return; }
    if (ev.target === $('supportModal')) showSupport(false);
  });

  // ================= START =================
  window.mirrorOnResume = function () { refreshHostStatus(); };
  if (window.MirrorBridge && MirrorBridge.getAppVersion) {
    try { $('appVersionHint').textContent = 'AC Mirror ' + MirrorBridge.getAppVersion(); } catch (e) {}
  }
  applyRdScale();
  syncCtrlChips();
  if (currentDevice()) fillConnForm(currentDevice());
  renderDevices();
  refreshHostStatus();
})();
