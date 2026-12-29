package com.aquarius.mirror

import android.app.Activity
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.AudioManager
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.BatteryManager
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.IBinder
import android.os.PowerManager
import android.util.DisplayMetrics
import android.view.WindowManager
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream

/**
 * Usluga Hosta Android (Tryb Serwera) dla AC Mirror:
 *  - MediaProjection + VirtualDisplay + ImageReader -> biezacy zrzut ekranu w JPEG,
 *  - MirrorHttpServer (HTTP/1.1 z autoryzacja X-AC-Token),
 *  - AndroidLanBeacon (UDP 9877 do auto-wykrywania w LAN),
 *  - WakeLock (zeby stary telefon-serwer nie usypial polaczenia sieciowego).
 */
class MirrorHostService : Service() {

    companion object {
        const val CHANNEL_ID = "ac_mirror_host"
        const val NOTIF_ID = 2001
        const val ACTION_START = "com.aquarius.mirror.HOST_START"
        const val ACTION_STOP = "com.aquarius.mirror.HOST_STOP"
        const val EXTRA_RESULT_CODE = "result_code"
        const val EXTRA_RESULT_DATA = "result_data"

        @Volatile
        var isRunning: Boolean = false
            private set

        @Volatile
        var currentPort: Int = 8766
            private set

        @Volatile
        var hasProjection: Boolean = false
            private set

        fun ensureChannel(ctx: Context) {
            val nm = ctx.getSystemService(NotificationManager::class.java) ?: return
            val ch = NotificationChannel(
                CHANNEL_ID,
                I18n.t(ctx, "notif_channel"),
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = I18n.t(ctx, "notif_channel_desc")
                setShowBadge(false)
            }
            nm.createNotificationChannel(ch)
        }
    }

    private var mediaProjection: MediaProjection? = null
    private var virtualDisplay: VirtualDisplay? = null
    private var imageReader: ImageReader? = null
    private var captureThread: HandlerThread? = null
    private var captureHandler: Handler? = null
    private var httpServer: MirrorHttpServer? = null
    private var beacon: AndroidLanBeacon? = null
    private var wakeLock: PowerManager.WakeLock? = null

    private val frameLock = Any()
    private var latestBitmap: Bitmap? = null
    private var capWidth = 0
    private var capHeight = 0
    @Volatile
    private var lastCaptureCopyMs = 0L
    @Volatile
    private var lastScreenRequestMs = 0L

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        ensureChannel(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_STOP) {
            stopHost()
            stopSelf()
            return START_NOT_STICKY
        }

        val port = AppConfig.getHostPort(this)
        currentPort = port

