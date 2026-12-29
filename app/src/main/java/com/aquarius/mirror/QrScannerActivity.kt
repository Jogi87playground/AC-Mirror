package com.aquarius.mirror

import android.Manifest
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Size
import android.view.Gravity
import android.view.MotionEvent
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.FocusMeteringAction
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import com.google.mlkit.vision.barcode.BarcodeScannerOptions
import com.google.mlkit.vision.barcode.BarcodeScanning
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.common.InputImage
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

class QrScannerActivity : ComponentActivity() {
    companion object {
        const val EXTRA_RAW_URI = "raw_uri"
    }

    private lateinit var previewView: PreviewView
    private lateinit var statusText: TextView
    private lateinit var scanner: com.google.mlkit.vision.barcode.BarcodeScanner
    private val analysisExecutor by lazy { Executors.newSingleThreadExecutor() }
    private var finished = false
    private val focusHandler = Handler(Looper.getMainLooper())
    private var boundCamera: Camera? = null

    private val focusLoop = object : Runnable {
        override fun run() {
            if (finished) return
            val cam = boundCamera
            if (cam != null && previewView.width > 0) {
                focusAt(cam, previewView.width / 2f, previewView.height / 2f)
            }
            focusHandler.postDelayed(this, 2500L)
        }
    }

    private val cameraPermissionRequest =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted) startCamera() else {
                statusText.text = I18n.t(this, "qr_no_camera")
                statusText.postDelayed({ finish() }, 1500L)
            }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildUi()
        scanner = BarcodeScanning.getClient(
            BarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
        )
        if (!AppConfig.isQrLicenseAccepted(this)) {
            AlertDialog.Builder(this)
                .setTitle(I18n.t(this, "qr_dialog_title"))
                .setMessage(I18n.t(this, "qr_dialog_msg"))
                .setPositiveButton(I18n.t(this, "accept")) { _, _ ->
                    AppConfig.setQrLicenseAccepted(this, true)
                    ensureCameraPermission()
                }
                .setNegativeButton(I18n.t(this, "cancel")) { _, _ -> finish() }
                .setCancelable(false)
                .show()
        } else {
            ensureCameraPermission()
        }
    }

    override fun onDestroy() {
        focusHandler.removeCallbacksAndMessages(null)
        try { analysisExecutor.shutdownNow() } catch (_: Exception) {}
        super.onDestroy()
    }

    private fun buildUi() {
        val root = FrameLayout(this).apply { setBackgroundColor(0xFF0B0F19.toInt()) }
        previewView = PreviewView(this).apply { scaleType = PreviewView.ScaleType.FILL_CENTER }
        root.addView(previewView, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))

        val frame = android.view.View(this)
        val sizePx = (resources.displayMetrics.density * 240).toInt()
        frame.background = GradientDrawable().apply {
            shape = GradientDrawable.RECTANGLE
            setColor(Color.TRANSPARENT)
            setStroke((resources.displayMetrics.density * 3).toInt(), 0xFF38BDF8.toInt())
            cornerRadius = resources.displayMetrics.density * 16
        }
        root.addView(frame, FrameLayout.LayoutParams(sizePx, sizePx, Gravity.CENTER))

        statusText = TextView(this).apply {
            text = I18n.t(this@QrScannerActivity, "qr_aim")
            setTextColor(0xFFE6EDF7.toInt())
            textSize = 15f
            gravity = Gravity.CENTER
            setPadding(24, 14, 24, 14)
            setBackgroundColor(0xCC0B0F19.toInt())
        }
        root.addView(statusText, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM))

        val cancel = TextView(this).apply {
            text = I18n.t(this@QrScannerActivity, "cancel")
            setTextColor(0xFFE6EDF7.toInt())
            textSize = 15f
            setPadding(32, 18, 32, 18)
            setBackgroundColor(0xCC0B0F19.toInt())
            setOnClickListener { finish() }
        }
        root.addView(cancel, FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP or Gravity.END))
        setContentView(root)
    }

    private fun ensureCameraPermission() {
        if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) startCamera()
        else cameraPermissionRequest.launch(Manifest.permission.CAMERA)
    }

    private fun startCamera() {
        statusText.text = I18n.t(this, "qr_starting")
        val providerFuture = ProcessCameraProvider.getInstance(this)
        providerFuture.addListener({
            try {
                val provider = providerFuture.get()
                val preview = Preview.Builder().build().also { it.setSurfaceProvider(previewView.surfaceProvider) }
                val selector = ResolutionSelector.Builder()
                    .setResolutionStrategy(ResolutionStrategy(Size(1280, 720), ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER))
                    .build()
                val analysis = ImageAnalysis.Builder()
                    .setResolutionSelector(selector)
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                    .build()
                    .also { it.setAnalyzer(analysisExecutor) { proxy -> analyze(proxy) } }
                provider.unbindAll()
                val camera = provider.bindToLifecycle(this, CameraSelector.DEFAULT_BACK_CAMERA, preview, analysis)
                boundCamera = camera
                previewView.setOnTouchListener { v, ev ->
                    if (ev.action == MotionEvent.ACTION_UP) {
                        focusAt(camera, ev.x, ev.y)
                        v.performClick()
                    }
                    true
                }
                statusText.text = I18n.t(this, "qr_aim_focus")
                focusHandler.removeCallbacks(focusLoop)
                focusHandler.postDelayed(focusLoop, 800L)
            } catch (e: Exception) {
                statusText.text = I18n.t(this, "qr_camera_error") + (e.message ?: "?")
            }
        }, { runnable -> runOnUiThread(runnable) })
    }

    private fun focusAt(camera: Camera, x: Float, y: Float) {
        try {
            val pt = previewView.meteringPointFactory.createPoint(x, y)
            val act = FocusMeteringAction.Builder(pt, FocusMeteringAction.FLAG_AF or FocusMeteringAction.FLAG_AE)
                .setAutoCancelDuration(2, TimeUnit.SECONDS).build()
            camera.cameraControl.startFocusAndMetering(act)
        } catch (_: Exception) {}
    }

    private fun analyze(imageProxy: ImageProxy) {
        val mediaImage = imageProxy.image
        if (mediaImage == null || finished) {
            imageProxy.close()
            return
        }
        val input = InputImage.fromMediaImage(mediaImage, imageProxy.imageInfo.rotationDegrees)
        scanner.process(input)
            .addOnSuccessListener { barcodes ->
                for (b in barcodes) {
                    val raw = b.rawValue ?: continue
                    if (QrScanParser.isPairUri(raw)) {
                        finished = true
                        setResult(RESULT_OK, Intent().putExtra(EXTRA_RAW_URI, raw))
                        runOnUiThread {
                            statusText.text = I18n.t(this, "qr_recognized")
                            statusText.postDelayed({ finish() }, 250L)
                        }
                        return@addOnSuccessListener
                    }
                }
            }
            .addOnCompleteListener { imageProxy.close() }
    }
}
