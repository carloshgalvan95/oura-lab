plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.roborazzi)
}

val copyDesignFonts = tasks.register("copyDesignFonts") {
    val fonts = rootProject.file("../design/fonts")
    val out = layout.buildDirectory.dir("generated/font-res/font")
    inputs.dir(fonts)
    outputs.dir(out)
    doLast {
        val dest = out.get().asFile
        dest.mkdirs()
        val names = mapOf(
            "ShipporiMincho-Regular-latin.ttf" to "shippori_mincho_regular.ttf",
            "ShipporiMincho-Medium-latin.ttf" to "shippori_mincho_medium.ttf",
            "ShipporiMincho-SemiBold-latin.ttf" to "shippori_mincho_semibold.ttf",
            "SchibstedGrotesk-VF.ttf" to "schibsted_grotesk.ttf",
            "SchibstedGrotesk-Italic-VF.ttf" to "schibsted_grotesk_italic.ttf",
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
        versionCode = 1
        versionName = "0.0.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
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
    implementation(libs.serialization.json)
    implementation(libs.navigation.compose)
    implementation(libs.haze)
    implementation(libs.haze.blur)
    debugImplementation(libs.compose.ui.test.manifest)
    testImplementation(libs.junit)
    testImplementation(libs.robolectric)
    testImplementation(libs.roborazzi)
    testImplementation(libs.roborazzi.compose)
    testImplementation(libs.compose.ui.test.junit4)
}

tasks.named("preBuild").configure {
    dependsOn(copyDesignFonts, copyLicense)
}

roborazzi {
    outputDir.set(file("src/test/snapshots"))
}
