import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
    id("com.chaquo.python")
}

val repoRoot = layout.projectDirectory.dir("../..")

// Machine-specific settings from android/local.properties, which is never committed.
val localProperties = Properties().apply {
    rootDir.resolve("local.properties").takeIf { it.isFile }?.inputStream()?.use(::load)
}

// The Google Play upload key: zettelapp.upload.storeFile, .storePassword, .keyAlias and
// .keyPassword in local.properties, or ZETTELAPP_UPLOAD_STOREFILE and the like in the
// environment (as on CI). Without a store file the release build is left unsigned.
fun uploadSetting(name: String): String? =
    localProperties.getProperty("zettelapp.upload.$name")
        ?: System.getenv("ZETTELAPP_UPLOAD_${name.uppercase()}")?.takeIf { it.isNotEmpty() }

android {
    namespace = "com.dutrairs.zettelapp"
    compileSdk = 36
    buildToolsVersion = "36.0.0"

    defaultConfig {
        applicationId = "com.dutrairs.zettelapp"
        minSdk = 26
        targetSdk = 36
        // The program's one version, from zettelapp/__init__.py: 1.5.0 is code 10500.
        val version = Regex("""__version__ = "([^"]+)"""")
            .find(repoRoot.file("zettelapp/__init__.py").asFile.readText())!!.groupValues[1]
        val (major, minor, patch) = version.split(".").map { part -> part.takeWhile(Char::isDigit).toInt() }
        versionCode = major * 10000 + minor * 100 + patch
        versionName = version

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        ndk {
            abiFilters += listOf("arm64-v8a", "x86_64")
        }
    }

    val upload = uploadSetting("storeFile")?.let { store ->
        signingConfigs.create("upload") {
            storeFile = file(store)
            storePassword = uploadSetting("storePassword")
            keyAlias = uploadSetting("keyAlias") ?: "upload"
            keyPassword = uploadSetting("keyPassword") ?: storePassword
        }
    }

    buildTypes {
        release {
            if (upload != null) signingConfig = upload
            // Leave out the code no screen uses, above all most of the icon set.
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        compose = true
    }

    sourceSets {
        getByName("main") {
            assets.srcDir(layout.buildDirectory.dir("generated/zettelAssets"))
        }
    }
}

// Bundle the repository's Python package into the APK, without the desktop interface (Qt) and
// the desktop-only integrations. It is copied into a generated directory first: pointing
// Chaquopy's srcDir at the repository root would make it a task input holding other tasks'
// outputs, which Gradle 8 rejects.
val pySrcDir = layout.buildDirectory.dir("generated/pythonSrc")
val bundlePython by tasks.registering(Sync::class) {
    from(repoRoot)
    include("zettelapp/**")
    exclude(
        "**/__pycache__/**",
        "**/*.pyc",
        "zettelapp/ui/**",
        "zettelapp/app.py",
        "zettelapp/__main__.py",
        "zettelapp/platforms/windows.py",
        "zettelapp/platforms/windows_credentials.py",
        "zettelapp/platforms/linux.py",
        "zettelapp/platforms/linux_secrets.py",
        "zettelapp/mcp_main.py",
        "zettelapp/mcp_server.py",
        "zettelapp/mcp_switch.py",
        "zettelapp/resources/icon.ico",
        "zettelapp/resources/icons/**",
    )
    into(pySrcDir)
}

// The desktop's translation catalogs, read by the Kotlin screens too: one catalog for both apps.
val zettelAssets = layout.buildDirectory.dir("generated/zettelAssets")
val bundleAssets by tasks.registering(Sync::class) {
    from(repoRoot.dir("zettelapp/resources/locales")) {
        include("*.json")
        into("locales")
    }
    into(zettelAssets)
}
tasks.named("preBuild") { dependsOn(bundleAssets) }

// Chaquopy requires the build Python to match the app's Python version. Where the default
// Python is another, say which in android/local.properties (zettelapp.buildPython=...) or with
// -Pzettelapp.buildPython=...
val buildPythonPath = (findProperty("zettelapp.buildPython") as String?)
    ?: localProperties.getProperty("zettelapp.buildPython")

chaquopy {
    defaultConfig {
        version = "3.13"
        buildPythonPath?.let { buildPython(it) }
        pip {
            // The core's dependencies that exist for Android. numpy and zstandard come from
            // Chaquopy's own index (1.26.2 and 0.23.0 are its builds for Python 3.13; zstandard
            // reads Anki's newer packages). rapidfuzz has no Android build: the
            // core falls back to its own pure-Python string distances. onnxruntime (semantic
            // search) and PySide6 (the desktop interface) stay out.
            install("numpy==1.26.2")
            install("markdown-it-py==4.3.0")
            install("PyYAML==6.0.3")
            install("genanki==0.13.1")
            install("zstandard==0.23.0")
        }
        // The starter notes, the quest and the translations are read as files.
        extractPackages("zettelapp")
    }
    sourceSets {
        getByName("main") {
            srcDir(pySrcDir)
        }
    }
}

afterEvaluate {
    tasks.matching { it.name.endsWith("PythonSources") }.configureEach {
        dependsOn(bundlePython)
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.core:core-splashscreen:1.0.1")
    implementation("androidx.activity:activity-compose:1.10.0")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.webkit:webkit:1.12.1")
    implementation("androidx.documentfile:documentfile:1.0.1")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")

    implementation(platform("androidx.compose:compose-bom:2025.08.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material3:material3-adaptive-navigation-suite")
    implementation("androidx.compose.material:material-icons-extended")
    debugImplementation("androidx.compose.ui:ui-tooling")

    testImplementation("junit:junit:4.13.2")
}
