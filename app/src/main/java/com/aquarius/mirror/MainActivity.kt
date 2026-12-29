package com.aquarius.mirror

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.media.projection.MediaProjectionManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.provider.Settings
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.Executors

class MainActivity : Activity() {

    companion object {
        private const val ASSET_URL = "file:///android_asset/ui/index.html"
        private const val REQ_QR_SCAN = 1004
        private const val REQ_MEDIA_PROJECTION = 1005
        private const val REQ_NOTIF_PERM = 1006
    }

    private lateinit var webView: WebView
    private val executor = Executors.newSingleThreadExecutor()
    private var pageReady = false
    private var pendingPairingUri: String? = null
    private var desktopImmersive = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        MirrorHostService.ensureChannel(this)
        applySystemBars()

        webView = WebView(this).apply { setBackgroundColor(0xFF0B0F19.toInt()) }
        val root = FrameLayout(this).apply {
            setBackgroundColor(0xFF0B0F19.toInt())
            addView(webView, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        }
        setContentView(root)
        applyInsets(root)

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = true
            allowContentAccess = true
            @Suppress("DEPRECATION")
            allowFileAccessFromFileURLs = true
            @Suppress("DEPRECATION")
            allowUniversalAccessFromFileURLs = true
            setSupportZoom(false)
            builtInZoomControls = false
            displayZoomControls = false
            cacheMode = WebSettings.LOAD_DEFAULT
            mixedContentMode = WebSettings.MIXED_CONTENT_ALWAYS_ALLOW
        }

