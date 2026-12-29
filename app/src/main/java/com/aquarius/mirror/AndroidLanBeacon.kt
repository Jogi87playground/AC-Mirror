package com.aquarius.mirror

import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.NetworkInterface
import java.net.SocketTimeoutException

/**
 * UDP LAN Beacon po stronie Androida (port 9877) — dzieki niemu Windows AC Mirror
 * oraz inne tablety automatycznie wykrywaja telefon-serwer w sieci Wi-Fi.
 */
class AndroidLanBeacon(
    private val hostPort: Int,
    private val tokenProvider: () -> String,
    private val nameProvider: () -> String
) {
    @Volatile
    private var running = false
    private var socket: DatagramSocket? = null
    private var thread: Thread? = null

    companion object {
        fun detectIps(): Pair<String, String> {
            var lanIp = ""
            var tsIp = ""
            try {
                val ifaces = NetworkInterface.getNetworkInterfaces() ?: return "" to ""
                while (ifaces.hasMoreElements()) {
                    val ni = ifaces.nextElement()
                    if (!ni.isUp || ni.isLoopback) continue
                    val addrs = ni.inetAddresses
                    while (addrs.hasMoreElements()) {
                        val a = addrs.nextElement()
                        if (a is Inet4Address && !a.isLoopbackAddress) {
                            val ip = a.hostAddress ?: continue
                            if (isTailscaleIp(ip)) {
                                if (tsIp.isEmpty()) tsIp = ip
                            } else if (lanIp.isEmpty()) {
                                lanIp = ip
                            }
                        }
                    }
                }
            } catch (_: Exception) {
            }
            return lanIp to tsIp
        }

        fun isTailscaleIp(ip: String): Boolean {
            val p = ip.split(".")
            if (p.size != 4 || p[0] != "100") return false
            val second = p[1].toIntOrNull() ?: return false
            return second in 64..127
        }
    }

    fun start() {
        if (running) return
        running = true
        thread = Thread({ serve() }, "AndroidLanBeacon").apply {
            isDaemon = true
            start()
        }
    }

    fun stop() {
        running = false
        try { socket?.close() } catch (_: Exception) {}
        socket = null
    }

    private fun serve() {
        try {
            val s = DatagramSocket(LanDiscovery.PORT)
            s.broadcast = true
            s.soTimeout = 1000
            socket = s
            val buf = ByteArray(512)
            while (running) {
                try {
                    val pkt = DatagramPacket(buf, buf.size)
                    s.receive(pkt)
                    val msg = String(pkt.data, 0, pkt.length, Charsets.UTF_8).trim()
                    val reply = buildReply(msg) ?: continue
                    val out = reply.toByteArray(Charsets.UTF_8)
                    s.send(DatagramPacket(out, out.size, pkt.address, pkt.port))
                } catch (_: SocketTimeoutException) {
                } catch (_: Exception) {
                    if (!running) break
                }
            }
        } catch (_: Exception) {
            running = false
        } finally {
            try { socket?.close() } catch (_: Exception) {}
        }
    }

    private fun buildReply(msg: String): String? {
        val parts = msg.split(" ").filter { it.isNotEmpty() }
        if (parts.isEmpty() || parts.size > 2) return null
        val cmd = parts[0]
        if (cmd != "AC_MIRROR_DISCOVER" && cmd != "AC_REMOTE_DISCOVER") return null
        val nonce = if (parts.size == 2) parts[1] else ""
        val (lanIp, tsIp) = detectIps()
        val ip = lanIp.ifEmpty { tsIp }.ifEmpty { return null }
        val addr = "$ip:$hostPort"
        val tok = tokenProvider()
        val proof = if (nonce.length == 32 && tok.length >= 16) LanProof.sign(tok, nonce, addr) else ""
        return if (cmd == "AC_MIRROR_DISCOVER") {
            val safeName = nameProvider().trim().replace(Regex("\\s+"), "_").take(32).ifEmpty { "Android" }
            if (proof.isNotEmpty()) "AC_MIRROR_HOST $addr android $safeName $proof"
            else "AC_MIRROR_HOST $addr android $safeName"
        } else {
            if (proof.isNotEmpty()) "AC_REMOTE_HOST $addr $proof"
            else "AC_REMOTE_HOST $addr"
        }
    }
}
