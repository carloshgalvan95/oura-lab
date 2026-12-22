package lab.oura.app.network

import com.sun.net.httpserver.HttpServer
import java.io.IOException
import java.net.InetAddress
import java.net.InetSocketAddress
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class UrlConnectionTransportTest {
    private lateinit var server: HttpServer
    private var seenMethod = ""
    private var seenBody = ""
    private var seenAuth: String? = null

    @Before
    fun start() {
        server = HttpServer.create(InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0)
        server.createContext("/ok") { exchange ->
            seenMethod = exchange.requestMethod
            seenBody = exchange.requestBody.readBytes().toString(Charsets.UTF_8)
            seenAuth = exchange.requestHeaders.getFirst("Authorization")
            val payload = """{"hello":"world"}""".toByteArray()
            exchange.responseHeaders.add("ETag", "\"abc\"")
            exchange.sendResponseHeaders(200, payload.size.toLong())
            exchange.responseBody.use { it.write(payload) }
        }
        server.createContext("/missing") { exchange ->
            val payload = """{"error":"not_found"}""".toByteArray()
            exchange.sendResponseHeaders(404, payload.size.toLong())
            exchange.responseBody.use { it.write(payload) }
        }
        server.createContext("/moved") { exchange ->
            exchange.responseHeaders.add("Location", "http://127.0.0.1:1/elsewhere")
            exchange.sendResponseHeaders(302, -1)
            exchange.close()
        }
        server.start()
    }

    @After
    fun stop() {
        server.stop(0)
    }

    private fun url(path: String) = "http://127.0.0.1:${server.address.port}$path"

    private val transport = UrlConnectionTransport(requireHttps = false)

    @Test
    fun sendsMethodHeadersAndBodyAndReadsLowerCaseHeaders() {
        val response = transport.execute(
            HttpRequest("POST", url("/ok"), mapOf("Authorization" to "Bearer t"), body = "a=b"),
        )
        assertEquals("POST", seenMethod)
        assertEquals("a=b", seenBody)
        assertEquals("Bearer t", seenAuth)
        assertEquals(200, response.status)
        assertEquals("\"abc\"", response.headers["etag"])
        assertEquals("""{"hello":"world"}""", response.body)
    }

    @Test
    fun readsTheBodyOfAnErrorStatus() {
        val response = transport.execute(HttpRequest("GET", url("/missing")))
        assertEquals(404, response.status)
        assertTrue(response.body.contains("not_found"))
    }

    @Test
    fun doesNotFollowARedirect() {
        val response = transport.execute(HttpRequest("GET", url("/moved")))
        assertEquals(302, response.status)
    }

    @Test
    fun refusesCleartextByDefault() {
        try {
            UrlConnectionTransport().execute(HttpRequest("GET", url("/ok")))
            throw AssertionError("expected an IOException")
        } catch (_: IOException) {
            assertEquals("", seenMethod)
        }
    }

    @Test
    fun responseToStringHidesTheBody() {
        assertEquals("HttpResponse(status=200)", HttpResponse(200, emptyMap(), "secret").toString())
    }
}
