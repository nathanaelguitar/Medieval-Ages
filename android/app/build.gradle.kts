import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

/* The upload key lives outside the repo; keep it that way. Absent on a machine without it, so
   debug builds and unit work still run there and only `bundleRelease` needs the file. */
val keystoreProps = Properties().apply {
    val f = File(System.getenv("MEDIEVAL_KEYSTORE_PROPS")
        ?: "${System.getProperty("user.home")}/.config/medieval-ages/keystore.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

android {
    namespace = "com.nathanaelguitar.medievalages"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.nathanaelguitar.medievalages"
        minSdk = 26
        targetSdk = 36
        versionCode = 10100
        versionName = "1.1"
    }

    /* Registered unconditionally so a release build without the keystore fails with
       "Keystore file not set for signing config release" instead of silently falling back to the
       debug key. Play rejects debug-signed bundles, and a debug-signed upload is easy to miss. */
    signingConfigs {
        create("release") {
            if (keystoreProps.getProperty("storeFile") != null) {
                storeFile = File(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        debug { isMinifyEnabled = false }
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("release")
        }
    }

    /* Fail with a readable message rather than a NullPointerException from signReleaseBundle. */
    gradle.taskGraph.whenReady {
        val buildingRelease = allTasks.any {
            it.name.startsWith("bundleRelease") || it.name.startsWith("assembleRelease") ||
                it.name.startsWith("packageRelease") || it.name.startsWith("signRelease")
        }
        if (buildingRelease && keystoreProps.getProperty("storeFile") == null) {
            throw GradleException(
                "Release signing is not configured, so this build would be debug-signed and Play " +
                    "would reject it. Create ~/.config/medieval-ages/keystore.properties (or point " +
                    "MEDIEVAL_KEYSTORE_PROPS at one) containing storeFile, storePassword, keyAlias " +
                    "and keyPassword."
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }

    // The intro film is opened with AssetManager.openFd, which needs it stored uncompressed.
    androidResources { noCompress += listOf("mp4", "m4a") }
}

/* One game source: the web build in ios/WebGame is copied into the APK's assets under game/ at
   build time, never forked into this directory. */
abstract class SyncGameAssets : DefaultTask() {
    @get:InputDirectory @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val gameDir: DirectoryProperty
    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty
    @get:Inject
    abstract val fs: FileSystemOperations

    @TaskAction
    fun run() {
        fs.sync {
            from(gameDir)
            into(outputDir.dir("game"))
            exclude("**/.DS_Store")
        }
    }
}

val syncGame = tasks.register<SyncGameAssets>("syncGameAssets") {
    gameDir.set(rootProject.layout.projectDirectory.dir("../ios/WebGame"))
}

androidComponents {
    onVariants { variant ->
        variant.sources.assets?.addGeneratedSourceDirectory(syncGame, SyncGameAssets::outputDir)
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.webkit:webkit:1.12.1")
    implementation("com.google.android.play:review-ktx:2.0.2")
}
