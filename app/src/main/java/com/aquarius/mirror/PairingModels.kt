package com.aquarius.mirror

import org.json.JSONObject
import java.util.Base64

data class PairingData(
    val v: Int,
    val name: String,
    val deviceType: String,
    val lan: String,
    val tunnel: String?,
    val token: String,
    val exp: Long,
    val tailscale: String? = null
)

object QrScanParser {
    val PAIR_PREFIXES = listOf("acmirror://pair?d=", "acalex://pair?d=")

    fun matchedPrefix(raw: String?): String? {
        if (raw.isNullOrBlank()) return null
        val t = raw.trim()
        for (pref in PAIR_PREFIXES) {
            if (t.length >= pref.length && t.substring(0, pref.length).equals(pref, ignoreCase = true)) {
                return pref
            }
        }
        return null
    }

    fun isPairUri(raw: String?): Boolean = matchedPrefix(raw) != null

    fun parse(raw: String?): String? {
        if (raw.isNullOrBlank()) return null
        val t = raw.trim()
        return if (isPairUri(t)) t else null
    }
}

object PairingUri {
    fun parse(uri: String?): PairingData? {
        if (uri.isNullOrBlank()) return null
        val t = uri.trim()
        val pref = QrScanParser.matchedPrefix(t) ?: return null
        val rest = t.substring(pref.length)
        val cut = rest.indexOfAny(charArrayOf('&', '#'))
        val payload = if (cut >= 0) rest.substring(0, cut) else rest
        if (payload.isBlank()) return null

        val jsonStr = try {
            val rem = payload.length % 4
            val padded = if (rem == 0) payload else payload + "=".repeat(4 - rem)
            String(Base64.getUrlDecoder().decode(padded), Charsets.UTF_8)
        } catch (_: Exception) {
            return null
        }

        val obj = try {
            JSONObject(jsonStr)
        } catch (_: Exception) {
            return null
        }

        if (!obj.has("v") || !obj.has("lan") || !obj.has("token") || !obj.has("exp")) return null
        val v = obj.optInt("v", -1)
        val name = obj.optString("name", "Urządzenie").trim().ifEmpty { "Urządzenie" }
        val deviceType = obj.optString("device_type", "windows").trim().lowercase().ifEmpty { "windows" }
        val lan = obj.optString("lan", "").trim()
        val token = obj.optString("token", "").trim()
        val exp = obj.optLong("exp", -1L)
        val tunnel = if (obj.isNull("tunnel")) null else obj.optString("tunnel", "").trim().ifEmpty { null }
        val tailscale = if (obj.isNull("tailscale")) null else obj.optString("tailscale", "").trim().ifEmpty { null }

        if (v < 0 || lan.isEmpty() || token.isEmpty() || exp <= 0L) return null
        return PairingData(v, name, deviceType, lan, tunnel, token, exp, tailscale)
    }

    fun encode(
        name: String,
        deviceType: String,
        lan: String,
        tailscale: String?,
        tunnel: String?,
        token: String,
        expSec: Long
    ): String {
        val obj = JSONObject().apply {
            put("v", 1)
            put("name", name)
            put("device_type", deviceType)
            put("lan", lan)
            put("tailscale", if (tailscale.isNullOrBlank()) JSONObject.NULL else tailscale)
            put("tunnel", if (tunnel.isNullOrBlank()) JSONObject.NULL else tunnel)
            put("token", token)
            put("exp", expSec)
        }
        val b64 = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(obj.toString().toByteArray(Charsets.UTF_8))
        return "acmirror://pair?d=$b64"
    }
}

object PairingValidator {
    const val SUPPORTED_VERSION = 1
    const val DEFAULT_PORT = "8766"

    data class Validated(
        val name: String,
        val deviceType: String,
        val host: String,
        val port: String,
        val tunnel: String,
        val token: String,
        val mode: String,
        val tailscale: String
    )

    sealed class Result {
        data class Ok(val value: Validated) : Result()
        data class Err(val message: String) : Result()
    }

    fun validate(data: PairingData?, nowSec: Long): Result {
        if (data == null) return Result.Err("Nieobsługiwany adres parowania")
        if (data.v != SUPPORTED_VERSION) return Result.Err("Nieobsługiwana wersja kodu parowania")
        if (data.exp <= nowSec) return Result.Err("Kod wygasł — wygeneruj nowy")
        val token = data.token.trim()
        if (token.isEmpty()) return Result.Err("Kod parowania nie zawiera tokenu")
        val hp = splitLan(data.lan) ?: return Result.Err("Nieprawidłowy adres LAN w kodzie parowania")
        val tunnel = data.tunnel?.trim().orEmpty()
        val tailscale = data.tailscale?.trim().orEmpty().let { if (splitLan(it) != null) it else "" }
        val mode = if (tailscale.isNotEmpty() || tunnel.isNotEmpty()) "auto" else "lan"
        val dt = if (data.deviceType == "android") "android" else "windows"
        return Result.Ok(Validated(data.name.ifBlank { "Urządzenie" }, dt, hp.first, hp.second, tunnel, token, mode, tailscale))
    }

    fun splitLan(lan: String?): Pair<String, String>? {
        val s = lan?.trim().orEmpty()
        if (s.isEmpty()) return null
        var host = s
        var port = DEFAULT_PORT
        val cut = s.lastIndexOf(':')
        if (cut >= 0) {
            val rawPort = s.substring(cut + 1).trim()
            host = s.substring(0, cut).trim()
            if (rawPort.isNotEmpty()) {
                val n = rawPort.toIntOrNull() ?: return null
                if (n < 1 || n > 65535) return null
                port = rawPort
            }
        }
        if (host.isEmpty() || host.contains(':') || host.contains(' ')) return null
        return host to port
    }
}
