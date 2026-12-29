package com.aquarius.mirror

import android.content.Context
import android.content.SharedPreferences
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

object AppConfig {
    private const val PREFS = "ac_mirror_v1"
    private const val KEY_ALIAS = "ac_mirror_vault_aes"
    private const val K_HOST_PORT = "host_port"
    private const val K_HOST_TOKEN_ENC = "host_token_enc"
    private const val K_HOST_TOKEN_RAW = "host_token_raw"
    private const val K_HOST_TUNNEL = "host_tunnel"
    private const val K_HOST_NAME = "host_name"
    private const val K_QR_LICENSE = "qr_license_ok"
    private const val K_DEVICES_ENC = "devices_json_enc"
    private const val K_DEVICES_RAW = "devices_json_raw"

    private fun prefs(ctx: Context): SharedPreferences =
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    // ---- Android Keystore AES/GCM ----
    private fun getOrCreateKey(): SecretKey? = try {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(KEY_ALIAS, null) as? SecretKey) ?: run {
            val kg = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
            val spec = KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
            kg.init(spec)
            kg.generateKey()
        }
    } catch (_: Exception) {
        null
    }

    private fun encrypt(plain: String): String? {
        return try {
            val key = getOrCreateKey() ?: return null
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, key)
            val iv = cipher.iv
            val ct = cipher.doFinal(plain.toByteArray(Charsets.UTF_8))
            Base64.encodeToString(iv, Base64.NO_WRAP) + "." + Base64.encodeToString(ct, Base64.NO_WRAP)
        } catch (_: Exception) {
            null
        }
    }

    private fun decrypt(encoded: String): String? {
        return try {
            val parts = encoded.split('.')
            if (parts.size != 2) return null
            val key = getOrCreateKey() ?: return null
            val iv = Base64.decode(parts[0], Base64.NO_WRAP)
            val ct = Base64.decode(parts[1], Base64.NO_WRAP)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(128, iv))
            String(cipher.doFinal(ct), Charsets.UTF_8)
        } catch (_: Exception) {
            null
        }
    }

    private fun saveSecret(ctx: Context, encKey: String, rawKey: String, value: String) {
        val enc = encrypt(value)
        if (enc != null) {
            prefs(ctx).edit().putString(encKey, enc).remove(rawKey).apply()
        } else {
            prefs(ctx).edit().putString(rawKey, value).apply()
        }
    }

    private fun readSecret(ctx: Context, encKey: String, rawKey: String): String {
        val enc = prefs(ctx).getString(encKey, null)
        if (!enc.isNullOrEmpty()) {
            val dec = decrypt(enc)
            if (dec != null) return dec
        }
        return prefs(ctx).getString(rawKey, "") ?: ""
    }

    // ---- Host (Tryb serwera na tym telefonie) ----
    fun getHostPort(ctx: Context): Int = prefs(ctx).getInt(K_HOST_PORT, 8766)
    fun setHostPort(ctx: Context, port: Int) = prefs(ctx).edit().putInt(K_HOST_PORT, port.coerceIn(1024, 65535)).apply()

    fun getHostTunnel(ctx: Context): String = prefs(ctx).getString(K_HOST_TUNNEL, "") ?: ""
    fun setHostTunnel(ctx: Context, url: String) = prefs(ctx).edit().putString(K_HOST_TUNNEL, url.trim()).apply()

    fun getHostName(ctx: Context): String =
        (prefs(ctx).getString(K_HOST_NAME, "") ?: "").ifBlank { android.os.Build.MODEL ?: "Android" }
    fun setHostName(ctx: Context, name: String) = prefs(ctx).edit().putString(K_HOST_NAME, name.trim()).apply()

    fun getHostToken(ctx: Context): String {
        val cur = readSecret(ctx, K_HOST_TOKEN_ENC, K_HOST_TOKEN_RAW).trim()
        if (cur.isNotEmpty()) return cur
        val fresh = generateToken()
        setHostToken(ctx, fresh)
        return fresh
    }

    fun setHostToken(ctx: Context, token: String) {
        val t = token.trim()
        if (t.isNotEmpty()) saveSecret(ctx, K_HOST_TOKEN_ENC, K_HOST_TOKEN_RAW, t)
    }

    fun generateToken(): String {
        val bytes = ByteArray(16)
        SecureRandom().nextBytes(bytes)
        val hex = bytes.joinToString("") { "%02x".format(it) }
        return "acm-$hex"
    }

    fun maskToken(token: String): String {
        val t = token.trim()
        return if (t.isEmpty()) "" else "**** (${t.length})"
    }

    // ---- Zapisane urzadzenia (zaszyfrowany JSON z tokenami) ----
    fun getDevicesJson(ctx: Context): String =
        readSecret(ctx, K_DEVICES_ENC, K_DEVICES_RAW).ifBlank { "[]" }

    fun saveDevicesJson(ctx: Context, json: String) {
        saveSecret(ctx, K_DEVICES_ENC, K_DEVICES_RAW, json.ifBlank { "[]" })
    }

    fun isQrLicenseAccepted(ctx: Context): Boolean = prefs(ctx).getBoolean(K_QR_LICENSE, false)
    fun setQrLicenseAccepted(ctx: Context, ok: Boolean) = prefs(ctx).edit().putBoolean(K_QR_LICENSE, ok).apply()

    fun normTunnel(t: String): String {
        val s = t.trim()
        if (s.isEmpty()) return ""
        val withScheme = if (s.startsWith("http")) s else "https://$s"
        return withScheme.trimEnd('/')
    }

    fun buildCandidateUrls(mode: String, ip: String, port: String, tailscale: String, tunnel: String): List<String> {
        val out = ArrayList<String>()
        val p = port.trim().ifEmpty { "8766" }
        val lanUrl = if (ip.trim().isNotEmpty()) "http://${ip.trim()}:$p" else ""
        val tsClean = tailscale.trim().removePrefix("http://").removePrefix("https://").trimEnd('/')
        val tsUrl = when {
            tsClean.isEmpty() -> ""
            tsClean.contains(':') -> "http://$tsClean"
            else -> "http://$tsClean:$p"
        }
        val tunUrl = normTunnel(tunnel)
        fun push(u: String) { if (u.isNotEmpty() && !out.contains(u)) out.add(u) }
        when (mode.lowercase()) {
            "lan" -> { push(lanUrl); push(tsUrl) }
            "tunnel" -> push(tunUrl)
            else -> { push(lanUrl); push(tsUrl); push(tunUrl) }
        }
        return out
    }
}
