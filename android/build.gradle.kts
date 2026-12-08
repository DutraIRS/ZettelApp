plugins {
    // The versions Euterpes' Android app ships with: AGP 8.10 supports compileSdk 36 and
    // Chaquopy 17 ships a Python runtime aligned for 16 KB memory pages (a Play requirement).
    id("com.android.application") version "8.10.1" apply false
    id("org.jetbrains.kotlin.android") version "2.1.0" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.1.0" apply false
    id("org.jetbrains.kotlin.plugin.serialization") version "2.1.0" apply false
    id("com.chaquo.python") version "17.2.0" apply false
}

tasks.register<Delete>("clean") {
    delete(rootProject.layout.buildDirectory)
}
