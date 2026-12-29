package com.aquarius.mirror

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.AccessibilityServiceInfo
import android.accessibilityservice.GestureDescription
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.graphics.Path
import android.graphics.Rect
import android.hardware.display.DisplayManager
import android.media.AudioManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.util.DisplayMetrics
import android.view.Display
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Usluga Ulatwien Dostepu AC Mirror — pozwala sterowac tym telefonem/tabletem zdalnie
 * (z Windowsa lub innego Androida) bez roota: klikniecia, dlugie przytrzymanie (PPM),
 * przesuwanie (swipe/drag), przewijanie, wpisywanie tekstu oraz przyciski nawigacji.
 */
class MirrorAccessibilityService : AccessibilityService() {

    companion object {
        @Volatile
        var instance: MirrorAccessibilityService? = null
            private set

        fun isEnabled(): Boolean = instance != null

        fun canPerformGestures(): Boolean {
            val svc = instance ?: return false
            return svc.canPerformGesturesNow()
        }
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private var dragStartX = 0f
    private var dragStartY = 0f
    private var dragStartTime = 0L
    private var isDragging = false

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // Nie przetwarzamy pasywnych zdarzen — reagujemy wylacznie na zdalne polecenia
    }

    override fun onInterrupt() {}

    override fun onUnbind(intent: android.content.Intent?): Boolean {
        if (instance === this) instance = null
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        if (instance === this) instance = null
        super.onDestroy()
    }

