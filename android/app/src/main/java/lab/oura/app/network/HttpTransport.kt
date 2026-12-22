package lab.oura.app.network

import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

data class HttpRequest(
    val method: String,
    val url: String,
    val headers: Map<String, String> = emptyMap(),
    val body: String? = null,
)

/** Header names in [headers] are lower case. */
class HttpResponse(
    val status: Int,
    val headers: Map<String, String>,
    val body: String,
) {
    override fun toString(): String = "HttpResponse(status=$status)"
}

/** One blocking HTTP exchange. A transport error is an [IOException]; an HTTP status is not. */
fun interface HttpTransport {
    @Throws(IOException::class)
    fun execute(request: HttpRequest): HttpResponse
}

/** [HttpURLConnection] transport. It follows no redirect and refuses cleartext unless told. */
class UrlConnectionTransport(
    private val requireHttps: Boolean = true,
    private val connectTimeoutMs: Int = 15_000,
    private val readTimeoutMs: Int = 20_000,
) : HttpTransport {
    override fun execute(request: HttpRequest): HttpResponse {
        val url = URL(request.url)
        if (requireHttps && url.protocol != "https") {
            throw IOException("Refusing a non-https request")
        }
        val connection = url.openConnection() as HttpURLConnection
        try {
            connection.requestMethod = request.method
            connection.connectTimeout = connectTimeoutMs
            connection.readTimeout = readTimeoutMs
            connection.instanceFollowRedirects = false
            connection.useCaches = false
            request.headers.forEach { (name, value) -> connection.setRequestProperty(name, value) }
            if (request.body != null) {
                connection.doOutput = true
                connection.outputStream.use { it.write(request.body.toByteArray(Charsets.UTF_8)) }
            }
            val status = connection.responseCode
            val stream = if (status >= 400) connection.errorStream else connection.inputStream
            val text = stream?.use { it.readBytes().toString(Charsets.UTF_8) }.orEmpty()
            val headers = connection.headerFields
                .filterKeys { it != null }
                .mapKeys { it.key.lowercase() }
                .mapValues { it.value.last() }
            return HttpResponse(status, headers, text)
        } finally {
            connection.disconnect()
        }
    }
}
