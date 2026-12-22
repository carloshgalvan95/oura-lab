package lab.oura.app

/**
 * Backend settings baked in at build time. Blank values mean fixture mode.
 *
 * The values come from Gradle properties, `local.properties`, or environment variables. They
 * are never committed.
 */
data class BackendConfig(
    val apiBaseUrl: String,
    val cognitoDomain: String,
    val cognitoClientId: String,
    val cognitoRedirectUri: String,
    val ouraReturnUri: String,
) {
    /** True only when the API base URL, the Cognito domain, and the client id are all set. */
    val isLive: Boolean
        get() = apiBaseUrl.isNotBlank() && cognitoDomain.isNotBlank() && cognitoClientId.isNotBlank()

    companion object {
        fun fromBuildConfig(): BackendConfig = BackendConfig(
            apiBaseUrl = BuildConfig.OURA_LAB_API_BASE_URL,
            cognitoDomain = BuildConfig.OURA_LAB_COGNITO_DOMAIN,
            cognitoClientId = BuildConfig.OURA_LAB_COGNITO_CLIENT_ID,
            cognitoRedirectUri = BuildConfig.OURA_LAB_COGNITO_REDIRECT_URI,
            ouraReturnUri = BuildConfig.OURA_LAB_OURA_RETURN_URI,
        )
    }
}
