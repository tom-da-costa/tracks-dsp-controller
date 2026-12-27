package io.github.tomdacosta.tracksdsp

import android.annotation.SuppressLint
import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.net.Uri
import android.net.http.SslError
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Base64
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.SslErrorHandler
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.webkit.WebViewAssetLoader

/**
 * The whole app: the bundled web UI in a full-screen WebView. The login screen of the UI asks
 * which server to use (web/src/lib/backend.ts); this activity adds what a browser cannot do:
 * - the traffic goes over Wi-Fi even when that network has no internet access (Android would
 *   otherwise send it over mobile data, and a LAN address would be unreachable);
 * - immersive full screen, screen kept on;
 * - self-signed server certificates, trusted once and pinned;
 * - saving and opening preset files through Android's file picker.
 */
class MainActivity : ComponentActivity() {
    private lateinit var webView: WebView
    private lateinit var assetLoader: WebViewAssetLoader
    private lateinit var certificates: CertificateTrust
    private lateinit var connectivity: ConnectivityManager

    // Direct mode: once the app has been left for a while, its server stops, so that the DSP
    // (one client at a time) is free for another one. The page starts it again when it is back.
    private val handler = Handler(Looper.getMainLooper())
    private var serverStopped = false
    private val stopServer = Runnable {
        if (EmbeddedServer.active) {
            serverStopped = true
            EmbeddedServer.stop()
        }
    }

    private var pendingSave: ByteArray? = null
    private var pendingChooser: ValueCallback<Array<Uri>>? = null

    private val saveDocument =
        registerForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
            val bytes = pendingSave
            pendingSave = null
            if (uri == null || bytes == null) return@registerForActivityResult
            val ok = runCatching {
                contentResolver.openOutputStream(uri)?.use { it.write(bytes) } ?: error("no stream")
            }.isSuccess
            val text = if (ok) getString(R.string.saved, uri.lastPathSegment ?: "") else getString(R.string.save_failed)
            Toast.makeText(this, text, Toast.LENGTH_LONG).show()
        }

    private val openDocument = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        pendingChooser?.onReceiveValue(uri?.let { arrayOf(it) })
        pendingChooser = null
    }

    // Send this app's traffic over Wi-Fi as long as there is one, internet access or not.
    private val wifi = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) {
            connectivity.bindProcessToNetwork(network)
        }

        override fun onLost(network: Network) {
            if (connectivity.boundNetworkForProcess == network) connectivity.bindProcessToNetwork(null)
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)
        assetLoader = WebUi.loader(this)
        certificates = CertificateTrust(this)
        connectivity = getSystemService(ConnectivityManager::class.java)
        connectivity.registerNetworkCallback(
            NetworkRequest.Builder()
                .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
                .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                .build(),
            wifi,
        )

        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        WindowCompat.setDecorFitsSystemWindows(window, false)

        webView = WebView(this).apply {
            setBackgroundColor(getColor(R.color.background))
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true // the UI keeps its choices in localStorage
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            settings.textZoom = 100 // the UI has its own sizes; a large system font breaks its layout
            addJavascriptInterface(Bridge(), "TdspAndroid")
            webViewClient = Client()
            webChromeClient = Chrome()
        }
        setContentView(webView)
        // Keep the UI out of the display cutout and of the system bars when they show.
        ViewCompat.setOnApplyWindowInsetsListener(webView) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            WindowInsetsCompat.CONSUMED
        }
        hideSystemBars()

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (webView.canGoBack()) {
                    webView.goBack()
                } else {
                    isEnabled = false
                    onBackPressedDispatcher.onBackPressed()
                }
            }
        })

        if (savedInstanceState == null) webView.loadUrl(WebUi.START_URL) else webView.restoreState(savedInstanceState)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        webView.saveState(outState)
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) hideSystemBars()
    }

    override fun onStart() {
        super.onStart()
        handler.removeCallbacks(stopServer)
        if (serverStopped) {
            serverStopped = false
            webView.reload()
        }
    }

    override fun onStop() {
        super.onStop()
        handler.postDelayed(stopServer, LEFT_MS)
    }

    override fun onDestroy() {
        handler.removeCallbacks(stopServer)
        if (isFinishing) EmbeddedServer.stop()
        runCatching { connectivity.unregisterNetworkCallback(wifi) }
        connectivity.bindProcessToNetwork(null)
        webView.destroy()
        super.onDestroy()
    }

    private fun hideSystemBars() {
        WindowInsetsControllerCompat(window, webView).apply {
            systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            hide(WindowInsetsCompat.Type.systemBars())
        }
    }

    /** `window.TdspAndroid` for the page (web/src/lib/native.ts). Called on a binder thread. */
    private inner class Bridge {
        @JavascriptInterface
        fun appVersion(): String = BuildConfig.VERSION_NAME

        @JavascriptInterface
        fun startServer() = EmbeddedServer.start(this@MainActivity)

        @JavascriptInterface
        fun serverState(): String = EmbeddedServer.json

        @JavascriptInterface
        fun stopServer() = EmbeddedServer.stop()

        @JavascriptInterface
        fun saveFile(base64: String, filename: String, @Suppress("UNUSED_PARAMETER") mimeType: String) {
            val bytes = runCatching { Base64.decode(base64, Base64.DEFAULT) }.getOrNull() ?: return
            runOnUiThread {
                pendingSave = bytes
                saveDocument.launch(filename)
            }
        }
    }

    private inner class Client : WebViewClient() {
        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? =
            assetLoader.shouldInterceptRequest(request.url)

        // The page stays the bundled UI; any other link opens in the browser.
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            if (request.url.toString().startsWith(WebUi.ORIGIN)) return false
            try {
                startActivity(Intent(Intent.ACTION_VIEW, request.url))
            } catch (_: ActivityNotFoundException) {
                // nothing to open it with
            }
            return true
        }

        override fun onReceivedSslError(view: WebView, handler: SslErrorHandler, error: SslError) {
            val server = CertificateTrust.server(error.url)
            val fingerprint = CertificateTrust.fingerprint(error.certificate)
            if (fingerprint == null) {
                handler.cancel()
                return
            }
            val status = certificates.status(server, fingerprint)
            if (status == CertificateTrust.Status.TRUSTED) {
                handler.proceed()
                return
            }
            val message = if (status == CertificateTrust.Status.CHANGED) R.string.cert_changed else R.string.cert_message
            AlertDialog.Builder(this@MainActivity)
                .setTitle(R.string.cert_title)
                .setMessage(getString(message, server, fingerprint))
                .setPositiveButton(R.string.cert_trust) { _, _ ->
                    certificates.trust(server, fingerprint)
                    handler.proceed()
                }
                .setNegativeButton(R.string.cancel) { _, _ -> handler.cancel() }
                .setOnCancelListener { handler.cancel() }
                .show()
        }
    }

    private inner class Chrome : WebChromeClient() {
        // <input type="file"> (preset import): Android's file picker.
        override fun onShowFileChooser(
            view: WebView,
            callback: ValueCallback<Array<Uri>>,
            params: FileChooserParams,
        ): Boolean {
            pendingChooser?.onReceiveValue(null)
            pendingChooser = callback
            return try {
                openDocument.launch(arrayOf("*/*")) // .prs has no MIME type
                true
            } catch (_: ActivityNotFoundException) {
                pendingChooser = null
                false
            }
        }
    }

    private companion object {
        const val LEFT_MS = 30_000L
    }
}
