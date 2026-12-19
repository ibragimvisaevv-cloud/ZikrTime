plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

// Keep synchronized recitations as reproducible source packs; Android reads the unpacked chapter assets.
val recitationAssetsDir = layout.buildDirectory.dir("generated/recitation-assets")
val unpackRecitationAssets = tasks.register<Sync>("unpackRecitationAssets") {
    val packs = fileTree("recitation-packs") { include("*.zip") }
    from(packs.elements.map { files -> files.sortedBy { it.asFile.name }.map { zipTree(it.asFile) } })
    into(recitationAssetsDir)
    duplicatesStrategy = DuplicatesStrategy.FAIL
}

// Locate a city in the exact packed TSV bytes. Never duplicate calendars or count characters
// as bytes (Windows CRLF and LF checkouts are both supported). The APK still ships the full tables.
val cityRangesDir = layout.buildDirectory.dir("generated/prayer-index")
val prayerTables = fileTree("src/main/assets/prayer") { include("**/*.tsv") }
val indexPrayerTables = tasks.register("indexPrayerTables") {
    inputs.files(prayerTables).withPathSensitivity(PathSensitivity.RELATIVE)
    val output = cityRangesDir.map { it.file("prayer-ranges-v1.txt") }
    outputs.file(output)
    doLast {
        val target = output.get().asFile
        target.parentFile.mkdirs()
        target.bufferedWriter(Charsets.UTF_8).use { writer ->
            prayerTables.files.sortedBy { it.name }.forEach { file ->
                val data = file.readBytes()
                val ranges = linkedMapOf<String, IntRange>()
                var start = 0
                var tab = -1
                for (i in data.indices) {
                    if (tab == -1 && data[i] == 9.toByte()) tab = i
                    if (data[i] == 10.toByte() || i == data.lastIndex) {
                        if (tab > start) {
                            val city = String(data, start, tab - start, Charsets.UTF_8)
                            val first = ranges[city]?.first ?: start
                            ranges[city] = first..i
                        }
                        start = i + 1
                        tab = -1
                    }
                }
                check(ranges.isNotEmpty())
                for ((city, bytes) in ranges) {
                    writer.appendLine(listOf(file.name, city, bytes.first, bytes.last + 1, data.size).joinToString("\t"))
                }
            }
        }
    }
}

tasks.matching { it.name == "preBuild" }.configureEach { dependsOn(unpackRecitationAssets, indexPrayerTables) }

android {
    sourceSets.getByName("main").assets.srcDir(recitationAssetsDir)
    sourceSets.getByName("main").assets.srcDir(cityRangesDir)
    namespace = "com.zikrtime.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.zikrtime.app"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        minSdk = 26
        targetSdk = 35
        versionCode = 58
        versionName = "0.8.28"
        // Ключ Яндекс Карт (MapKit): из gradle.properties или переменной окружения YANDEX_MAPKIT_KEY
        val mapkitKey = (project.findProperty("yandexMapkitKey") as String?) ?: System.getenv("YANDEX_MAPKIT_KEY") ?: ""
        buildConfigField("String", "MAPKIT_KEY", "\"$mapkitKey\"")
    }

    signingConfigs {
        // Ключ выпуска хранится в репозитории только в зашифрованном виде (keystore/release.jks.enc).
        // GitHub расшифровывает его паролем из секрета RELEASE_KEY_PASSWORD перед сборкой.
        val releaseKey = rootProject.file("keystore/release.jks")
        val releasePass = System.getenv("RELEASE_KEY_PASSWORD").orEmpty()
        if (releaseKey.exists() && releasePass.isNotEmpty()) {
            create("zikr") {
                storeFile = releaseKey
                storePassword = releasePass
                keyAlias = "zikrtime"
                keyPassword = releasePass
            }
        }
    }

    buildTypes {
        debug {
            // + x86_64 для эмулятора в автоматической проверке
            ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a", "x86_64") }
        }
        release {
            // Карты Яндекса содержат нативные библиотеки: оставляем только процессоры реальных телефонов
            ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
            // Без ключа выпуска получаем честно неподписанный APK/AAB. Для проверки есть debug.
            signingConfig = signingConfigs.findByName("zikr")
        }
    }

    packaging {
        jniLibs.useLegacyPackaging = true
    }

    // Язык выбирается в приложении: все переводы должны быть доступны и без сети после установки AAB.
    bundle {
        language { enableSplit = false }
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
        buildConfig = true
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.12.01")
    implementation(composeBom)
    androidTestImplementation(composeBom)
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test:runner:1.6.2")

    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.activity:activity-compose:1.9.3")

    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.animation:animation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-core")
    implementation("io.coil-kt:coil-compose:2.7.0")
    // Quran audio streams and explicit offline downloads share a small Media3 player.
    implementation("androidx.media3:media3-exoplayer:1.9.4")
    implementation("androidx.media3:media3-session:1.9.4")
    implementation("androidx.media3:media3-database:1.9.4")
    // Яндекс Карты (бесплатная лайт-версия: до 1000 пользователей карты в день)
    implementation("com.yandex.android:maps.mobile:4.45.0-lite")

    debugImplementation("androidx.compose.ui:ui-tooling")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}

