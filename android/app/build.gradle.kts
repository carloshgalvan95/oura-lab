import java.net.URI
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.roborazzi)
}

val localProperties = Properties().apply {
    val file = rootProject.file("local.properties")
    if (file.isFile) file.inputStream().use { load(it) }
}

/**
 * Backend settings come from, in order: a Gradle property (`-P` or `gradle.properties`),
 * `local.properties`, then an environment variable. A blank result keeps fixture mode.
 */
fun backendSetting(name: String, default: String = ""): String {
    val raw = providers.gradleProperty(name).orNull
        ?: localProperties.getProperty(name)
        ?: providers.environmentVariable(name).orNull
    return raw?.trim().takeUnless { it.isNullOrEmpty() } ?: default
}

fun buildConfigString(value: String): String =
    "\"" + value.replace("\\", "\\\\").replace("\"", "\\\"") + "\""

fun deepLinkParts(setting: String, uri: String): Triple<String, String, String> {
    val parsed = runCatching { URI(uri) }.getOrNull()
    val scheme = parsed?.scheme
    val host = parsed?.host
    require(!scheme.isNullOrEmpty() && !host.isNullOrEmpty()) {
        "$setting must look like scheme://host/path"
    }
    return Triple(scheme, host, parsed.path.orEmpty().ifEmpty { "/" })
}

fun versionCodeSetting(): Int {
    val raw = backendSetting("OURA_LAB_VERSION_CODE", "1")
    val code = raw.toIntOrNull()
    require(code != null && code >= 1) { "OURA_LAB_VERSION_CODE must be a positive integer" }
    return code
}

val releaseSigningNames = listOf(
    "OURA_LAB_KEYSTORE_FILE",
    "OURA_LAB_KEYSTORE_PASSWORD",
    "OURA_LAB_KEY_ALIAS",
    "OURA_LAB_KEY_PASSWORD",
)
val releaseSigning = releaseSigningNames.associateWith { backendSetting(it) }
val releaseSigningMissing = releaseSigning.filterValues { it.isEmpty() }.keys
val releaseSigningRequired = backendSetting("OURA_LAB_REQUIRE_RELEASE_SIGNING") == "true"

val cognitoRedirectUri = backendSetting("OURA_LAB_COGNITO_REDIRECT_URI", "ouralab://auth/callback")
val ouraReturnUri = backendSetting("OURA_LAB_OURA_RETURN_URI", "ouralab://oauth/oura")

val copyDesignFonts = tasks.register("copyDesignFonts") {
    val fonts = rootProject.file("../design/fonts")
    val out = layout.buildDirectory.dir("generated/font-res/font")
    inputs.dir(fonts)
    outputs.dir(out)
    doLast {
        val dest = out.get().asFile
        dest.mkdirs()
        val names = mapOf(
            "Fraunces-Medium-latin.ttf" to "fraunces_medium.ttf",
            "Fraunces-SemiBold-latin.ttf" to "fraunces_semibold.ttf",
            "DMSans-Regular-latin.ttf" to "dm_sans_regular.ttf",
            "DMSans-Medium-latin.ttf" to "dm_sans_medium.ttf",
            "DMSans-SemiBold-latin.ttf" to "dm_sans_semibold.ttf",
            "DMSans-Bold-latin.ttf" to "dm_sans_bold.ttf",
            "DMSans-Italic-latin.ttf" to "dm_sans_italic.ttf",
        )
        names.forEach { (fromName, toName) ->
            fonts.resolve(fromName).copyTo(dest.resolve(toName), overwrite = true)
        }
    }
}

val copyLicense = tasks.register("copyFontLicense") {
    val fonts = rootProject.file("../design/fonts")
    val out = layout.buildDirectory.dir("generated/font-assets")
    inputs.dir(fonts)
    outputs.dir(out)
    doLast {
        val dest = out.get().asFile
        dest.mkdirs()
        fonts.listFiles().orEmpty().filter { it.extension == "txt" }.forEach { file ->
            file.copyTo(dest.resolve(file.name), overwrite = true)
        }
    }
}

