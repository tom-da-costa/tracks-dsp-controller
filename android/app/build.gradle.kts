// The Android app: the web UI (built by `make web` into src/tracks_dsp_controller/web/) in a
// full-screen WebView, which asks at login which server to use. See android/README.md.

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// The version is the project's (pyproject.toml): 1.2.3 -> versionCode 10203.
val projectVersion: String = Regex("""(?m)^version = "([^"]+)"""")
    .find(rootDir.resolve("../pyproject.toml").readText())!!.groupValues[1]
val versionNumbers = projectVersion.split(".").map { it.takeWhile(Char::isDigit).toIntOrNull() ?: 0 }

// Release signing from the environment (CI secrets); without it the release build is signed with
// the debug key, which cannot update an app signed with the release key.
val keystorePath: String? = System.getenv("ANDROID_KEYSTORE_PATH")?.takeIf { it.isNotBlank() }

// The web UI, copied into the APK's assets (web/...).
val webBuild = rootDir.resolve("../src/tracks_dsp_controller/web")
val webAssets = layout.buildDirectory.dir("generated/webassets")
val checkWebUi by tasks.registering {
    val index = webBuild.resolve("index.html")
    doLast {
        if (!index.isFile) throw GradleException("The web UI is not built: run `make web` first ($index)")
    }
}
val copyWebUi by tasks.registering(Sync::class) {
    dependsOn(checkWebUi)
    from(webBuild) {
        exclude("**/*.py", "**/__pycache__/**")
    }
    into(webAssets.map { it.dir("web") })
}

android {
    namespace = "io.github.tomdacosta.tracksdsp"
    compileSdk = 35

    defaultConfig {
        applicationId = "io.github.tomdacosta.tracksdsp"
        minSdk = 26
        targetSdk = 35
        versionName = projectVersion
        versionCode = versionNumbers.getOrElse(0) { 0 } * 10000 +
            versionNumbers.getOrElse(1) { 0 } * 100 + versionNumbers.getOrElse(2) { 0 }
    }

    signingConfigs {
        if (keystorePath != null) {
            create("release") {
                storeFile = file(keystorePath)
                storePassword = System.getenv("ANDROID_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("ANDROID_KEY_ALIAS")
                keyPassword = System.getenv("ANDROID_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release") ?: signingConfigs.getByName("debug")
        }
    }

    sourceSets["main"].assets.srcDir(webAssets)

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        buildConfig = true
    }
    lint {
        abortOnError = true
        warningsAsErrors = false
    }
}

tasks.named("preBuild") { dependsOn(copyWebUi) }

dependencies {
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.webkit:webkit:1.12.1")
}
