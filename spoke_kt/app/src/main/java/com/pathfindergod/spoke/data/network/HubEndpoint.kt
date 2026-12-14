// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.data.network

import java.net.URI
import java.net.URISyntaxException

/** A single, explicit hub root for Retrofit, saved settings, and WebSocket. */
object HubEndpoint {
    /** Emulator bridge to the laptop: the fallback when nothing else is set. */
    const val DEFAULT_BASE_URL = "http://10.0.2.2:8000"

    /**
     * WO-03: the hub used when Settings holds no URL. Debug builds set it at
     * start from BuildConfig.HUB_URL (PFGOD_HUB_URL in local.properties);
     * release and blank values keep [DEFAULT_BASE_URL]. A saved URL wins.
     */
    @Volatile
    var defaultBaseUrl: String = DEFAULT_BASE_URL
        private set

    /** Set [defaultBaseUrl]; blank or invalid values fall back to the emulator. */
    fun configureDefault(raw: String?) {
        val value = raw?.trim().orEmpty()
        defaultBaseUrl = if (value.isEmpty()) {
            DEFAULT_BASE_URL
        } else {
            try {
                normalizeNonBlank(value).trimEnd('/')
            } catch (_: IllegalArgumentException) {
                DEFAULT_BASE_URL
            }
        }
    }

    fun normalize(raw: String): String {
        // Preserve trailing scheme slashes until URI validation: trimming
        // "http://" first turns it into "http:" and can disguise a bad URL
        // as the valid host "http".
        val input = raw.trim()
        if (input.isEmpty()) return "${defaultBaseUrl.trimEnd('/')}/"
        return normalizeNonBlank(input)
    }

    private fun normalizeNonBlank(input: String): String {
        val candidate = if (input.contains("://")) input else "http://$input"
        val uri = try {
            URI(candidate)
        } catch (exc: URISyntaxException) {
            throw IllegalArgumentException("Invalid hub URL", exc)
        }
        val scheme = uri.scheme?.lowercase()
        require(scheme == "http" || scheme == "https") {
            "Hub URL must use http or https"
        }
        require(!uri.host.isNullOrBlank() && uri.rawUserInfo == null) {
            "Hub URL requires a host and cannot contain credentials"
        }
        require(uri.port in -1..65535 && uri.port != 0) {
            "Hub URL has an invalid port"
        }
        require(uri.rawPath.isNullOrEmpty() || uri.rawPath == "/") {
            "Hub URL must point to the server root, not a path"
        }
        require(uri.rawQuery == null && uri.rawFragment == null) {
            "Hub URL cannot contain query parameters or fragments"
        }
        return "$scheme://${uri.rawAuthority}/"
    }

    fun canonicalOrigin(raw: String): String {
        val uri = URI(normalize(raw))
        val scheme = uri.scheme.lowercase()
        val host = uri.host.lowercase()
        val port = when {
            uri.port > 0 -> uri.port
            scheme == "https" -> 443
            else -> 80
        }
        val formattedHost = if (host.contains(":") && !host.startsWith("[")) "[$host]" else host
        return "$scheme://$formattedHost:$port"
    }

    fun streamUrl(raw: String): String =
        normalize(raw).replaceFirst("http", "ws") + "stream"

    /**
     * Validate a WebSocket stream without initiating a network connection.
     * Release: wss:// or emulator-only ws://10.0.2.2 on an emulator.
     * Debug: ws:// is permitted for local LAN testing, not for production.
     */
    fun isStreamPermitted(raw: String, debugBuild: Boolean, emulator: Boolean): Boolean {
        val uri = try {
            URI(raw.trim())
        } catch (_: URISyntaxException) {
            return false
        }
        if (uri.scheme != "ws" && uri.scheme != "wss") return false
        if (uri.host.isNullOrBlank() || uri.rawUserInfo != null) return false
        if (uri.port == 0 || uri.port !in -1..65535) return false
        if (uri.rawPath != "/stream" ||
            uri.rawQuery != null || uri.rawFragment != null
        ) return false
        if (uri.scheme == "wss") return true
        if (uri.host == "10.0.2.2" && !emulator) return false
        return debugBuild || (emulator && uri.host == "10.0.2.2")
    }

    /** Return true for the emulator-only Android host bridge address. */
    fun isEmulatorOnlyAddress(raw: String): Boolean =
        URI(normalize(raw)).host == "10.0.2.2"

    /** Release network config only allows emulator cleartext at 10.0.2.2. */
    fun requiresHttpsInRelease(raw: String): Boolean {
        val uri = URI(normalize(raw))
        return uri.scheme == "http" && !isEmulatorOnlyAddress(raw)
    }
}
