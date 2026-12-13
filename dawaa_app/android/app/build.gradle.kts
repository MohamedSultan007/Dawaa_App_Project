import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

val releaseProperties = Properties()
val signingDirectory = file("${System.getProperty("user.home")}/.config/dawaa")
val signingFile = signingDirectory.resolve("signing.properties")
if (signingFile.isFile) {
    signingFile.inputStream().use { releaseProperties.load(it) }
}

android {
    namespace = "com.dawaa"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        applicationId = "com.dawaa"
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    androidResources {
        noCompress += "gz"
    }

    signingConfigs {
        create("release") {
            // Missing credentials must never silently produce a debug-signed release.
            storeFile = releaseProperties.getProperty("storeFile")?.let { file(it) }
                ?: signingDirectory.resolve("release.p12")
            storeType = "PKCS12"
            storePassword = releaseProperties.getProperty("storePassword")
            keyAlias = releaseProperties.getProperty("keyAlias")
            keyPassword = storePassword
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.getByName("release")
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}