        webView.webChromeClient = WebChromeClient()
        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val url = request?.url?.toString() ?: return false
                if (url.startsWith("file:///android_asset/")) return false
                if (url.startsWith("http://") || url.startsWith("https://")) openExternal(url)
                return true
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                pageReady = true
                callJs("window.mirrorOnResume && window.mirrorOnResume()")
                flushPendingPairing()
            }
        }

        webView.addJavascriptInterface(MirrorBridge(), "MirrorBridge")
        handlePairingIntent(intent)
        webView.loadUrl(ASSET_URL)
    }

    override fun onResume() {
        super.onResume()
        if (pageReady) callJs("window.mirrorOnResume && window.mirrorOnResume()")
    }

    override fun onNewIntent(newIntent: Intent) {
        super.onNewIntent(newIntent)
        setIntent(newIntent)
        handlePairingIntent(newIntent)
    }

    override fun onDestroy() {
        try { executor.shutdownNow() } catch (_: Exception) {}
        try { webView.destroy() } catch (_: Exception) {}
        super.onDestroy()
    }

    private fun applySystemBars() {
        try {
            @Suppress("DEPRECATION")
            window.statusBarColor = 0xFF0B0F19.toInt()
            @Suppress("DEPRECATION")
            window.navigationBarColor = 0xFF0B0F19.toInt()
            @Suppress("DEPRECATION")
            window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        } catch (_: Exception) {}
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            try {
                val mask = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or
                    WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
                window.insetsController?.setSystemBarsAppearance(0, mask)
            } catch (_: Exception) {}
        }
    }

    private fun applyInsets(root: View) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            window.setDecorFitsSystemWindows(false)
            root.setOnApplyWindowInsetsListener { v, insets ->
                val i = insets.getInsets(
                    WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime()
                )
                v.setPadding(i.left, i.top, i.right, i.bottom)
                WindowInsets.CONSUMED
            }
            root.requestApplyInsets()
        } else {
            root.fitsSystemWindows = true
        }
    }

    private inner class MirrorBridge {
        @JavascriptInterface
        fun vibrate(ms: Double) { doVibrate(ms.toLong()) }

        @JavascriptInterface
        fun getAppVersion(): String = BuildConfig.VERSION_NAME

        @JavascriptInterface
        fun getLanguage(): String = I18n.getSaved(this@MainActivity)

        @JavascriptInterface
        fun setLanguage(lang: String?) {
            I18n.setSaved(this@MainActivity, lang)
            // Odśwież nazwę kanału powiadomień w nowym języku
            MirrorHostService.ensureChannel(this@MainActivity)
        }

        @JavascriptInterface
        fun openUrl(url: String?) {
            val u = url?.trim() ?: return
            if (u.startsWith("https://") || u.startsWith("http://")) runOnUiThread { openExternal(u) }
        }

        @JavascriptInterface
        fun getDevices(): String = AppConfig.getDevicesJson(this@MainActivity)

        @JavascriptInterface
        fun saveDevices(json: String?) {
            AppConfig.saveDevicesJson(this@MainActivity, json ?: "[]")
        }

        @JavascriptInterface
        fun scanQr() {
            runOnUiThread {
                startActivityForResult(Intent(this@MainActivity, QrScannerActivity::class.java), REQ_QR_SCAN)
            }
        }

        @JavascriptInterface
        fun parsePairing(raw: String?): String {
            val out = JSONObject()
            val d = PairingUri.parse(raw)
            val res = PairingValidator.validate(d, System.currentTimeMillis() / 1000L)
            return when (res) {
                is PairingValidator.Result.Err -> out.put("ok", false).put("error", res.message).toString()
                is PairingValidator.Result.Ok -> {
                    val v = res.value
                    out.put("ok", true)
                        .put("name", v.name)
                        .put("device_type", v.deviceType)
                        .put("ip", v.host)
                        .put("port", v.port)
                        .put("tailscale", v.tailscale)
                        .put("tunnel", AppConfig.normTunnel(v.tunnel))
                        .put("mode", v.mode)
                        .put("token", v.token)
                        .put("tokenMask", AppConfig.maskToken(v.token))
                        .toString()
                }
            }
        }

        @JavascriptInterface
        fun discoverLan(tokensJson: String?) {
            val tokens = ArrayList<String>()
            try {
                val arr = JSONArray(tokensJson ?: "[]")
                for (i in 0 until arr.length()) {
                    val t = arr.optString(i, "")
                    if (t.isNotEmpty()) tokens.add(t)
                }
            } catch (_: Exception) {}
            LanDiscovery().discover(tokens, 2200L, object : LanDiscovery.Callback {
                override fun onFinished(hosts: List<LanDiscovery.FoundHost>) {
                    val arr = JSONArray()
                    for (h in hosts) {
                        arr.put(JSONObject().apply {
                            put("ip", h.ip)
                            put("port", h.port)
                            put("device_type", h.deviceType)
                            put("name", h.name)
                            put("verified", h.verified)
                        })
                    }
                    val q = JSONObject.quote(JSONObject().put("hosts", arr).toString())
                    callJs("window.onLanDiscovery && window.onLanDiscovery($q)")
                }

                override fun onError(message: String) {
                    val q = JSONObject.quote(JSONObject().put("hosts", JSONArray()).put("error", message).toString())
                    callJs("window.onLanDiscovery && window.onLanDiscovery($q)")
                }
            })
        }

        @JavascriptInterface
        fun testConnection(mode: String?, ip: String?, port: String?, tailscale: String?, tunnel: String?, token: String?) {
            executor.execute {
                val bases = AppConfig.buildCandidateUrls(mode ?: "auto", ip ?: "", port ?: "8766", tailscale ?: "", tunnel ?: "")
                val res = ConnectionTester.testAll(bases, token ?: "")
                val j = JSONObject()
                when (res) {
                    is ConnectionTester.Result.Ok -> j.put("state", "ok").put("base", res.baseUrl)
                        .put("hostname", res.hostname).put("device_type", res.deviceType).put("screen", res.screen)
                    ConnectionTester.Result.Rejected -> j.put("state", "rejected").put("error", "Odrzucono — zły token")
                    ConnectionTester.Result.NoResponse -> j.put("state", "timeout").put("error", "Brak odpowiedzi hosta")
                    is ConnectionTester.Result.Error -> j.put("state", "error").put("error", res.message)
                }
                val q = JSONObject.quote(j.toString())
                callJs("window.onConnectionTest && window.onConnectionTest($q)")
            }
        }

        @JavascriptInterface
        fun setDesktopFullscreen(enabled: Boolean, orientMode: String?) {
            runOnUiThread { applyDesktopFullscreen(enabled, orientMode ?: "auto") }
        }

        // ---- Android Host (Tryb serwera) ----
        @JavascriptInterface
        fun getHostStatus(): String {
            val (lanIp, tsIp) = AndroidLanBeacon.detectIps()
            val port = AppConfig.getHostPort(this@MainActivity)
            val tok = AppConfig.getHostToken(this@MainActivity)
            val name = AppConfig.getHostName(this@MainActivity)
            val tunnel = AppConfig.getHostTunnel(this@MainActivity)
            val lanStr = if (lanIp.isNotEmpty()) "$lanIp:$port" else if (tsIp.isNotEmpty()) "$tsIp:$port" else "127.0.0.1:$port"
            val tsStr = if (tsIp.isNotEmpty()) "$tsIp:$port" else null
            val exp = (System.currentTimeMillis() / 1000L) + 600L
            val pairUri = PairingUri.encode(name, "android", lanStr, tsStr, tunnel.ifBlank { null }, tok, exp)
            return JSONObject().apply {
                put("running", MirrorHostService.isRunning)
                put("projection", MirrorHostService.hasProjection)
                put("accessibility", MirrorAccessibilityService.isEnabled())
                put("port", port)
                put("name", name)
                put("lan_ip", lanIp)
                put("tailscale_ip", tsIp)
                put("tunnel", tunnel)
                put("token", tok)
                put("token_mask", AppConfig.maskToken(tok))
                put("pair_uri", pairUri)
                put("exp", exp)
            }.toString()
        }

        @JavascriptInterface
        fun saveHostConfig(name: String?, port: Int, tunnel: String?) {
            if (!name.isNullOrBlank()) AppConfig.setHostName(this@MainActivity, name)
            AppConfig.setHostPort(this@MainActivity, port)
            AppConfig.setHostTunnel(this@MainActivity, tunnel ?: "")
        }

        @JavascriptInterface
        fun rotateHostToken(): String {
            val fresh = AppConfig.generateToken()
            AppConfig.setHostToken(this@MainActivity, fresh)
            return getHostStatus()
        }

        @JavascriptInterface
        fun startAndroidHost() {
            runOnUiThread { requestProjectionAndStartHost() }
        }

        @JavascriptInterface
        fun stopAndroidHost() {
            runOnUiThread {
                val i = Intent(this@MainActivity, MirrorHostService::class.java).apply {
                    action = MirrorHostService.ACTION_STOP
                }
                startService(i)
                webView.postDelayed({ callJs("window.onHostStatusChanged && window.onHostStatusChanged()") }, 300)
            }
        }

        @JavascriptInterface
        fun openAccessibilitySettings() {
            runOnUiThread {
                try {
                    startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
                } catch (_: Exception) {}
            }
        }

        @JavascriptInterface
        fun openAppInfoSettings() {
            runOnUiThread {
                try {
                    val i = Intent(
                        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        Uri.parse("package:$packageName")
                    )
                    startActivity(i)
                } catch (_: Exception) {}
            }
        }
    }

    private fun openExternal(url: String) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (_: Exception) {}
    }

    private fun requestProjectionAndStartHost() {
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQ_NOTIF_PERM)
        }
        try {
            val mpm = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
            startActivityForResult(mpm.createScreenCaptureIntent(), REQ_MEDIA_PROJECTION)
        } catch (_: Exception) {
            callJs("window.onHostStatusChanged && window.onHostStatusChanged()")
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQ_QR_SCAN) {
            val j = JSONObject()
            val raw = if (resultCode == RESULT_OK) data?.getStringExtra(QrScannerActivity.EXTRA_RAW_URI) else null
            if (!raw.isNullOrBlank()) j.put("ok", true).put("raw", raw)
            else j.put("ok", false).put("error", "Anulowano skanowanie")
            val q = JSONObject.quote(j.toString())
            callJs("window.onQrScanResult && window.onQrScanResult($q)")
            return
        }
        if (requestCode == REQ_MEDIA_PROJECTION) {
            if (resultCode == RESULT_OK && data != null) {
                val i = Intent(this, MirrorHostService::class.java).apply {
                    action = MirrorHostService.ACTION_START
                    putExtra(MirrorHostService.EXTRA_RESULT_CODE, resultCode)
                    putExtra(MirrorHostService.EXTRA_RESULT_DATA, data)
                }
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) startForegroundService(i)
                else startService(i)
                webView.postDelayed({ callJs("window.onHostStatusChanged && window.onHostStatusChanged()") }, 450)
            } else {
                callJs("window.onHostStatusChanged && window.onHostStatusChanged('Odrzucono zgodę na nagrywanie ekranu')")
            }
        }
    }

    private fun handlePairingIntent(i: Intent?) {
        val data = i?.data ?: return
        val sch = data.scheme?.lowercase() ?: return
        if ((sch == "acmirror" || sch == "acalex") && data.host.equals("pair", ignoreCase = true)) {
            val raw = data.toString()
            if (pageReady) deliverPairing(raw) else pendingPairingUri = raw
        }
    }

    private fun flushPendingPairing() {
        val raw = pendingPairingUri ?: return
        pendingPairingUri = null
        deliverPairing(raw)
    }

    private fun deliverPairing(raw: String) {
        val q = JSONObject.quote(JSONObject().put("ok", true).put("raw", raw).toString())
        callJs("window.onQrScanResult && window.onQrScanResult($q)")
    }

    private fun applyDesktopFullscreen(enabled: Boolean, orientMode: String) {
        desktopImmersive = enabled
        try {
            requestedOrientation = when {
                !enabled -> ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
                orientMode == "landscape" -> ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                orientMode == "portrait" -> ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT
                else -> ActivityInfo.SCREEN_ORIENTATION_FULL_SENSOR
            }
        } catch (_: Exception) {}
        if (enabled) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            val ctrl = window.insetsController ?: return
            if (enabled) {
                ctrl.hide(WindowInsets.Type.systemBars())
                ctrl.systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            } else {
                ctrl.show(WindowInsets.Type.systemBars())
            }
        } else {
            @Suppress("DEPRECATION")
            window.decorView.systemUiVisibility = if (enabled) {
                View.SYSTEM_UI_FLAG_LAYOUT_STABLE or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or
                    View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
            } else View.SYSTEM_UI_FLAG_LAYOUT_STABLE
        }
    }

    @Deprecated("Activity back")
    override fun onBackPressed() {
        if (desktopImmersive && pageReady) {
            webView.evaluateJavascript("window.acDesktopBack && window.acDesktopBack()", null)
            applyDesktopFullscreen(false, "auto")
            return
        }
        @Suppress("DEPRECATION")
        super.onBackPressed()
    }

    private fun doVibrate(ms: Long) {
        try {
            val d = ms.coerceIn(5L, 200L)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                val vm = getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as VibratorManager
                vm.defaultVibrator.vibrate(VibrationEffect.createOneShot(d, VibrationEffect.DEFAULT_AMPLITUDE))
            } else {
                @Suppress("DEPRECATION")
                val v = getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
                v.vibrate(VibrationEffect.createOneShot(d, VibrationEffect.DEFAULT_AMPLITUDE))
            }
        } catch (_: Exception) {}
    }

    private fun callJs(js: String) {
        runOnUiThread {
            if (::webView.isInitialized) webView.evaluateJavascript(js, null)
        }
    }
}
