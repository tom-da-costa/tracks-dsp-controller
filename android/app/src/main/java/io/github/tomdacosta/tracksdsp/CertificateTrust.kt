package io.github.tomdacosta.tracksdsp

import android.content.Context
import android.net.Uri
import android.net.http.SslCertificate
import android.os.Build
import java.security.MessageDigest

/**
 * Self-signed server certificates (`--tls-self-signed`) trusted by the user, pinned per server
 * (host:port) by their SHA-256 fingerprint. A changed certificate is asked about again.
 */
class CertificateTrust(context: Context) {
    private val prefs = context.getSharedPreferences("trusted_certificates", Context.MODE_PRIVATE)

    enum class Status { TRUSTED, UNKNOWN, CHANGED }

    fun status(server: String, fingerprint: String): Status = when (prefs.getString(server, null)) {
        null -> Status.UNKNOWN
        fingerprint -> Status.TRUSTED
        else -> Status.CHANGED
    }

    fun trust(server: String, fingerprint: String) {
        prefs.edit().putString(server, fingerprint).apply()
    }

    companion object {
        /** "host:port" of a URL (the default port of its scheme when none is given). */
        fun server(url: String): String {
            val uri = Uri.parse(url)
            val port = if (uri.port != -1) uri.port else if (uri.scheme == "https") 443 else 80
            return "${uri.host}:$port"
        }

        /** SHA-256 of the certificate, as AB:CD:..., or null if it cannot be read. */
        fun fingerprint(certificate: SslCertificate): String? {
            val der = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                certificate.x509Certificate?.encoded
            } else {
                SslCertificate.saveState(certificate).getByteArray("x509-certificate")
            } ?: return null
            return MessageDigest.getInstance("SHA-256").digest(der)
                .joinToString(":") { "%02X".format(it) }
        }
    }
}
