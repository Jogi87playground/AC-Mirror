package com.aquarius.mirror

import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedInputStream
import java.io.ByteArrayOutputStream
import java.io.OutputStream
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.URLDecoder
import java.security.MessageDigest
import java.util.concurrent.Executors

/**
 * Lekki wbudowany serwer HTTP/1.1 (z Keep-Alive i strumieniem MJPEG) dla Android Host Mode w AC Mirror.
 * Ten sam protokol co Windows AC Mirror Host:
 *   GET  /api/ping
 *   GET  /api/screen?w=&q=
 *   GET  /api/stream?w=&q=&fps=&token=  (MJPEG multipart/x-mixed-replace)
 *   POST /api/action
 *   GET  /           (wbudowany podglad WWW z przegladarki)
 */
class MirrorHttpServer(
    private val port: Int,
    private val tokenProvider: () -> String,
    private val pingProvider: () -> JSONObject,
    private val screenProvider: (maxW: Int, quality: Int) -> Pair<ByteArray?, Pair<Int, Int>>,
    private val actionHandler: (action: String, params: JSONObject) -> Pair<Boolean, String>
) {
    @Volatile
    private var running = false
    private var serverSocket: ServerSocket? = null
    private val pool = Executors.newCachedThreadPool()

    fun start(): Boolean {
        if (running) return true
        return try {
            val ss = ServerSocket()
            ss.reuseAddress = true
            ss.bind(InetSocketAddress("0.0.0.0", port))
            serverSocket = ss
            running = true
            Thread({ acceptLoop(ss) }, "MirrorHttpAccept").apply {
                isDaemon = true
                start()
            }
            true
        } catch (_: Exception) {
            false
        }
    }

    fun stop() {
        running = false
        try { serverSocket?.close() } catch (_: Exception) {}
        serverSocket = null
        try { pool.shutdownNow() } catch (_: Exception) {}
    }

    private fun acceptLoop(ss: ServerSocket) {
        while (running) {
            try {
                val client = ss.accept()
                pool.execute { handleClient(client) }
            } catch (_: Exception) {
                if (!running) break
            }
        }
    }

    private fun constTimeEq(a: String, b: String): Boolean =
        MessageDigest.isEqual(a.toByteArray(Charsets.UTF_8), b.toByteArray(Charsets.UTF_8))

    private fun handleClient(sock: Socket) {
        try {
            sock.tcpNoDelay = true
            sock.soTimeout = 15000
            val inp = BufferedInputStream(sock.getInputStream())
            val out = sock.getOutputStream()

            while (running) {
                val headerBytes = ByteArrayOutputStream()
                var matched = 0
                while (headerBytes.size() < 32768) {
                    val b = inp.read()
                    if (b < 0) return
                    headerBytes.write(b)
                    matched = when {
                        matched == 0 && b == '\r'.code -> 1
                        matched == 1 && b == '\n'.code -> 2
                        matched == 2 && b == '\r'.code -> 3
                        matched == 3 && b == '\n'.code -> 4
                        b == '\r'.code -> 1
                        else -> 0
                    }
                    if (matched == 4) break
                }
                val headText = headerBytes.toString("ISO-8859-1")
                val lines = headText.split("\r\n")
                if (lines.isEmpty()) return
                val reqParts = lines[0].split(" ")
                if (reqParts.size < 2) return
                val method = reqParts[0].uppercase()
                val fullPath = reqParts[1]
                val httpVer = if (reqParts.size >= 3) reqParts[2].uppercase() else "HTTP/1.1"

                val headers = HashMap<String, String>()
                for (i in 1 until lines.size) {
                    val line = lines[i]
                    val colon = line.indexOf(':')
                    if (colon > 0) {
                        headers[line.substring(0, colon).trim().lowercase()] = line.substring(colon + 1).trim()
                    }
                }
                val connHdr = headers["connection"]?.lowercase() ?: ""
                val keepAlive = (httpVer != "HTTP/1.0") && (connHdr != "close")

                if (method == "OPTIONS") {
                    sendResponse(out, 204, "text/plain", ByteArray(0), keepAlive = keepAlive)
                    if (!keepAlive) return
                    continue
                }

                val qIdx = fullPath.indexOf('?')
                val route = if (qIdx >= 0) fullPath.substring(0, qIdx) else fullPath
                val query = parseQuery(if (qIdx >= 0) fullPath.substring(qIdx + 1) else "")

                if (method == "GET" && (route == "/" || route == "/index.html")) {
                    sendResponse(out, 200, "text/html; charset=utf-8", WEB_HTML.toByteArray(Charsets.UTF_8), keepAlive = keepAlive)
                    if (!keepAlive) return
                    continue
                }

                val expectedToken = tokenProvider()
                val hdrToken = headers["x-ac-token"] ?: ""
                val gotToken = if (hdrToken.isNotEmpty()) hdrToken else if (route == "/api/stream") (query["token"] ?: "") else ""
                if (expectedToken.isNotEmpty() && !constTimeEq(gotToken, expectedToken)) {
                    sendJson(out, 401, JSONObject().put("ok", false).put("error", "Unauthorized"), keepAlive = false)
                    return
                }

                if (method == "GET" && route == "/api/ping") {
                    sendJson(out, 200, pingProvider(), keepAlive = keepAlive)
                    if (!keepAlive) return
                    continue
                }

                if (method == "GET" && route == "/api/screen") {
                    val w = (query["w"]?.toIntOrNull() ?: 960).coerceIn(240, 2160)
                    val q = (query["q"]?.toIntOrNull() ?: 65).coerceIn(20, 95)
                    val (jpeg, dims) = screenProvider(w, q)
                    if (jpeg == null) {
                        sendJson(out, 503, JSONObject().put("ok", false).put("error", "Oczekiwanie na klatkę ekranu Androida"), keepAlive = keepAlive)
                    } else {
                        val extra = mapOf(
                            "Cache-Control" to "no-store",
                            "X-Device-Type" to "android",
                            "X-Screen" to "${dims.first}x${dims.second}"
                        )
                        sendResponse(out, 200, "image/jpeg", jpeg, extra, keepAlive = keepAlive)
                    }
                    if (!keepAlive) return
                    continue
                }

                if (method == "GET" && route == "/api/stream") {
                    val w = (query["w"]?.toIntOrNull() ?: 960).coerceIn(240, 2160)
                    val q = (query["q"]?.toIntOrNull() ?: 60).coerceIn(20, 95)
                    val fps = (query["fps"]?.toIntOrNull() ?: 18).coerceIn(2, 30)
                    streamMjpeg(out, w, q, fps)
                    return
                }

                if (method == "POST" && route == "/api/action") {
                    val cl = (headers["content-length"]?.toIntOrNull() ?: 0).coerceIn(0, 65536)
                    val bodyBytes = ByteArray(cl)
                    var read = 0
                    while (read < cl) {
                        val n = inp.read(bodyBytes, read, cl - read)
                        if (n <= 0) break
                        read += n
                    }
                    val body = try {
                        JSONObject(String(bodyBytes, 0, read, Charsets.UTF_8))
                    } catch (_: Exception) {
                        sendJson(out, 400, JSONObject().put("ok", false).put("error", "Invalid JSON"), keepAlive = keepAlive)
                        if (!keepAlive) return
                        continue
                    }
                    val action = body.optString("action", "")
                    val params = body.optJSONObject("params") ?: JSONObject()
                    val (ok, msg) = actionHandler(action, params)
                    sendJson(out, if (ok) 200 else 400, JSONObject().put("ok", ok).put("action", action).put("message", msg), keepAlive = keepAlive)
                    if (!keepAlive) return
                    continue
                }

                sendJson(out, 404, JSONObject().put("ok", false).put("error", "Not found: $route"), keepAlive = keepAlive)
                if (!keepAlive) return
            }
        } catch (_: Exception) {
        } finally {
            try { sock.close() } catch (_: Exception) {}
        }
    }

    private fun streamMjpeg(out: OutputStream, w: Int, q: Int, fps: Int) {
        val intervalMs = (1000L / fps.coerceIn(2, 30)).coerceAtLeast(16L)
        val hdr = buildString {
            append("HTTP/1.1 200 OK\r\n")
            append("Content-Type: multipart/x-mixed-replace; boundary=").append(MJPEG_BOUNDARY).append("\r\n")
            append("Cache-Control: no-store, no-cache, must-revalidate\r\n")
            append("Pragma: no-cache\r\n")
            append("X-Accel-Buffering: no\r\n")
            append("X-Device-Type: android\r\n")
            append("Access-Control-Allow-Origin: *\r\n")
            append("Connection: close\r\n\r\n")
        }
        out.write(hdr.toByteArray(Charsets.ISO_8859_1))
        out.flush()
        val crlf = "\r\n".toByteArray(Charsets.ISO_8859_1)
        while (running) {
            val t0 = System.currentTimeMillis()
            val (jpeg, _) = screenProvider(w, q)
            if (jpeg == null) {
                try { Thread.sleep(120L) } catch (_: InterruptedException) { break }
                continue
            }
            val partHdr = "--$MJPEG_BOUNDARY\r\nContent-Type: image/jpeg\r\nContent-Length: ${jpeg.size}\r\n\r\n"
            out.write(partHdr.toByteArray(Charsets.ISO_8859_1))
            out.write(jpeg)
            out.write(crlf)
            out.flush()
            val rem = intervalMs - (System.currentTimeMillis() - t0)
            if (rem > 2L) {
                try { Thread.sleep(rem) } catch (_: InterruptedException) { break }
            }
        }
    }

    private fun parseQuery(qs: String): Map<String, String> {
        val m = HashMap<String, String>()
        if (qs.isEmpty()) return m
        for (part in qs.split('&')) {
            val eq = part.indexOf('=')
            if (eq > 0) {
                val k = part.substring(0, eq)
                val rawV = part.substring(eq + 1)
                val v = try { URLDecoder.decode(rawV, "UTF-8") } catch (_: Exception) { rawV }
                m[k] = v
            }
        }
        return m
    }

    private fun sendJson(out: OutputStream, status: Int, obj: JSONObject, keepAlive: Boolean = false) {
        sendResponse(out, status, "application/json; charset=utf-8", obj.toString().toByteArray(Charsets.UTF_8), keepAlive = keepAlive)
    }

    private fun sendResponse(
        out: OutputStream,
        status: Int,
        contentType: String,
        body: ByteArray,
        extraHeaders: Map<String, String> = emptyMap(),
        keepAlive: Boolean = false
    ) {
        val reason = when (status) {
            200 -> "OK"
            204 -> "No Content"
            400 -> "Bad Request"
            401 -> "Unauthorized"
            404 -> "Not Found"
            503 -> "Service Unavailable"
            else -> "Error"
        }
        val sb = StringBuilder()
        sb.append("HTTP/1.1 ").append(status).append(' ').append(reason).append("\r\n")
        if (status != 204) {
            sb.append("Content-Type: ").append(contentType).append("\r\n")
            sb.append("Content-Length: ").append(body.size).append("\r\n")
        }
        sb.append("Access-Control-Allow-Origin: *\r\n")
        sb.append("Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n")
        sb.append("Access-Control-Allow-Headers: Content-Type, X-AC-Token\r\n")
        sb.append("Access-Control-Expose-Headers: X-Cursor, X-Screen, X-Device-Type\r\n")
        sb.append("Access-Control-Max-Age: 600\r\n")
        if (keepAlive) {
            sb.append("Connection: keep-alive\r\n")
            sb.append("Keep-Alive: timeout=15, max=200\r\n")
        } else {
            sb.append("Connection: close\r\n")
        }
        for ((k, v) in extraHeaders) sb.append(k).append(": ").append(v).append("\r\n")
        sb.append("\r\n")
        out.write(sb.toString().toByteArray(Charsets.ISO_8859_1))
        if (status != 204 && body.isNotEmpty()) out.write(body)
        out.flush()
    }

    companion object {
        private const val MJPEG_BOUNDARY = "acmirrorframe"
        private const val WEB_HTML = """<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AC Mirror — Android Host</title>
<style>*{box-sizing:border-box}body{margin:0;background:#0B0F19;color:#E6EDF7;font-family:Segoe UI,sans-serif;overflow:hidden}
#bar{display:flex;gap:6px;align-items:center;padding:8px 10px;background:#131A2A;border-bottom:1px solid rgba(56,189,248,.25);flex-wrap:wrap}
input,button,select{background:#0F1524;color:#E6EDF7;border:1px solid rgba(56,189,248,.35);border-radius:8px;padding:6px 10px;font-size:13px}
button{cursor:pointer}#stage{width:100vw;height:calc(100vh - 50px);display:flex;align-items:center;justify-content:center;background:#000}
#img{max-width:100%;max-height:100%;user-select:none;-webkit-user-drag:none}#st{margin-left:auto;font-size:12px;color:#93A3B8}</style></head><body>
<div id="bar"><b>📱 AC Mirror Android</b><input id="tok" type="password" placeholder="Token" size="20"><button id="go">Połącz</button>
<select id="q"><option value="720,48">LITE</option><option value="960,60" selected>SD</option><option value="1080,72">HD</option></select>
<select id="fps"><option value="18" selected>Std</option><option value="10">10 kl/s</option><option value="14">14 kl/s</option><option value="30">30 kl/s</option></select>
<button onclick="k('android_back')">◀ Wstecz</button><button onclick="k('android_home')">⬤ Home</button><button onclick="k('android_recents')">▢ Ostatnie</button>
<button onclick="k('android_wake')">💡 Wybudź</button><input id="txt" placeholder="Wpisz tekst + Enter" size="18"><span id="st">Rozłączony</span></div>
<div id="stage"><img id="img" draggable="false"></div><script>
const $=id=>document.getElementById(id);let tok=localStorage.getItem('acm_a_tok')||'',run=false,t=null,p0=null;
$('tok').value=tok;function n(e){const r=$('img').getBoundingClientRect();return{nx:Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),ny:Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))};}
function act(a,p){if(!tok)return;fetch('/api/action',{method:'POST',headers:{'Content-Type':'application/json','X-AC-Token':tok},body:JSON.stringify({action:a,params:p})});}
function k(key){act('key',{key});}
function start(){clearTimeout(t);if(!run)return;const[w,q]=$('q').value.split(','),fps=$('fps').value;
$('img').onload=()=>{$('st').textContent='MJPEG · '+fps+' kl/s';};$('img').onerror=()=>{$('st').textContent='Ponawiam…';t=setTimeout(start,1200);};
$('img').src='/api/stream?w='+w+'&q='+q+'&fps='+fps+'&token='+encodeURIComponent(tok)+'&_t='+Date.now();}
$('go').onclick=()=>{tok=$('tok').value.trim();localStorage.setItem('acm_a_tok',tok);run=true;start();};
$('q').onchange=$('fps').onchange=()=>{if(run)start();};
$('img').oncontextmenu=e=>{e.preventDefault();const p=n(e);act('touch_tap',{nx:p.nx,ny:p.ny,long:true});};
$('img').onmousedown=e=>{if(e.button!==0)return;p0={...n(e),x:e.clientX,y:e.clientY,t:Date.now()};};
window.onmouseup=e=>{if(!p0)return;const p1=n(e);const d=Math.hypot(e.clientX-p0.x,e.clientY-p0.y);if(d>12)act('touch_swipe',{x1:p0.nx,y1:p0.ny,x2:p1.nx,y2:p1.ny,duration_ms:260});else act('touch_tap',{nx:p1.nx,ny:p1.ny,long:Date.now()-p0.t>450});p0=null;};
$('txt').onkeydown=e=>{if(e.key==='Enter'){act('type_text',{text:$('txt').value,enter:true});$('txt').value='';}};
</script></body></html>"""
    }
}
