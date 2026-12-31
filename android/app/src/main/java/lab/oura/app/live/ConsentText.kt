package lab.oura.app.live

/**
 * The consent text this build shows. [VERSION] must equal the consent text version configured for
 * the deployment (`OURA_LAB_CONSENT_VERSION`). If they differ the server answers 409 and the app
 * asks the user to update, so a changed text is never accepted by an old build.
 */
object ConsentText {
    const val VERSION = "v2"

    const val TITLE = "Before you connect Oura"
    const val INTRO = "Oura Lab draws charts from your Oura data. Please read this, then agree to continue."

    /** Heading and paragraph pairs, in reading order. */
    val SECTIONS: List<Pair<String, String>> = listOf(
        "What is read" to "Read-only access to the data types you approve on Oura's own page: daily sleep, " +
            "readiness and activity summaries, heart rate, workouts, sessions, personal profile weight, " +
            "and, for a later screen, SpO2, heart health, tags and ring configuration. Only profile weight " +
            "is kept from personal information. Age, height, biological sex and email are not stored. " +
            "Nothing is written to your ring or your Oura account.",
        "Who can see it" to "Only you, through this app. The person who runs this service could technically " +
            "read stored data in the cloud account, and does not, except for support you ask for.",
        "How long it is kept" to "Until you delete it. Disconnecting Oura stops new syncs and keeps what is " +
            "already stored.",
        "Disconnect or delete" to "You can disconnect Oura, or delete your data and your account, at any " +
            "time from Account in the app.",
        "What this is not" to "Nothing is shared, sold, used for advertising, or used to train a model. " +
            "The charts describe patterns in your data. They are not medical advice.",
    )

    const val VERSION_LINE = "Consent text $VERSION"
    const val OUTDATED = "This version of the app shows an out-of-date consent text. Update the app, then try again."
    const val RECONNECT = "Reconnect Oura so the new data types can sync. Your current charts stay until then."
}