    private fun screenDims(): Pair<Int, Int> {
        // Uzywamy DisplayManager.DEFAULT_DISPLAY.getRealMetrics (dokladnie jak MirrorHostService),
        // poniewaz WindowManager.maximumWindowMetrics na kontekscie Service potrafi rzucic wyjatek na Android 12-15.
        try {
            val dmSrv = getSystemService(Context.DISPLAY_SERVICE) as? DisplayManager
            val disp = dmSrv?.getDisplay(Display.DEFAULT_DISPLAY)
            if (disp != null) {
                val dm = DisplayMetrics()
                @Suppress("DEPRECATION")
                disp.getRealMetrics(dm)
                if (dm.widthPixels > 100 && dm.heightPixels > 100) {
                    return dm.widthPixels to dm.heightPixels
                }
            }
        } catch (_: Exception) {
        }
        try {
            val wm = getSystemService(Context.WINDOW_SERVICE) as? WindowManager
            if (wm != null) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                    val b = wm.maximumWindowMetrics.bounds
                    if (b.width() > 100 && b.height() > 100) return b.width() to b.height()
                } else {
                    val dm = DisplayMetrics()
                    @Suppress("DEPRECATION")
                    wm.defaultDisplay.getRealMetrics(dm)
                    if (dm.widthPixels > 100 && dm.heightPixels > 100) return dm.widthPixels to dm.heightPixels
                }
            }
        } catch (_: Exception) {
        }
        val rdm = resources.displayMetrics
        return rdm.widthPixels.coerceAtLeast(320) to rdm.heightPixels.coerceAtLeast(320)
    }

    private fun toPx(nx: Double, ny: Double): Pair<Float, Float> {
        val (w, h) = screenDims()
        val maxX = (w - 2).coerceAtLeast(1).toFloat()
        val maxY = (h - 2).coerceAtLeast(1).toFloat()
        val x = (nx.coerceIn(0.0, 1.0) * (w - 1).coerceAtLeast(1)).toFloat().coerceIn(1f, maxX)
        val y = (ny.coerceIn(0.0, 1.0) * (h - 1).coerceAtLeast(1)).toFloat().coerceIn(1f, maxY)
        return x to y
    }

    fun wakeScreen() {
        try {
            val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
            if (pm.isInteractive) return
            @Suppress("DEPRECATION")
            val wl = pm.newWakeLock(
                PowerManager.SCREEN_BRIGHT_WAKE_LOCK or PowerManager.ACQUIRE_CAUSES_WAKEUP,
                "ACMirror:Wake"
            )
            wl.acquire(3000L)
        } catch (_: Exception) {
        }
    }

    private fun canPerformGesturesNow(): Boolean {
        return try {
            val info = serviceInfo ?: return true
            (info.capabilities and AccessibilityServiceInfo.CAPABILITY_CAN_PERFORM_GESTURES) != 0
        } catch (_: Exception) {
            true
        }
    }

    fun tap(nx: Double, ny: Double, longPress: Boolean = false, doubleTap: Boolean = false): Pair<Boolean, String> {
        if (!nx.isFinite() || !ny.isFinite()) return false to "Nieprawidłowe współrzędne dotyku"
        wakeScreen()
        val (x, y) = toPx(nx, ny)
        val dur = if (longPress) 620L else 70L
        val ok = dispatchStrokeSync(x, y, x, y, dur)
        if (ok) {
            if (doubleTap && !longPress) {
                mainHandler.postDelayed({ dispatchSingleStroke(x, y, x, y, 60L, null) }, 120L)
            }
            return true to "ok"
        }
        // Fallback: jesli system odrzucil dispatchGesture, sprobuj kliknac element z drzewa Accessibility w (x, y)
        val fallbackOk = clickNodeAtSync(x, y, longPress)
        if (fallbackOk) return true to "ok_node"
        return if (!canPerformGesturesNow()) {
            false to "System nie nadał zgody na gesty — wyłącz i włącz ponownie AC Mirror w Ułatwieniach dostępu"
        } else {
            false to "System odrzucił gest dotyku (sprawdź Ułatwienia dostępu na telefonie-hoście)"
        }
    }

    fun swipe(x1: Double, y1: Double, x2: Double, y2: Double, durationMs: Long = 260L): Pair<Boolean, String> {
        if (!x1.isFinite() || !y1.isFinite() || !x2.isFinite() || !y2.isFinite()) {
            return false to "Nieprawidłowe współrzędne przesunięcia"
        }
        wakeScreen()
        val (px1, py1) = toPx(x1, y1)
        val (px2, py2) = toPx(x2, y2)
        val dur = durationMs.coerceIn(80L, 1800L)
        val ok = dispatchStrokeSync(px1, py1, px2, py2, dur)
        return if (ok) true to "ok" else false to "System odrzucił gest przesunięcia (sprawdź Ułatwienia dostępu)"
    }

    fun scroll(nx: Double?, ny: Double?, delta: Double, horizontal: Boolean = false): Pair<Boolean, String> {
        val cx = (nx ?: 0.5).coerceIn(0.15, 0.85)
        val cy = (ny ?: 0.5).coerceIn(0.2, 0.8)
        val step = 0.22 * if (delta >= 0) 1.0 else -1.0
        return if (horizontal) {
            swipe((cx - step).coerceIn(0.05, 0.95), cy, (cx + step).coerceIn(0.05, 0.95), cy, 220L)
        } else {
            // delta > 0 = kolko w gore -> przesun palcem w dol (tresc jedzie w dol)
            swipe(cx, (cy - step).coerceIn(0.08, 0.92), cx, (cy + step).coerceIn(0.08, 0.92), 220L)
        }
    }

    fun mouseButton(button: String, down: Boolean, nx: Double?, ny: Double?): Pair<Boolean, String> {
        if (button.equals("right", ignoreCase = true)) {
            return if (!down && nx != null && ny != null) tap(nx, ny, longPress = true) else true to "ok"
        }
        val px = toPx(nx ?: 0.5, ny ?: 0.5)
        if (down) {
            dragStartX = px.first
            dragStartY = px.second
            dragStartTime = System.currentTimeMillis()
            isDragging = true
            return true to "ok"
        } else if (isDragging) {
            isDragging = false
            val dx = px.first - dragStartX
            val dy = px.second - dragStartY
            val dist = kotlin.math.hypot(dx.toDouble(), dy.toDouble())
            val elapsed = (System.currentTimeMillis() - dragStartTime).coerceIn(80L, 1200L)
            val ok = if (dist < 18.0) {
                dispatchStrokeSync(px.first, px.second, px.first, px.second, if (elapsed >= 500L) 600L else 60L)
            } else {
                dispatchStrokeSync(dragStartX, dragStartY, px.first, px.second, elapsed.coerceAtLeast(150L))
            }
            return if (ok) true to "ok" else false to "System odrzucił gest dotyku"
        }
        return true to "ok"
    }

    private fun dispatchStrokeSync(x1: Float, y1: Float, x2: Float, y2: Float, durationMs: Long): Boolean {
        if (Looper.myLooper() == Looper.getMainLooper()) {
            return dispatchSingleStroke(x1, y1, x2, y2, durationMs, null)
        }
        val completed = AtomicBoolean(false)
        val latch = CountDownLatch(1)
        val cb = object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                completed.set(true)
                latch.countDown()
            }

            override fun onCancelled(gestureDescription: GestureDescription?) {
                completed.set(false)
                latch.countDown()
            }
        }
        mainHandler.post {
            val accepted = dispatchSingleStroke(x1, y1, x2, y2, durationMs, cb)
            if (!accepted) {
                completed.set(false)
                latch.countDown()
            }
        }
        try {
            val waitMs = (durationMs + 350L).coerceIn(300L, 2200L)
            latch.await(waitMs, TimeUnit.MILLISECONDS)
        } catch (_: InterruptedException) {
        }
        return completed.get()
    }

    private fun dispatchSingleStroke(
        x1: Float,
        y1: Float,
        x2: Float,
        y2: Float,
        durationMs: Long,
        callback: GestureResultCallback?
    ): Boolean {
        return try {
            val path = Path().apply {
                moveTo(x1, y1)
                if (x1 != x2 || y1 != y2) {
                    lineTo(x2, y2)
                } else {
                    // Minimalne przesuniecie 1 px gwarantuje niezerowa dlugosc sciezki na HyperOS/MIUI/Android 14-15
                    lineTo(x1, y1 + 1f)
                }
            }
            val stroke = GestureDescription.StrokeDescription(path, 0L, durationMs.coerceAtLeast(30L))
            val builder = GestureDescription.Builder().addStroke(stroke)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                builder.setDisplayId(Display.DEFAULT_DISPLAY)
            }
            dispatchGesture(builder.build(), callback, null)
        } catch (_: Exception) {
            false
        }
    }

    private fun clickNodeAtSync(x: Float, y: Float, longPress: Boolean): Boolean {
        val res = AtomicBoolean(false)
        val latch = CountDownLatch(1)
        mainHandler.post {
            try {
                res.set(clickNodeAt(x, y, longPress))
            } catch (_: Exception) {
            } finally {
                latch.countDown()
            }
        }
        try {
            latch.await(350L, TimeUnit.MILLISECONDS)
        } catch (_: InterruptedException) {
        }
        return res.get()
    }

    private fun clickNodeAt(x: Float, y: Float, longPress: Boolean): Boolean {
        val xi = x.toInt()
        val yi = y.toInt()
        val action = if (longPress) AccessibilityNodeInfo.ACTION_LONG_CLICK else AccessibilityNodeInfo.ACTION_CLICK
        val roots = ArrayList<AccessibilityNodeInfo>()
        try {
            for (w in windows) {
                w.root?.let { roots.add(it) }
            }
        } catch (_: Exception) {
        }
        if (roots.isEmpty()) {
            rootInActiveWindow?.let { roots.add(it) }
        }
        var best: AccessibilityNodeInfo? = null
        var bestArea = Long.MAX_VALUE
        val rect = Rect()
        fun walk(n: AccessibilityNodeInfo?) {
            if (n == null) return
            n.getBoundsInScreen(rect)
            if (!rect.contains(xi, yi)) return
            val canAct = if (longPress) n.isLongClickable else n.isClickable
            if (canAct && n.isEnabled) {
                val area = rect.width().toLong() * rect.height().toLong()
                if (area in 1..bestArea) {
                    bestArea = area
                    best = n
                }
            }
            for (i in 0 until n.childCount) {
                walk(n.getChild(i))
            }
        }
        for (r in roots) walk(r)
        return best?.performAction(action) == true
    }

    fun typeText(text: String, pressEnter: Boolean = false) {
        wakeScreen()
        mainHandler.post {
            val node = findFocusedEditable()
            if (node != null) {
                try {
                    val cur = node.text?.toString() ?: ""
                    val args = Bundle().apply {
                        putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, cur + text)
                    }
                    val ok = node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
                    if (!ok) {
                        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        cm.setPrimaryClip(ClipData.newPlainText("ACMirror", text))
                        node.performAction(AccessibilityNodeInfo.ACTION_PASTE)
                    }
                    if (pressEnter && Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                        node.performAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_IME_ENTER.id)
                    }
                } catch (_: Exception) {
                }
            }
        }
    }

    private fun findFocusedEditable(): AccessibilityNodeInfo? {
        val root = rootInActiveWindow ?: return null
        val focused = root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT)
        if (focused != null && focused.isEditable) return focused
        fun walk(n: AccessibilityNodeInfo?): AccessibilityNodeInfo? {
            if (n == null) return null
            if (n.isFocused && n.isEditable) return n
            for (i in 0 until n.childCount) {
                val r = walk(n.getChild(i))
                if (r != null) return r
            }
            return null
        }
        return walk(root)
    }

    private fun postGlobalAction(action: Int) {
        wakeScreen()
        mainHandler.post {
            try {
                performGlobalAction(action)
            } catch (_: Exception) {
            }
        }
    }

    fun sendKey(keyName: String): Boolean {
        val k = keyName.trim().lowercase()
        val am = getSystemService(Context.AUDIO_SERVICE) as? AudioManager
        when (k) {
            "android_back", "esc" -> { postGlobalAction(GLOBAL_ACTION_BACK); return true }
            "android_home", "win", "home" -> { postGlobalAction(GLOBAL_ACTION_HOME); return true }
            "android_recents", "alt_tab" -> { postGlobalAction(GLOBAL_ACTION_RECENTS); return true }
            "android_notifications" -> { postGlobalAction(GLOBAL_ACTION_NOTIFICATIONS); return true }
            "android_quick_settings" -> { postGlobalAction(GLOBAL_ACTION_QUICK_SETTINGS); return true }
            "android_power" -> { postGlobalAction(GLOBAL_ACTION_POWER_DIALOG); return true }
            "android_wake" -> { wakeScreen(); return true }
            "android_lock", "lock_pc" -> {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                    postGlobalAction(GLOBAL_ACTION_LOCK_SCREEN)
                }
                return true
            }
            "vol_up" -> { am?.adjustSuggestedStreamVolume(AudioManager.ADJUST_RAISE, AudioManager.USE_DEFAULT_STREAM_TYPE, AudioManager.FLAG_SHOW_UI); return true }
            "vol_down" -> { am?.adjustSuggestedStreamVolume(AudioManager.ADJUST_LOWER, AudioManager.USE_DEFAULT_STREAM_TYPE, AudioManager.FLAG_SHOW_UI); return true }
            "vol_mute" -> { am?.adjustSuggestedStreamVolume(AudioManager.ADJUST_TOGGLE_MUTE, AudioManager.USE_DEFAULT_STREAM_TYPE, AudioManager.FLAG_SHOW_UI); return true }
            "up", "pgup" -> {
                val dist = if (k == "pgup") 0.34 else 0.24
                return swipe(0.5, 0.5 - dist, 0.5, 0.5 + dist, 240L).first
            }
            "down", "pgdn" -> {
                val dist = if (k == "pgdn") 0.34 else 0.24
                return swipe(0.5, 0.5 + dist, 0.5, 0.5 - dist, 240L).first
            }
            "left" -> {
                return swipe(0.22, 0.5, 0.78, 0.5, 240L).first
            }
            "right" -> {
                return swipe(0.78, 0.5, 0.22, 0.5, 240L).first
            }
            "backspace" -> {
                mainHandler.post {
                    val node = findFocusedEditable() ?: return@post
                    val cur = node.text?.toString() ?: ""
                    if (cur.isNotEmpty()) {
                        val args = Bundle().apply {
                            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, cur.dropLast(1))
                        }
                        node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
                    }
                }
                return true
            }
            "enter" -> {
                mainHandler.post {
                    val node = findFocusedEditable()
                    if (node != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                        node.performAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_IME_ENTER.id)
                    }
                }
                return true
            }
            else -> return false
        }
    }
}
