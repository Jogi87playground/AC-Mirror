package com.aquarius.mirror

import android.content.Context
import java.util.Locale

/**
 * Lokalizacja natywnych ekranów (skaner QR, powiadomienie serwera).
 * Język wybiera użytkownik w interfejsie WebView (en / pl / ru / zh);
 * domyślnie język systemu (lub angielski, gdy nieobsługiwany).
 */
object I18n {
    private const val PREFS = "ac_mirror_v1"
    private const val K_LANG = "ui_lang"
    val SUPPORTED = listOf("en", "pl", "ru", "zh")

    private val S: Map<String, Map<String, String>> = mapOf(
        "notif_channel" to mapOf(
            "pl" to "AC Mirror — Serwer ekranu",
            "en" to "AC Mirror — Screen server",
            "ru" to "AC Mirror — Сервер экрана",
            "zh" to "AC Mirror — 屏幕服务器"
        ),
        "notif_channel_desc" to mapOf(
            "pl" to "Utrzymuje udostępnianie ekranu i zdalne sterowanie tym urządzeniem",
            "en" to "Keeps screen sharing and remote control of this device running",
            "ru" to "Поддерживает трансляцию экрана и удалённое управление этим устройством",
            "zh" to "保持此设备的屏幕共享和远程控制"
        ),
        "notif_title" to mapOf(
            "pl" to "AC Mirror — Tryb Serwera aktywny",
            "en" to "AC Mirror — Server Mode active",
            "ru" to "AC Mirror — режим сервера активен",
            "zh" to "AC Mirror — 服务器模式已启用"
        ),
        "qr_no_camera" to mapOf(
            "pl" to "Brak zgody na kamerę",
            "en" to "Camera permission denied",
            "ru" to "Нет разрешения на камеру",
            "zh" to "未获得相机权限"
        ),
        "qr_dialog_title" to mapOf(
            "pl" to "Kamera i parowanie QR",
            "en" to "Camera & QR pairing",
            "ru" to "Камера и сопряжение по QR",
            "zh" to "相机与二维码配对"
        ),
        "qr_dialog_msg" to mapOf(
            "pl" to "AC Mirror używa kamery wyłącznie lokalnie (ML Kit on-device) do odczytu kodu QR parowania (acmirror:// lub acalex://).",
            "en" to "AC Mirror uses the camera only locally (on-device ML Kit) to read the pairing QR code (acmirror:// or acalex://).",
            "ru" to "AC Mirror использует камеру только локально (ML Kit на устройстве) для чтения QR-кода сопряжения (acmirror:// или acalex://).",
            "zh" to "AC Mirror 仅在本地使用相机（设备端 ML Kit）读取配对二维码（acmirror:// 或 acalex://）。"
        ),
        "accept" to mapOf("pl" to "Akceptuję", "en" to "Accept", "ru" to "Принимаю", "zh" to "接受"),
        "cancel" to mapOf("pl" to "Anuluj", "en" to "Cancel", "ru" to "Отмена", "zh" to "取消"),
        "qr_aim" to mapOf(
            "pl" to "Skieruj na kod QR AC Mirror lub AC Remote Host",
            "en" to "Point at an AC Mirror or AC Remote Host QR code",
            "ru" to "Наведите на QR-код AC Mirror или AC Remote Host",
            "zh" to "请对准 AC Mirror 或 AC Remote Host 的二维码"
        ),
        "qr_starting" to mapOf(
            "pl" to "Uruchamiam kamerę…",
            "en" to "Starting camera…",
            "ru" to "Запуск камеры…",
            "zh" to "正在启动相机…"
        ),
        "qr_aim_focus" to mapOf(
            "pl" to "Skieruj na kod QR (20–30 cm). Dotknij ekranu, aby wyostrzyć.",
            "en" to "Point at the QR code (20–30 cm). Tap the screen to focus.",
            "ru" to "Наведите на QR-код (20–30 см). Коснитесь экрана для фокусировки.",
            "zh" to "对准二维码（20–30 厘米）。轻触屏幕可对焦。"
        ),
        "qr_camera_error" to mapOf(
            "pl" to "Błąd kamery: ",
            "en" to "Camera error: ",
            "ru" to "Ошибка камеры: ",
            "zh" to "相机错误："
        ),
        "qr_recognized" to mapOf(
            "pl" to "Kod rozpoznany!",
            "en" to "Code recognized!",
            "ru" to "Код распознан!",
            "zh" to "已识别二维码！"
        )
    )

    private fun systemLang(): String {
        val l = Locale.getDefault().language.lowercase(Locale.ROOT)
        return if (l in SUPPORTED) l else "en"
    }

    /** Zapisany wybór użytkownika ("" = brak wyboru). */
    fun getSaved(ctx: Context): String =
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(K_LANG, "") ?: ""

    fun setSaved(ctx: Context, lang: String?) {
        val l = (lang ?: "").lowercase(Locale.ROOT)
        if (l !in SUPPORTED) return
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(K_LANG, l).apply()
    }

    fun lang(ctx: Context): String = getSaved(ctx).takeIf { it in SUPPORTED } ?: systemLang()

    fun t(ctx: Context, key: String): String {
        val m = S[key] ?: return key
        return m[lang(ctx)] ?: m["en"] ?: key
    }
}