        val resCode = intent?.getIntExtra(EXTRA_RESULT_CODE, Activity.RESULT_CANCELED) ?: Activity.RESULT_CANCELED
        @Suppress("DEPRECATION")
        val resData: Intent? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            intent?.getParcelableExtra(EXTRA_RESULT_DATA, Intent::class.java)
        } else {
            intent?.getParcelableExtra(EXTRA_RESULT_DATA)
        }

        startForegroundCompat(resCode == Activity.RESULT_OK && resData != null)
        acquireWakeLock()

        if (resCode == Activity.RESULT_OK && resData != null) {
            setupMediaProjection(resCode, resData)
        }

        if (httpServer == null) {
            val srv = MirrorHttpServer(
                port = port,
                tokenProvider = { AppConfig.getHostToken(this) },
                pingProvider = { buildPingJson() },
                screenProvider = { maxW, q -> captureJpeg(maxW, q) },
                actionHandler = { act, params -> handleAction(act, params) }
            )
            if (srv.start()) {
                httpServer = srv
                isRunning = true
            }
        } else {
            isRunning = true
        }

        if (beacon == null) {
            beacon = AndroidLanBeacon(
                hostPort = port,
                tokenProvider = { AppConfig.getHostToken(this) },
                nameProvider = { AppConfig.getHostName(this) }
            ).also { it.start() }
        }

        return START_STICKY
    }

    private fun startForegroundCompat(withProjection: Boolean) {
        val open = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val pi = PendingIntent.getActivity(this, 0, open, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val (lanIp, tsIp) = AndroidLanBeacon.detectIps()
        val ipHint = listOfNotNull(
            lanIp.takeIf { it.isNotEmpty() }?.let { "LAN: $it:$currentPort" },
            tsIp.takeIf { it.isNotEmpty() }?.let { "TS: $it:$currentPort" }
        ).joinToString(" · ").ifEmpty { "Port :$currentPort" }

        val notif = Notification.Builder(this, CHANNEL_ID)
            .setContentTitle(I18n.t(this, "notif_title"))
            .setContentText(ipHint)
            .setSmallIcon(R.drawable.ic_stat_alex)
            .setContentIntent(pi)
            .setOngoing(true)
            .build()

        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                val fgsType = if (withProjection) {
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION or ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
                } else {
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC
                }
                startForeground(NOTIF_ID, notif, fgsType)
            } else {
                startForeground(NOTIF_ID, notif)
            }
        } catch (_: Exception) {
            try { startForeground(NOTIF_ID, notif) } catch (_: Exception) {}
        }
    }

    private fun acquireWakeLock() {
        try {
            if (wakeLock == null) {
                val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
                wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "ACMirror:HostServer").apply {
                    setReferenceCounted(false)
                    acquire()
                }
            }
        } catch (_: Exception) {
        }
    }

    private fun currentScreenMetrics(): Triple<Int, Int, Int> {
        val wm = getSystemService(Context.WINDOW_SERVICE) as WindowManager
        val dm = DisplayMetrics()
        @Suppress("DEPRECATION")
        wm.defaultDisplay.getRealMetrics(dm)
        return Triple(dm.widthPixels.coerceAtLeast(320), dm.heightPixels.coerceAtLeast(320), dm.densityDpi)
    }

    private fun setupMediaProjection(resultCode: Int, data: Intent) {
        releaseProjection()
        try {
            val mpm = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
            val mp = mpm.getMediaProjection(resultCode, data) ?: return
            mediaProjection = mp
            val ht = HandlerThread("ACMirrorCapture").apply { start() }
            captureThread = ht
            val h = Handler(ht.looper)
            captureHandler = h

            mp.registerCallback(object : MediaProjection.Callback() {
                override fun onStop() {
                    hasProjection = false
                    releaseProjection()
                }
            }, h)

            createVirtualDisplay(mp, h)
            hasProjection = true
        } catch (_: Exception) {
            hasProjection = false
        }
    }

    private fun createVirtualDisplay(mp: MediaProjection, h: Handler) {
        val (sw, sh, dpi) = currentScreenMetrics()
        // Skalujemy zrzut do max 1080px na dluzszym boku — plynnie i lekko nawet na starym telefonie
        val maxSide = 1080
        val scale = if (maxOf(sw, sh) > maxSide) maxSide.toFloat() / maxOf(sw, sh).toFloat() else 1f
        val dw = (sw * scale).toInt().coerceAtLeast(240)
        val dh = (sh * scale).toInt().coerceAtLeast(240)
        capWidth = dw
        capHeight = dh

        val reader = ImageReader.newInstance(dw, dh, PixelFormat.RGBA_8888, 2)
        reader.setOnImageAvailableListener({ r ->
            val img = try { r.acquireLatestImage() } catch (_: Exception) { null } ?: return@setOnImageAvailableListener
            try {
                val now = System.currentTimeMillis()
                val minInterval = if (now - lastScreenRequestMs < 5000L) 30L else 400L
                val hasExisting = synchronized(frameLock) { latestBitmap != null }
                if (hasExisting && (now - lastCaptureCopyMs) < minInterval) {
                    return@setOnImageAvailableListener
                }
                lastCaptureCopyMs = now
                val plane = img.planes[0]
                val buf = plane.buffer
                val pixelStride = plane.pixelStride
                val rowStride = plane.rowStride
                val rowPadding = rowStride - pixelStride * dw
                val fullBmp = Bitmap.createBitmap(dw + rowPadding / pixelStride, dh, Bitmap.Config.ARGB_8888)
                fullBmp.copyPixelsFromBuffer(buf)
                val cropped = if (rowPadding > 0) Bitmap.createBitmap(fullBmp, 0, 0, dw, dh).also { fullBmp.recycle() } else fullBmp
                synchronized(frameLock) {
                    latestBitmap?.recycle()
                    latestBitmap = cropped
                }
            } catch (_: Exception) {
            } finally {
                try { img.close() } catch (_: Exception) {}
            }
        }, h)
        imageReader = reader
        virtualDisplay = mp.createVirtualDisplay(
            "ACMirrorDisplay", dw, dh, dpi,
            DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
            reader.surface, null, h
        )
    }

    private fun captureJpeg(maxWidth: Int, quality: Int): Pair<ByteArray?, Pair<Int, Int>> {
        lastScreenRequestMs = System.currentTimeMillis()
        // Sprawdz czy nie zmienila sie orientacja ekranu
        val mp = mediaProjection
        val h = captureHandler
        if (mp != null && h != null && hasProjection) {
            val (sw, sh, _) = currentScreenMetrics()
            val curPortrait = sh >= sw
            val capPortrait = capHeight >= capWidth
            if (capWidth > 0 && curPortrait != capPortrait) {
                try {
                    virtualDisplay?.release()
                    imageReader?.close()
                    createVirtualDisplay(mp, h)
                } catch (_: Exception) {
                }
            }
        }

        val copy: Bitmap = synchronized(frameLock) {
            val b = latestBitmap ?: return null to (0 to 0)
            if (b.isRecycled) return null to (0 to 0)
            b.copy(Bitmap.Config.ARGB_8888, false)
        }
        return try {
            val w = copy.width
            val h2 = copy.height
            val outBmp = if (w > maxWidth) {
                val nh = ((h2.toLong() * maxWidth) / w).toInt().coerceAtLeast(1)
                Bitmap.createScaledBitmap(copy, maxWidth, nh, true).also { copy.recycle() }
            } else copy
            val baos = ByteArrayOutputStream()
            outBmp.compress(Bitmap.CompressFormat.JPEG, quality.coerceIn(20, 95), baos)
            val dims = outBmp.width to outBmp.height
            outBmp.recycle()
            baos.toByteArray() to dims
        } catch (_: Exception) {
            try { copy.recycle() } catch (_: Exception) {}
            null to (0 to 0)
        }
    }

    private fun batteryLevel(): Int {
        return try {
            val i = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
            val lvl = i?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
            val scale = i?.getIntExtra(BatteryManager.EXTRA_SCALE, 100) ?: 100
            if (lvl >= 0 && scale > 0) (lvl * 100) / scale else -1
        } catch (_: Exception) {
            -1
        }
    }

    private fun buildPingJson(): JSONObject {
        val (lanIp, tsIp) = AndroidLanBeacon.detectIps()
        val (sw, sh, _) = currentScreenMetrics()
        val ips = JSONArray().apply {
            if (lanIp.isNotEmpty()) put(lanIp)
            if (tsIp.isNotEmpty()) put(tsIp)
        }
        return JSONObject().apply {
            put("ok", true)
            put("app", "AC Mirror")
            put("version", BuildConfig.VERSION_NAME)
            put("device_type", "android")
            put("hostname", AppConfig.getHostName(this@MirrorHostService))
            put("os", "Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})")
            put("screen", JSONArray().put(sw).put(sh))
            put("battery", batteryLevel())
            put("local_ips", ips)
            put("tailscale_ip", tsIp)
            put("capabilities", JSONObject().apply {
                put("screen", hasProjection)
                put("stream", true)
                put("control", MirrorAccessibilityService.isEnabled())
                put("gestures", MirrorAccessibilityService.canPerformGestures())
                put("nav_keys", true)
                put("system", true)
            })
        }
    }

    private fun wakeScreenLocal() {
        try {
            val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
            @Suppress("DEPRECATION")
            val wl = pm.newWakeLock(
                PowerManager.SCREEN_BRIGHT_WAKE_LOCK or PowerManager.ACQUIRE_CAUSES_WAKEUP,
                "ACMirror:HostWake"
            )
            wl.acquire(3000L)
        } catch (_: Exception) {
        }
    }

    private fun handleAction(action: String, p: JSONObject): Pair<Boolean, String> {
        if (action == "key") {
            when (p.optString("key").trim().lowercase()) {
                "android_wake" -> {
                    wakeScreenLocal()
                    return true to "wake"
                }
                "vol_up" -> {
                    val am = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
                    am?.adjustSuggestedStreamVolume(AudioManager.ADJUST_RAISE, AudioManager.USE_DEFAULT_STREAM_TYPE, AudioManager.FLAG_SHOW_UI)
                    return true to "ok"
                }
                "vol_down" -> {
                    val am = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
                    am?.adjustSuggestedStreamVolume(AudioManager.ADJUST_LOWER, AudioManager.USE_DEFAULT_STREAM_TYPE, AudioManager.FLAG_SHOW_UI)
                    return true to "ok"
                }
                "vol_mute" -> {
                    val am = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
                    am?.adjustSuggestedStreamVolume(AudioManager.ADJUST_TOGGLE_MUTE, AudioManager.USE_DEFAULT_STREAM_TYPE, AudioManager.FLAG_SHOW_UI)
                    return true to "ok"
                }
            }
        }
        val acc = MirrorAccessibilityService.instance
        if (acc == null) {
            return false to "Włącz usługę Ułatwień Dostępu (AC Mirror) na telefonie-hoście, aby nim sterować"
        }
        val nx = if (p.has("nx") && !p.isNull("nx")) p.optDouble("nx", 0.5) else null
        val ny = if (p.has("ny") && !p.isNull("ny")) p.optDouble("ny", 0.5) else null
        return when (action) {
            "touch_tap" -> {
                acc.tap(nx ?: 0.5, ny ?: 0.5, p.optBoolean("long", false), p.optBoolean("double", false))
            }
            "touch_swipe" -> {
                acc.swipe(
                    p.optDouble("x1", 0.5), p.optDouble("y1", 0.5),
                    p.optDouble("x2", 0.5), p.optDouble("y2", 0.5),
                    p.optLong("duration_ms", 260L)
                )
            }
            "mouse_click" -> {
                val btn = p.optString("button", "left").lowercase()
                acc.tap(nx ?: 0.5, ny ?: 0.5, longPress = (btn == "right"), doubleTap = p.optBoolean("double", false))
            }
            "mouse_button" -> {
                acc.mouseButton(p.optString("button", "left"), p.optBoolean("down", true), nx, ny)
            }
            "mouse_move", "mouse_move_abs" -> true to "ok"
            "mouse_scroll" -> {
                acc.scroll(nx, ny, p.optDouble("delta", 0.0), p.optBoolean("horizontal", false))
            }
            "type_text" -> {
                acc.typeText(p.optString("text", ""), p.optBoolean("enter", false))
                true to "ok"
            }
            "key" -> {
                val ok = acc.sendKey(p.optString("key", ""))
                ok to if (ok) "ok" else "Nieznany klawisz"
            }
            "lock_pc" -> {
                acc.sendKey("android_lock")
                true to "ok"
            }
            else -> false to "Nieobsługiwana akcja: $action"
        }
    }

    private fun releaseProjection() {
        try { virtualDisplay?.release() } catch (_: Exception) {}
        virtualDisplay = null
        try { imageReader?.close() } catch (_: Exception) {}
        imageReader = null
        try { mediaProjection?.stop() } catch (_: Exception) {}
        mediaProjection = null
        try { captureThread?.quitSafely() } catch (_: Exception) {}
        captureThread = null
        captureHandler = null
        synchronized(frameLock) {
            latestBitmap?.recycle()
            latestBitmap = null
        }
        hasProjection = false
    }

    private fun stopHost() {
        isRunning = false
        try { beacon?.stop() } catch (_: Exception) {}
        beacon = null
        try { httpServer?.stop() } catch (_: Exception) {}
        httpServer = null
        releaseProjection()
        try { wakeLock?.release() } catch (_: Exception) {}
        wakeLock = null
        try { stopForeground(STOP_FOREGROUND_REMOVE) } catch (_: Exception) {}
    }

    override fun onDestroy() {
        stopHost()
        super.onDestroy()
    }
}
