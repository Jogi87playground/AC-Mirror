package com.aquarius.mirror

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

object ConnectionTester {
    sealed class Result {
        data class Ok(val baseUrl: String, val hostname: String, val deviceType: String, val screen: String) : Result()
        object Rejected : Result()
        object NoResponse : Result()
        data class Error(val message: String) : Result()
    }

    fun testAll(bases: List<String>, token: String): Result {
        if (bases.isEmpty()) return Result.Error("Brak adresu serwera")
        var last: Result = Result.NoResponse
        for (base in bases) {
            val r = testOne(base, token)
            last = r
            if (r is Result.Ok || r is Result.Rejected) return r
        }
        return last
    }

    fun testOne(baseUrl: String, token: String): Result {
        val url = baseUrl.trimEnd('/') + "/api/ping"
        return try {
            val conn = URL(url).openConnection() as HttpURLConnection
            try {
                conn.requestMethod = "GET"
                if (token.isNotEmpty()) conn.setRequestProperty("X-AC-Token", token)
                conn.connectTimeout = 3000
                conn.readTimeout = 4500
                val code = conn.responseCode
                when (code) {
                    200 -> {
                        val body = conn.inputStream.bufferedReader().use { it.readText() }
                        val j = JSONObject(body)
                        val host = j.optString("hostname", "")
                        val dt = j.optString("device_type", "windows")
                        val scrArr = j.optJSONArray("screen")
                        val scr = if (scrArr != null && scrArr.length() == 2) "${scrArr.optInt(0)}x${scrArr.optInt(1)}" else ""
                        Result.Ok(baseUrl, host, dt, scr)
                    }
                    401, 403 -> Result.Rejected
                    else -> Result.Error("HTTP $code")
                }
            } finally {
                conn.disconnect()
            }
        } catch (_: java.io.IOException) {
            Result.NoResponse
        } catch (e: Exception) {
            Result.Error(e.message ?: "Błąd sieci")
        }
    }
}
