// SPDX-License-Identifier: GPL-3.0-or-later
package com.nathanaelguitar.medievalages

import android.annotation.SuppressLint
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.net.Uri
import android.os.Bundle
import android.util.Log
import android.util.TypedValue
import android.view.Gravity
import android.view.Surface
import android.view.TextureView
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.ConsoleMessage
import android.webkit.JavascriptInterface
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.widget.FrameLayout
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.webkit.WebViewAssetLoader
import androidx.webkit.WebViewClientCompat
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import com.google.android.play.core.review.ReviewManagerFactory

/**
 * Android shell for the web game in ios/WebGame (copied into assets/game at build time).
 *
 * It mirrors the iOS shell (ios/OEWebGame.m, ios/main.m): the page talks to native code through
 * window.webkit.messageHandlers.{oelog,openURL,requestReview}.postMessage, and window.OE_NATIVE_INTRO
 * tells it the app plays the intro film itself. A document-start script provides both, so the game
 * runs unchanged.
 */
class MainActivity : ComponentActivity() {

    companion object {
        private const val TAG = "MedievalAges"
        private const val ORIGIN = "https://appassets.androidplatform.net"
        private const val START_URL = "$ORIGIN/game/index.html"
        private const val PREFS = "medieval_ages"
        private const val KEY_INTRO_SEEN = "pe_intro_seen"
        private const val KEY_REVIEW_VERSION = "pe_review_prompted_version"
        private val OPEN_HOSTS = setOf("medieval-ages.pages.dev", "nathanaelguitar.github.io")

        /** The film plays once per launch, not again when the activity is rebuilt after a renderer crash. */
        private var introHandled = false

        /* window.webkit.messageHandlers shim, backed by the OEAndroid @JavascriptInterface object. */
        private const val BRIDGE_JS = """(function(){
  if(window.__oeAndroid)return;window.__oeAndroid=true;
  var A=window.OEAndroid;if(!A)return;
  var h=function(f){return{postMessage:function(m){try{f(m==null?'':String(m))}catch(e){}}}};
  var mh={oelog:h(function(s){A.log(s)}),openURL:h(function(s){A.openURL(s)}),requestReview:h(function(s){A.requestReview(s)})};
  try{if(!window.webkit)window.webkit={};window.webkit.messageHandlers=mh}catch(e){}
  window.OE_NATIVE_INTRO=true;
  /* The app is always full screen, so, as in the iOS web view, the page's Full screen button stays hidden. */
  try{['fullscreenEnabled','webkitFullscreenEnabled'].forEach(function(k){Object.defineProperty(Document.prototype,k,{configurable:true,get:function(){return false}})})}catch(e){}
  addEventListener('DOMContentLoaded',function(){try{if(A.takeIntroDone())dispatchEvent(new Event('oe-intro-done'))}catch(e){}});
})();"""

        /*
         * Hardware back. Off the board: the campaign menu and the briefing step back one screen, the
         * title screen leaves the app. On the board it does what Esc does on desktop (close the menu,
         * call off a placement, back out of a build page, deselect, close the key card); when there is
         * nothing left to close it opens the pause menu, so back never quits a running match.
         */
        private const val BACK_JS = """(function(){try{
  var $=function(i){return document.getElementById(i)},vis=function(e){return e&&e.style.display!=='none'&&getComputedStyle(e).display!=='none'};
  if(typeof started==='undefined')return 'exit';
  if(!started){
    if(vis($('campOv'))&&$('cmBack')){$('cmBack').click();return 'ok'}
    if(vis($('briefOv'))&&typeof CAMP!=='undefined'&&CAMP&&typeof campMenuGo==='function'){campMenuGo(CAMP.side);return 'ok'}
    return 'exit'}
  if(over)return 'ok';
  var esc=paused||placing||garrisonPick||groundPick||bPage||selection.length||sheepSel.length||($('keyCard')&&!$('keyCard').hidden);
  if(esc){dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true,cancelable:true}));return 'ok'}
  setPaused(true);return 'ok'
}catch(e){return 'err '+e}})()"""
    }

    private lateinit var root: FrameLayout
    private lateinit var webView: WebView
    private var intro: IntroFilm? = null
    private var resumed = false
    /** The film has ended but the page has not heard 'oe-intro-done' yet (it was still loading). */
    @Volatile private var introDonePending = false

