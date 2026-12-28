package lab.oura.app.network

import java.io.IOException
import java.net.URI
import java.net.URLEncoder
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import lab.oura.app.auth.AccessTokenProvider
import lab.oura.app.snapshot.ChartBlock
import lab.oura.app.snapshot.ConsentPayload
import lab.oura.app.snapshot.StatusPayload
import lab.oura.app.snapshot.parseAck
import lab.oura.app.snapshot.parseBlock
import lab.oura.app.snapshot.parseConnect
import lab.oura.app.snapshot.parseConsent
import lab.oura.app.snapshot.parseStatus

enum class ApiError {
    /** 401 after one refresh. The session is over. */
    Unauthorized,

    /** 403. The caller has not accepted the current consent text. */
    NoConsent,

    /** 409. The consent text version the app showed is not the one in force. */
    ConsentOutdated,

    /** 404. Nothing stored yet, or the block id is not in the snapshot. */
    NotFound,

    /** Any other status, or a body that does not match the contract. */
    Server,

    /** The request did not complete. */
    Network,
}

sealed interface ApiResult<out T> {
    data class Success<T>(val value: T) : ApiResult<T>

    /** 304: the cached copy is current. */
    data object NotModified : ApiResult<Nothing>

    data class Failed(val error: ApiError, val status: Int = 0) : ApiResult<Nothing>
}

/** A 200 snapshot as received, so the cache keeps the exact body. */
class SnapshotResponse(val body: String, val etag: String?) {
    override fun toString(): String = "SnapshotResponse(etag=$etag)"
}

/**
 * Client for `api/openapi.yaml`. Every call sends `Authorization: Bearer <access token>`.
 * A 401 triggers one forced refresh and one retry. Nothing here logs a token or a body.
 */
class OuraLabApi(
    baseUrl: String,
    private val transport: HttpTransport,
    private val tokens: AccessTokenProvider,
) {
    private val base: String = baseUrl.trim().trimEnd('/')

    fun snapshot(etag: String? = null): ApiResult<SnapshotResponse> {
        val headers = if (etag.isNullOrEmpty()) emptyMap() else mapOf("If-None-Match" to etag)
        return call("GET", "/v1/snapshot/latest", headers = headers, allowNotModified = true) { response ->
            SnapshotResponse(response.body, response.headers["etag"])
        }
    }

    fun status(): ApiResult<StatusPayload> =
        call("GET", "/v1/status") { parseStatus(it.body) }

    fun consent(): ApiResult<ConsentPayload> =
        call("GET", "/v1/me/consent") { parseConsent(it.body) }

    /** Records consent for the text version this app shows. The server stores its own scopes. */
    fun recordConsent(textVersion: String): ApiResult<ConsentPayload> {
        val body = buildJsonObject { put("text_version", textVersion) }.toString()
        return call("POST", "/v1/me/consent", body = body) { parseConsent(it.body) }
    }

    /** One block, optionally over more [days]. */
    fun block(id: String, days: Int? = null): ApiResult<ChartBlock> {
        val query = if (days == null) "" else "?days=$days"
        return call("GET", "/v1/blocks/${URLEncoder.encode(id, Charsets.UTF_8)}$query") {
            parseBlock(it.body)
        }
    }

    /** Returns the absolute https URL to open so the user can authorize Oura. */
    fun connectOura(): ApiResult<String> =
        call("POST", "/v1/oura/connect") { response ->
            resolveAuthorizeUrl(parseConnect(response.body).authorizeUrl)
        }

    fun disconnect(): ApiResult<Boolean> =
        call("POST", "/v1/me/disconnect") { parseAck(it.body).done }

    fun deleteMyData(): ApiResult<Boolean> =
        call("DELETE", "/v1/me/data") { parseAck(it.body).done }

    /** The contract example is a path. The deployed handler returns an absolute URL. */
    private fun resolveAuthorizeUrl(raw: String): String {
        val resolved = if (raw.startsWith("/")) base + raw else raw
        val uri = runCatching { URI(resolved) }.getOrNull()
        if (uri == null || uri.scheme != "https" || uri.host.isNullOrEmpty()) {
            throw SerializationException("authorize_url is not an https URL")
        }
        return resolved
    }

    private fun <T> call(
        method: String,
        path: String,
        headers: Map<String, String> = emptyMap(),
        allowNotModified: Boolean = false,
        body: String? = null,
        parse: (HttpResponse) -> T,
    ): ApiResult<T> {
        return try {
            var response = send(method, path, headers, body, forceRefresh = false)
                ?: return ApiResult.Failed(ApiError.Unauthorized, 401)
            if (response.status == 401) {
                response = send(method, path, headers, body, forceRefresh = true)
                    ?: return ApiResult.Failed(ApiError.Unauthorized, 401)
            }
            when {
                response.status == 200 -> ApiResult.Success(parse(response))
                response.status == 304 && allowNotModified -> ApiResult.NotModified
                response.status == 401 -> ApiResult.Failed(ApiError.Unauthorized, 401)
                response.status == 403 -> ApiResult.Failed(ApiError.NoConsent, 403)
                response.status == 404 -> ApiResult.Failed(ApiError.NotFound, 404)
                response.status == 409 -> ApiResult.Failed(ApiError.ConsentOutdated, 409)
                else -> ApiResult.Failed(ApiError.Server, response.status)
            }
        } catch (_: IOException) {
            ApiResult.Failed(ApiError.Network)
        } catch (_: SerializationException) {
            ApiResult.Failed(ApiError.Server, 200)
        } catch (_: IllegalArgumentException) {
            ApiResult.Failed(ApiError.Server, 200)
        }
    }

    private fun send(
        method: String,
        path: String,
        extra: Map<String, String>,
        body: String?,
        forceRefresh: Boolean,
    ): HttpResponse? {
        val token = tokens.accessToken(forceRefresh) ?: return null
        val type = if (body == null) emptyMap() else mapOf("Content-Type" to "application/json")
        val headers = mapOf("Authorization" to "Bearer $token", "Accept" to "application/json") + type + extra
        return transport.execute(HttpRequest(method, base + path, headers, body))
    }
}
