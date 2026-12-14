// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.data.network

import com.pathfindergod.spoke.data.security.CredentialVault
import com.pathfindergod.spoke.data.security.VaultState

/**
 * Test vault holding a pin and key per hub, keyed by normalized URL, and
 * recording every write so tests can assert what Settings saved.
 */
class PinMapVault(
    pins: Map<String, String> = emptyMap(),
    keys: Map<String, String> = emptyMap(),
    var hubUrl: String? = null,
) : CredentialVault {
    val pins: MutableMap<String, String> = pins.mapKeys { HubEndpoint.normalize(it.key) }.toMutableMap()
    val keys: MutableMap<String, String> = keys.mapKeys { HubEndpoint.normalize(it.key) }.toMutableMap()
    val writes = mutableListOf<String>()

    override fun getState(): VaultState = VaultState.READY
    override fun getHubUrl(): String? = hubUrl
    override fun getApiKey(endpoint: String?): String? =
        (endpoint ?: hubUrl)?.let { keys[HubEndpoint.normalize(it)] }

    override fun setApiKey(key: String?) {
        writes += "setApiKey"
    }

    override fun getCertificatePin(endpoint: String?): String? =
        (endpoint ?: hubUrl)?.let { pins[HubEndpoint.normalize(it)] }

    override fun setCertificatePin(pin: String?) {
        writes += "setCertificatePin($pin)"
        val url = hubUrl ?: return
        if (pin == null) pins.remove(url) else pins[url] = pin
    }

    override fun setCredentials(hubUrl: String, apiKey: String?, pin: String?) {
        val url = HubEndpoint.normalize(hubUrl)
        writes += "setCredentials($url, ${apiKey != null}, $pin)"
        this.hubUrl = url
        if (apiKey == null) keys.remove(url) else keys[url] = apiKey
        if (pin != null) pins[url] = pin
    }

    override fun setChangeListener(listener: (() -> Unit)?) {}

    override fun clear() {
        pins.clear()
        keys.clear()
        hubUrl = null
    }
}