    private val prefs by lazy { getSharedPreferences(PREFS, Context.MODE_PRIVATE) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        WindowCompat.setDecorFitsSystemWindows(window, false)
        hideSystemBars()

        root = FrameLayout(this).apply { setBackgroundColor(Color.BLACK) }
        setContentView(root)
        webView = buildWebView()
        root.addView(webView, FrameLayout.LayoutParams(MATCH, MATCH))

        /* Keep the game clear of a display cutout. The page lays its HUD out with env(safe-area-inset-*),
           which Android's WebView leaves at 0, so the native side insets the web view instead and the
           cutout area stays black, like the bezel of a phone without one. */
        ViewCompat.setOnApplyWindowInsetsListener(root) { _, insets ->
            val c = insets.getInsets(WindowInsetsCompat.Type.displayCutout())
            (webView.layoutParams as FrameLayout.LayoutParams).apply {
                if (leftMargin != c.left || topMargin != c.top || rightMargin != c.right || bottomMargin != c.bottom) {
                    setMargins(c.left, c.top, c.right, c.bottom); webView.layoutParams = this
                }
            }
            insets
        }

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() = onGameBack()
        })

        webView.loadUrl(START_URL)
        if (!introHandled) {
            introHandled = true
            /* The film shows once, ever: marked seen as soon as it starts, skipped or not. Skip is offered
               from the first frame. */
            // The intro film is gone (2026-11): the app opens straight on the game. IntroFilm is kept unused.
        }
    }

    private fun hideSystemBars() {
        WindowCompat.getInsetsController(window, window.decorView).apply {
            systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            hide(WindowInsetsCompat.Type.systemBars())
        }
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) hideSystemBars()
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun buildWebView(): WebView {
        val loader = WebViewAssetLoader.Builder()
            .addPathHandler("/", WebViewAssetLoader.AssetsPathHandler(this))   // /game/x -> assets/game/x
            .build()
        val wv = WebView(this)
        wv.setBackgroundColor(Color.BLACK)
        wv.isVerticalScrollBarEnabled = false
        wv.isHorizontalScrollBarEnabled = false
        wv.overScrollMode = View.OVER_SCROLL_NEVER
        wv.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true                 // levels, volumes and settings live in localStorage
            mediaPlaybackRequiresUserGesture = false // the iOS app sets mediaTypesRequiringUserAction = none
            textZoom = 100                           // the system font scale must not resize the HUD
            useWideViewPort = true
            loadWithOverviewMode = true
            setSupportZoom(false)
            builtInZoomControls = false
            displayZoomControls = false
            allowFileAccess = false
            allowContentAccess = false
        }
        if (BuildConfigFlags.debuggable(this)) WebView.setWebContentsDebuggingEnabled(true)
        wv.addJavascriptInterface(Bridge(), "OEAndroid")
        wv.addJavascriptInterface(CloudBridge(), "OEAndroidCloud")   // cloud save (docs/CLOUD_SAVE.md); the page uses it only when the remote flag cloud_save is on
        val docStart = WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)
        if (docStart) WebViewCompat.addDocumentStartJavaScript(wv, BRIDGE_JS, setOf(ORIGIN))

        wv.webViewClient = object : WebViewClientCompat() {
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
                /* The film is the native player's (OE_NATIVE_INTRO); the page drops its own <video> at once,
                   but preload="auto" has already asked for it. Answer 404 so the page neither buffers 21 MB
                   nor holds its load event on a video it will never show. */
                if (request.url.path == "/game/intro.mp4")
                    return WebResourceResponse("video/mp4", null, 404, "Not Found", emptyMap(), java.io.ByteArrayInputStream(ByteArray(0)))
                return loader.shouldInterceptRequest(request.url)
            }

            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val u = request.url
                if (u.scheme == "https" && u.host == "appassets.androidplatform.net") return false
                openExternal(u.toString())   // never navigate the game's web view away from the bundle
                return true
            }

            override fun onPageStarted(view: WebView, url: String?, favicon: android.graphics.Bitmap?) {
                if (!docStart) view.evaluateJavascript(BRIDGE_JS, null)   // old WebView: best effort
            }

            override fun onPageFinished(view: WebView, url: String?) {
                view.evaluateJavascript("JSON.stringify((()=>{const c=document.querySelector('canvas');return {title:document.title,canvas:!!c,width:c?.width||0,height:c?.height||0}})())") {
                    Log.i(TAG, "page loaded $it")
                }
            }

            /* Like webViewWebContentProcessDidTerminate on iOS: a renderer killed for memory comes back on
               the title screen instead of leaving a dead page. */
            override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                Log.w(TAG, "web renderer gone (crash=${detail.didCrash()}), rebuilding")
                root.removeView(view); view.destroy()
                recreate()
                return true
            }
        }
        wv.webChromeClient = object : WebChromeClient() {
            override fun onConsoleMessage(m: ConsoleMessage): Boolean {
                Log.println(
                    if (m.messageLevel() == ConsoleMessage.MessageLevel.ERROR) Log.ERROR else Log.INFO,
                    "$TAG/console", "${m.message()} (${m.sourceId()?.substringAfterLast('/')}:${m.lineNumber()})"
                )
                return true
            }
        }
        return wv
    }

    /* Dispatch now if the page's scripts have run; otherwise the bridge's DOMContentLoaded hook picks
       it up through takeIntroDone(). startTitleMusic ignores a second call, so a double is harmless. */
    private fun signalIntroDone(skipped: Boolean = false, seconds: Double = 0.0) {
        introDonePending = true
        webView.evaluateJavascript(
            "(function(){if(document.readyState==='loading'||typeof startTitleMusic!=='function')return false;" +
                "window.OE_INTRO={skip:${if (skipped) 1 else 0},t:${"%.1f".format(java.util.Locale.US, seconds)}};" +
                "dispatchEvent(new Event('oe-intro-done'));return true})()"
        ) { r -> if (r == "true") introDonePending = false }
    }

    private fun onGameBack() {
        intro?.let { if (it.canSkip) it.finish(false); return }   // skip is always offered, as on iOS
        webView.evaluateJavascript(BACK_JS) { r ->
            Log.i(TAG, "back -> $r")
            if (r == "\"exit\"") moveTaskToBack(true)
        }
    }

    /* window.webkit.messageHandlers.* land here (on a binder thread). */
    private inner class Bridge {
        @JavascriptInterface fun log(s: String) { Log.i("$TAG/page", s) }
        @JavascriptInterface fun openURL(s: String) { runOnUiThread { openExternal(s) } }
        @JavascriptInterface fun requestReview(s: String) { runOnUiThread { requestReviewOncePerVersion(s) } }
        @JavascriptInterface fun takeIntroDone(): Boolean = introDonePending.also { introDonePending = false }
    }

    /**
     * Cloud save, Android side (docs/CLOUD_SAVE.md). The page keeps ONE versioned save envelope here, as plain files under filesDir/oe_cloud/ (keys "env" and "env_prev" only).
     * Android Auto Backup includes filesDir by default (android:allowBackup="true", no rules), so Google backs the files up to the player's Drive (25 MB per app, not counted
     * against their Drive quota, end-to-end encrypted on Android 9+) and restores them on reinstall or on a new phone BEFORE the first launch; the page then offers the restore.
     * Auto Backup is a restore path, not a live sync between two phones. Calls arrive on a binder thread; the files are tiny. Writes are atomic (temp file, then rename).
     */
    private inner class CloudBridge {
        private val dir by lazy { java.io.File(filesDir, "oe_cloud").also { it.mkdirs() } }
        private fun keyOk(k: String) = k == "env" || k == "env_prev"
        private fun file(k: String) = java.io.File(dir, "$k.env")

        @JavascriptInterface fun info(): String =
            """{"ok":true,"kind":"android-backup","available":true,"reason":""}"""

        /** The stored string, or "" when there is none. */
        @JavascriptInterface fun get(key: String): String = try {
            if (!keyOk(key)) "" else file(key).takeIf { it.isFile }?.readText(Charsets.UTF_8) ?: ""
        } catch (e: Exception) { Log.w(TAG, "cloud get failed: $e"); "" }

        @JavascriptInterface fun set(key: String, value: String): String = try {
            if (!keyOk(key)) """{"ok":false,"reason":"bad-key"}"""
            else if (value.toByteArray(Charsets.UTF_8).size > 900 * 1024) """{"ok":false,"reason":"quota"}"""
            else {
                val tmp = java.io.File(dir, "$key.tmp")
                tmp.writeText(value, Charsets.UTF_8)
                if (!tmp.renameTo(file(key))) { file(key).delete(); tmp.renameTo(file(key)) }
                """{"ok":true}"""
            }
        } catch (e: Exception) { Log.w(TAG, "cloud set failed: $e"); """{"ok":false,"reason":"io"}""" }

        @JavascriptInterface fun remove(key: String): String = try {
            if (keyOk(key)) file(key).delete()
            """{"ok":true}"""
        } catch (e: Exception) { """{"ok":false,"reason":"io"}""" }
    }

    /** Only the game's own site opens, in the browser, as on iOS; anything else is refused. */
    private fun openExternal(s: String) {
        val u = runCatching { Uri.parse(s) }.getOrNull()
        val host = u?.host?.lowercase()
        // the game's own site, or its own store page (Settings > Updates > "Rate Medieval Ages"; never the in-app review API)
        val ownStore = (host == "play.google.com" && u?.path == "/store/apps/details" && u.getQueryParameter("id") == packageName) ||
            (host == "apps.apple.com" && u?.path?.contains("id6821430069") == true)
        if (u == null || u.scheme?.lowercase() != "https" || (host !in OPEN_HOSTS && !ownStore)) {
            Log.w(TAG, "refused to open $s"); return
        }
        try {
            startActivity(Intent(Intent.ACTION_VIEW, u).addCategory(Intent.CATEGORY_BROWSABLE).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (e: ActivityNotFoundException) {
            Log.w(TAG, "no app to open $s")
        }
    }

    /* The page asks from the Victory card (level 2 or later). Same guard as iOS: at most once per app
       version, only while in the foreground. Without Google Play the flow simply fails and is logged. */
    private fun requestReviewOncePerVersion(level: String) {
        val version = runCatching { packageManager.getPackageInfo(packageName, 0).versionName }.getOrNull() ?: ""
        if (prefs.getString(KEY_REVIEW_VERSION, null) == version || !resumed) return
        prefs.edit().putString(KEY_REVIEW_VERSION, version).apply()
        Log.i(TAG, "requesting review for $version (level $level)")
        val manager = ReviewManagerFactory.create(this)
        manager.requestReviewFlow().addOnCompleteListener { t ->
            if (t.isSuccessful) manager.launchReviewFlow(this, t.result)
            else Log.i(TAG, "review flow unavailable: ${t.exception?.message}")
        }
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        hideSystemBars()
        webView.onResume()
        intro?.resume()
    }

    override fun onPause() {
        resumed = false
        intro?.pause()
        webView.onPause()
        super.onPause()
    }

    override fun onDestroy() {
        intro?.release()
        if (webView.parent != null) { root.removeView(webView); webView.destroy() }
        super.onDestroy()
    }

    /**
     * The intro film, played natively over the web view as the iOS app does with AVPlayer (WebKit and
     * WebView autoplay rules can refuse a page video). Watching it through once is required; after that a
     * Skip button sits bottom right. When it ends (or fails) the page hears 'oe-intro-done' and starts
     * the title music.
     */
    private inner class IntroFilm(val canSkip: Boolean) : TextureView.SurfaceTextureListener {
        private val overlay = FrameLayout(this@MainActivity).apply { setBackgroundColor(Color.BLACK); isClickable = true }
        private val texture = TextureView(this@MainActivity)
        private var player: MediaPlayer? = null
        private var surface: Surface? = null
        private var prepared = false
        private var done = false
        private var videoW = 0
        private var videoH = 0
        private var lastPos = -1
        private var stalled = 0

        /* A decoder that never produces frames (seen on emulators) leaves MediaPlayer "playing" at 0:00
           forever with no error. If the film does not advance for 4 s while on screen, go on to the
           title as a player error would (not marked as seen). */
        private val watchdog = object : Runnable {
            override fun run() {
                if (done) return
                if (resumed) {
                    val pos = runCatching { if (prepared) player?.currentPosition ?: -1 else -1 }.getOrDefault(-1)
                    stalled = if (pos > lastPos) 0 else stalled + 1
                    lastPos = maxOf(lastPos, pos)
                    if (stalled >= (if (prepared) 4 else 8)) {
                        val dur = runCatching { if (prepared) player?.duration ?: 0 else 0 }.getOrDefault(0)
                        Log.w(TAG, "intro stalled at ${pos}ms of ${dur}ms")
                        finish(dur > 0 && pos >= dur - 1000)   // stuck on the last frame still counts as watched
                        return
                    }
                }
                root.postDelayed(this, 1000)
            }
        }

        fun show() {
            texture.surfaceTextureListener = this
            overlay.addView(texture, FrameLayout.LayoutParams(MATCH, MATCH))
            texture.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> fit() }
            if (canSkip) overlay.addView(skipButton(), FrameLayout.LayoutParams(WRAP, WRAP, Gravity.END or Gravity.BOTTOM).apply {
                setMargins(0, 0, dp(18), dp(14))
            })
            root.addView(overlay, FrameLayout.LayoutParams(MATCH, MATCH))
            root.postDelayed(watchdog, 1000)
        }

        private fun skipButton() = TextView(this@MainActivity).apply {
            val gold = Color.rgb(227, 194, 122)
            text = "SKIP  ››"
            letterSpacing = 0.16f
            setTextColor(gold)
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
            typeface = android.graphics.Typeface.create(android.graphics.Typeface.SERIF, android.graphics.Typeface.BOLD)
            setPadding(dp(20), dp(9), dp(18), dp(9))
            background = android.graphics.drawable.GradientDrawable().apply {
                cornerRadius = dp(19).toFloat(); setColor(Color.argb(128, 0, 0, 0))
                setStroke(dp(1), Color.argb(140, 227, 194, 122))
            }
            setOnClickListener { finish(false) }
        }

        override fun onSurfaceTextureAvailable(st: SurfaceTexture, w: Int, h: Int) {
            surface = Surface(st)
            try {
                val mp = MediaPlayer()
                player = mp
                mp.setAudioAttributes(AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build())
                assets.openFd("game/intro.mp4").use { mp.setDataSource(it.fileDescriptor, it.startOffset, it.length) }
                mp.setSurface(surface)
                mp.setOnVideoSizeChangedListener { _, vw, vh -> videoW = vw; videoH = vh; fit() }
                mp.setOnPreparedListener { prepared = true; if (resumed) it.start() }
                mp.setOnCompletionListener { finish(true) }
                mp.setOnErrorListener { _, what, extra -> Log.w(TAG, "intro error $what/$extra"); finish(false); true }
                mp.prepareAsync()
            } catch (e: Exception) {
                Log.w(TAG, "intro unavailable: $e"); finish(false)
            }
        }

        /** Aspect-fit the film inside the overlay. */
        private fun fit() {
            val vw = texture.width.toFloat(); val vh = texture.height.toFloat()
            if (videoW == 0 || videoH == 0 || vw == 0f || vh == 0f) return
            val s = minOf(vw / videoW, vh / videoH)
            val sx = videoW * s / vw; val sy = videoH * s / vh
            texture.setTransform(Matrix().apply { setScale(sx, sy, vw / 2, vh / 2) })
        }

        override fun onSurfaceTextureSizeChanged(st: SurfaceTexture, w: Int, h: Int) = fit()
        override fun onSurfaceTextureDestroyed(st: SurfaceTexture): Boolean = true
        override fun onSurfaceTextureUpdated(st: SurfaceTexture) {}

        fun pause() { player?.let { if (prepared && it.isPlaying) it.pause() } }
        fun resume() { stalled = 0; player?.let { if (prepared && !done && !it.isPlaying) it.start() } }

        fun finish(watched: Boolean) {
            if (done) return
            done = true
            root.removeCallbacks(watchdog)
            Log.i(TAG, "intro finished watched=$watched")
            runCatching { player?.pause() }
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)   // iOS: idleTimerDisabled after the film
            signalIntroDone(!watched, (runCatching { player?.currentPosition ?: 0 }.getOrDefault(0)) / 1000.0)
            intro = null
            overlay.animate().alpha(0f).setDuration(800).withEndAction {
                root.removeView(overlay); release()
            }.start()
        }

        fun release() {
            runCatching { player?.release() }
            player = null
            surface?.release(); surface = null
        }
    }

    private fun dp(v: Int) = (v * resources.displayMetrics.density + 0.5f).toInt()
}

private const val MATCH = ViewGroup.LayoutParams.MATCH_PARENT
private const val WRAP = ViewGroup.LayoutParams.WRAP_CONTENT

private object BuildConfigFlags {
    fun debuggable(c: Context) = (c.applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0
}
