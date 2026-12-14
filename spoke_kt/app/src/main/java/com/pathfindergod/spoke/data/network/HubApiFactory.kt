// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.data.network

import com.pathfindergod.spoke.data.security.CredentialVault
import com.pathfindergod.spoke.data.security.SpokeCredentialVault
import java.net.URI
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

/**
 * Builds the Retrofit API and the pinned OkHttp client for the active hub.
 *
 * WO-03 (M9): the client used to be built once with whichever pin it saw
 * first, so pairing a second hub, or entering a new pin, kept the old pin.
 * The client is now cached per (normalized hub URL, resolved pin) and is
 * rebuilt, with the old one evicted, whenever either changes.
 */
object HubApiFactory {
    private val json = Json { ignoreUnknownKeys = true }

    /** Hosts where the bundled development pin is allowed. */
    private val DEV_PIN_HOSTS = setOf("10.0.2.2", "localhost", "127.0.0.1")

    private data class ClientKey(val baseUrl: String?, val pin: String?)

    @Volatile
    private var client: OkHttpClient? = null

    @Volatile
    private var clientKey: ClientKey? = null

    @Volatile
    private var vault: CredentialVault? = null

    @Volatile
    private var cached: Pair<ClientKey, HubApi>? = null

    fun init(credentialVault: CredentialVault) {
        synchronized(this) {
            vault = credentialVault
            evictLocked()
        }
    }

    fun refreshClient() {
        synchronized(this) { evictLocked() }
    }

    fun get(baseUrl: String): HubApi {
        val url = normalize(baseUrl)
        val key = keyFor(url)
        cached?.let { (k, api) -> if (k == key) return api }
        return synchronized(this) {
            cached?.let { (k, api) -> if (k == key) return api }
            build(url, key).also { cached = key to it }
        }
    }

    fun shutdown() {
        synchronized(this) {
            cached = null
            client?.let { http ->
                http.dispatcher.cancelAll()
                http.connectionPool.evictAll()
                http.dispatcher.executorService.shutdown()
                http.cache?.close()
            }
            client = null
            clientKey = null
        }
    }

    /** Client for the hub saved in the vault; used by the WebSocket stream. */
    val okHttpClient: OkHttpClient
        get() {
            val url = activeVault()?.getHubUrl()?.let {
                try {
                    normalize(it)
                } catch (_: IllegalArgumentException) {
                    null
                }
            }
            return clientFor(keyFor(url))
        }

    /**
     * The pin the client will enforce for [baseUrl].
     *
     * Vault pin for that hub first. Without one, the bundled HUB_CERT_PIN is
     * used only for the emulator/loopback hosts, and for plain http where no
     * TLS handshake happens. An https hub anywhere else needs its own pin.
     *
     * @throws MissingPinException for an https LAN hub with no saved pin.
     */
    fun pinFor(baseUrl: String): String {
        val url = normalize(baseUrl)
        return keyFor(url).pin ?: throw MissingPinException(url)
    }

    /** True when Connect in Settings must have a pin before saving [baseUrl]. */
    fun requiresVaultPin(baseUrl: String): Boolean {
        val uri = URI(normalize(baseUrl))
        return uri.scheme == "https" && (uri.host ?: "").lowercase() !in DEV_PIN_HOSTS
    }

    internal fun currentPinForTest(): String? = clientKey?.pin

    /** Forget the injected vault so one test's vault cannot leak into the next. */
    internal fun resetForTest() {
        synchronized(this) {
            vault = null
            evictLocked()
        }
    }

    private fun keyFor(url: String?): ClientKey {
        val saved = url?.let { activeVault()?.getCertificatePin(it) }?.trim()?.takeIf { it.isNotEmpty() }
        val pin = when {
            saved != null -> saved
            url == null || !requiresVaultPin(url) -> HubTlsClient.HUB_CERT_PIN
            else -> null
        }
        return ClientKey(url, pin)
    }

    private fun activeVault(): CredentialVault? = vault ?: SpokeCredentialVault.instanceOrNull()

    private fun build(url: String, key: ClientKey): HubApi =
        Retrofit.Builder()
            .baseUrl(url)
            .client(clientFor(key))
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(HubApi::class.java)

    private fun clientFor(key: ClientKey): OkHttpClient {
        client?.let { http -> if (clientKey == key) return http }
        return synchronized(this) {
            client?.let { http -> if (clientKey == key) return@synchronized http }
            evictLocked()
            val interceptors = mutableListOf<Interceptor>()
            if (key.pin == null) {
                // No connection, no key: fail the call before it leaves the phone.
                val hubUrl = key.baseUrl ?: ""
                interceptors.add(Interceptor { throw MissingPinException(hubUrl) })
            }
            activeVault()?.let { interceptors.add(ApiKeyInterceptor(it)) }
            HubTlsClient.createOkHttpClient(
                pin = key.pin ?: HubTlsClient.HUB_CERT_PIN,
                interceptors = interceptors,
            ).also {
                client = it
                clientKey = key
            }
        }
    }

    private fun evictLocked() {
        cached = null
        client?.let { http ->
            http.dispatcher.cancelAll()
            http.connectionPool.evictAll()
        }
        client = null
        clientKey = null
    }

    private fun normalize(baseUrl: String): String = HubEndpoint.normalize(baseUrl)
}
