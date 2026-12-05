import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
}

// La clave de The Odds API se lee de local.properties (odds.key=...), que no sale del ordenador.
val local = Properties().apply {
    val f = rootProject.file("local.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

android {
    namespace = "com.usuario.proplab"
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        applicationId = "com.usuario.proplab"
        minSdk = 26
        targetSdk = 36
        versionCode = 26
        versionName = "1.25"
        buildConfigField("String", "ODDS_KEY", "\"${local.getProperty("odds.key", "")}\"")
    }

    signingConfigs {
        // Misma firma siempre: asÃ­ cada versiÃ³n nueva se instala encima sin perder datos.
        create("propia") {
            storeFile = rootProject.file("firma/proplab.jks")
            storePassword = local.getProperty("firma.clave", "")
            keyAlias = "proplab"
            keyPassword = local.getProperty("firma.clave", "")
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            if (rootProject.file("firma/proplab.jks").exists()) signingConfig = signingConfigs.getByName("propia")
        }
        debug {
            if (rootProject.file("firma/proplab.jks").exists()) signingConfig = signingConfigs.getByName("propia")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    testOptions {
        unitTests.all { it.useJUnitPlatform() }
    }
}

dependencies {
    val compose = "1.13.0-beta02"
    implementation("androidx.compose.ui:ui:$compose")
    implementation("androidx.compose.foundation:foundation:$compose")
    implementation("androidx.compose.material3:material3:1.5.0-beta02")
    implementation("androidx.activity:activity-compose:1.13.0")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.11.0")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.11.0")
    implementation("androidx.core:core-ktx:1.18.0")
    implementation("androidx.work:work-runtime-ktx:2.12.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.12.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.11.0")
    implementation("io.coil-kt.coil3:coil-compose:3.6.3")
    implementation("io.coil-kt.coil3:coil-network-okhttp:3.6.3")
    // prueba que compara el tenis del movil con el del PC (no entra en el APK)
    testImplementation("org.junit.jupiter:junit-jupiter:6.1.3")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:6.1.3")
}
