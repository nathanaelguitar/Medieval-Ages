plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.nathanaelguitar.medievalages"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.nathanaelguitar.medievalages"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
    }

    buildTypes {
        // Debug-signed only for now; no release signing config lives in the repo.
        debug { isMinifyEnabled = false }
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