android {
    namespace = "lab.oura.app"
    compileSdk {
        version = release(37) {
            minorApiLevel = 2
        }
    }

    defaultConfig {
        applicationId = "lab.oura.app"
        minSdk = libs.versions.minSdk.get().toInt()
        targetSdk = libs.versions.targetSdk.get().toInt()
        versionCode = versionCodeSetting()
        versionName = backendSetting("OURA_LAB_VERSION_NAME", "0.0.0")
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        buildConfigField("String", "OURA_LAB_API_BASE_URL", buildConfigString(backendSetting("OURA_LAB_API_BASE_URL")))
        buildConfigField("String", "OURA_LAB_COGNITO_DOMAIN", buildConfigString(backendSetting("OURA_LAB_COGNITO_DOMAIN")))
        buildConfigField("String", "OURA_LAB_COGNITO_CLIENT_ID", buildConfigString(backendSetting("OURA_LAB_COGNITO_CLIENT_ID")))
        buildConfigField("String", "OURA_LAB_COGNITO_REDIRECT_URI", buildConfigString(cognitoRedirectUri))
        buildConfigField("String", "OURA_LAB_OURA_RETURN_URI", buildConfigString(ouraReturnUri))

        val auth = deepLinkParts("OURA_LAB_COGNITO_REDIRECT_URI", cognitoRedirectUri)
        manifestPlaceholders["authScheme"] = auth.first
        manifestPlaceholders["authHost"] = auth.second
        manifestPlaceholders["authPath"] = auth.third
        val oura = deepLinkParts("OURA_LAB_OURA_RETURN_URI", ouraReturnUri)
        manifestPlaceholders["ouraScheme"] = oura.first
        manifestPlaceholders["ouraHost"] = oura.second
        manifestPlaceholders["ouraPath"] = oura.third
    }

    signingConfigs {
        if (releaseSigningMissing.isEmpty()) {
            create("release") {
                storeFile = file(releaseSigning.getValue("OURA_LAB_KEYSTORE_FILE"))
                storePassword = releaseSigning.getValue("OURA_LAB_KEYSTORE_PASSWORD")
                keyAlias = releaseSigning.getValue("OURA_LAB_KEY_ALIAS")
                keyPassword = releaseSigning.getValue("OURA_LAB_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
            signingConfigs.findByName("release")?.let { signingConfig = it }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        buildConfig = true
        compose = true
    }

    sourceSets.named("main") {
        res.srcDir(file("build/generated/font-res"))
        assets.srcDir(rootProject.file("../tests/fixtures/api"))
        assets.srcDir(file("build/generated/font-assets"))
    }

    testOptions {
        unitTests.isIncludeAndroidResources = true
    }
}

kotlin {
    jvmToolchain(21)
}

dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.foundation)
    implementation(libs.activity.compose)
    implementation(libs.core.ktx)
    implementation(libs.window)
    implementation(libs.window.size)
    implementation(libs.material3)
    implementation(libs.adaptive)
    implementation(libs.adaptive.layout)
    implementation(libs.adaptive.navigation)
    implementation(libs.serialization.json)
    implementation(libs.navigation.compose)
    implementation(libs.haze)
    implementation(libs.haze.blur)
    implementation(libs.browser)
    debugImplementation(libs.compose.ui.test.manifest)
    testImplementation(libs.junit)
    testImplementation(libs.robolectric)
    testImplementation(libs.roborazzi)
    testImplementation(libs.roborazzi.compose)
    testImplementation(libs.compose.ui.test.junit4)
}

/**
 * A release build is signed only when all four signing settings are present. With none of them
 * the release variant stays unsigned (the pull request build). A partial set, a missing file, or
 * OURA_LAB_REQUIRE_RELEASE_SIGNING=true without the settings stops the release build. Debug builds
 * never reach this task.
 */
val checkReleaseSigning = tasks.register("checkReleaseSigning") {
    val missing = releaseSigningMissing
    val required = releaseSigningRequired
    val keystore = releaseSigning.getValue("OURA_LAB_KEYSTORE_FILE").takeIf { it.isNotEmpty() }
        ?.let { file(it) }
    doFirst {
        val partial = missing.isNotEmpty() && missing.size < releaseSigningNames.size
        if (partial || (required && missing.isNotEmpty())) {
            throw GradleException(
                "Release signing is incomplete. Missing: ${missing.joinToString(", ")}",
            )
        }
        if (missing.isEmpty() && keystore?.isFile != true) {
            throw GradleException("OURA_LAB_KEYSTORE_FILE does not point to a file")
        }
    }
}

tasks.matching { it.name == "preReleaseBuild" }.configureEach {
    dependsOn(checkReleaseSigning)
}

tasks.named("preBuild").configure {
    dependsOn(copyDesignFonts, copyLicense)
}

roborazzi {
    outputDir.set(file("src/test/snapshots"))
}
