package lab.oura.app.network

import java.io.IOException

/** Scripted transport. Responses are consumed per call, and every request is recorded. */
class FakeTransport(private val handler: (HttpRequest) -> HttpResponse) : HttpTransport {
    val requests = mutableListOf<HttpRequest>()

    override fun execute(request: HttpRequest): HttpResponse {
        requests += request
        return handler(request)
    }

    companion object {
        fun reply(status: Int, body: String = "", headers: Map<String, String> = emptyMap()) =
            HttpResponse(status, headers.mapKeys { it.key.lowercase() }, body)

        fun queue(vararg responses: Any): FakeTransport {
            val remaining = responses.toMutableList()
            return FakeTransport {
                when (val next = remaining.removeFirst()) {
                    is HttpResponse -> next
                    is IOException -> throw next
                    else -> error("unsupported script entry")
                }
            }
        }
    }
}
