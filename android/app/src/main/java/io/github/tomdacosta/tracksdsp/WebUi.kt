package io.github.tomdacosta.tracksdsp

import android.content.Context
import android.webkit.WebResourceResponse
import androidx.webkit.WebViewAssetLoader
import java.io.IOException

/**
 * Serves the web UI bundled in the APK (assets/web/, copied from src/tracks_dsp_controller/web/
 * at build time) at http://appassets.androidplatform.net/.
 *
 * Plain http, so that the page may call servers on the LAN over http:// (an https page could not:
 * mixed content). The servers answer CORS for any origin (server/app.py).
 */
object WebUi {
    const val ORIGIN = "http://${WebViewAssetLoader.DEFAULT_DOMAIN}"
    const val START_URL = "$ORIGIN/index.html"

    fun loader(context: Context): WebViewAssetLoader =
        WebViewAssetLoader.Builder()
            .setHttpAllowed(true)
            .addPathHandler("/", AssetHandler(context))
            .build()

    private class AssetHandler(private val context: Context) : WebViewAssetLoader.PathHandler {
        override fun handle(path: String): WebResourceResponse? {
            val file = path.ifEmpty { "index.html" }
            if (file.contains("..")) return null
            return try {
                val stream = context.assets.open("web/$file")
                WebResourceResponse(mimeType(file), null, stream)
            } catch (_: IOException) {
                // The UI navigates with #hashes only: anything else that is missing is missing.
                null
            }
        }
    }

    private fun mimeType(file: String): String = when (file.substringAfterLast('.').lowercase()) {
        "html" -> "text/html"
        "js" -> "text/javascript"
        "css" -> "text/css"
        "svg" -> "image/svg+xml"
        "png" -> "image/png"
        "json" -> "application/json"
        "webmanifest" -> "application/manifest+json"
        "woff2" -> "font/woff2"
        else -> "application/octet-stream"
    }
}
