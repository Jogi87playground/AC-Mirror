package com.aquarius.mirror

import android.os.Handler
import android.os.Looper
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.SocketTimeoutException
import java.security.SecureRandom
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

object LanProof {
    fun newNonce(): String {
        val b = ByteArray(16)
        SecureRandom().nextBytes(b)
        return b.joinToString("") { "%02x".format(it) }
    }

    fun sign(token: String, nonce: String, address: String): String {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(token.toByteArray(Charsets.UTF_8), "HmacSHA256"))
        val digest = mac.doFinal("$nonce $address".toByteArray(Charsets.UTF_8))
        return digest.joinToString("") { "%02x".format(it) }
    }

    fun verify(token: String, nonce: String, address: String, proof: String): Boolean {
        if (token.length < 16 || nonce.isEmpty() || proof.isEmpty()) return false
        return sign(token, nonce, address).equals(proof.trim(), ignoreCase = true)
    }
}

class LanDiscovery {
    companion object {
        const val PORT = 9877
    }

    data class FoundHost(
        val ip: String,
        val port: String,
        val deviceType: String,
        val name: String,
        val verified: Boolean
    )

    interface Callback {
        fun onFinished(hosts: List<FoundHost>)
        fun onError(message: String)
    }

    private val mainHandler = Handler(Looper.getMainLooper())

    fun discover(knownTokens: List<String>, timeoutMs: Long = 2200L, callback: Callback) {
        Thread({
            val found = LinkedHashMap<String, FoundHost>()
            var socket: DatagramSocket? = null
            try {
                socket = DatagramSocket()
                socket.broadcast = true
                socket.soTimeout = 300
                val nonce = LanProof.newNonce()
                val dst = InetAddress.getByName("255.255.255.255")
                for (msg in listOf("AC_MIRROR_DISCOVER $nonce", "AC_REMOTE_DISCOVER $nonce")) {
                    val bytes = msg.toByteArray(Charsets.UTF_8)
                    socket.send(DatagramPacket(bytes, bytes.size, dst, PORT))
                }
                val deadline = System.currentTimeMillis() + timeoutMs
                val buf = ByteArray(512)
                while (System.currentTimeMillis() < deadline) {
                    val pkt = DatagramPacket(buf, buf.size)
                    try {
                        socket.receive(pkt)
                        val raw = String(pkt.data, 0, pkt.length, Charsets.UTF_8).trim()
                        val parts = raw.split(" ").filter { it.isNotEmpty() }
                        if (parts.size < 2) continue
                        val hp = parts[1]
                        val colon = hp.lastIndexOf(':')
                        if (colon <= 0) continue
                        val ip = hp.substring(0, colon)
                        val port = hp.substring(colon + 1)
                        if (parts[0] == "AC_MIRROR_HOST") {
                            val dt = if (parts.size >= 3) parts[2] else "windows"
                            val name = if (parts.size >= 4) parts[3].replace('_', ' ') else ip
                            val proof = if (parts.size >= 5) parts[4] else ""
                            val ok = knownTokens.any { LanProof.verify(it, nonce, hp, proof) }
                            found[hp] = FoundHost(ip, port, dt, name, ok)
                        } else if (parts[0] == "AC_REMOTE_HOST" && !found.containsKey(hp)) {
                            val proof = if (parts.size >= 3) parts[2] else ""
                            val ok = knownTokens.any { LanProof.verify(it, nonce, hp, proof) }
                            found[hp] = FoundHost(ip, port, "windows", "PC ($ip)", ok)
                        }
                    } catch (_: SocketTimeoutException) {
                    }
                }
            } catch (e: Exception) {
                mainHandler.post { callback.onError(e.message ?: "Błąd discovery") }
                return@Thread
            } finally {
                try { socket?.close() } catch (_: Exception) {}
            }
            mainHandler.post { callback.onFinished(found.values.toList()) }
        }, "MirrorLanDiscovery").apply { isDaemon = true }.start()
    }
}
