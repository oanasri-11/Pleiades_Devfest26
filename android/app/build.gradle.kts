plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.compose.compiler)
}

android {
    namespace = "dz.pleiades.wasl"
    compileSdk = 36

    defaultConfig {
        applicationId = "dz.pleiades.wasl"
        minSdk = 24
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    // Trusted backend keys are pinned at build time (base64, from gradle.properties or -P). Empty = mesh refuses real SOS.
    defaultConfig {
        fun prop(n: String) = (project.findProperty(n) as String?) ?: ""
        buildConfigField("String", "BACKEND_BOX_PK", "\"${prop("wasl.backendBoxPk")}\"")
        buildConfigField("String", "BACKEND_SIGN_PK", "\"${prop("wasl.backendSignPk")}\"")
        buildConfigField("String", "BACKEND_URL", "\"${prop("wasl.backendUrl")}\"")
    }
}

kotlin {
    jvmToolchain(17)
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material.icons)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.lazysodium.android) { exclude(group = "net.java.dev.jna") }
    implementation("${libs.jna.android.get()}@aar")
    testImplementation(libs.junit)
    testImplementation(libs.lazysodium.java) { exclude(group = "net.java.dev.jna") }
    testImplementation("net.java.dev.jna:jna:${libs.versions.jna.get()}")
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.test.ext.junit)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.rules)
    debugImplementation(libs.androidx.compose.ui.test.manifest)
    debugImplementation(libs.androidx.compose.ui.tooling)
}
