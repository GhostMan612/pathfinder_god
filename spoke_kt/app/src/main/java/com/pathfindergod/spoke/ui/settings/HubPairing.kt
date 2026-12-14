// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.settings

import com.pathfindergod.spoke.data.network.HubApiFactory
import com.pathfindergod.spoke.data.network.HubEndpoint
import com.pathfindergod.spoke.data.security.CredentialVault

/**
 * WO-03 (H4): what Connect in Settings saves to the vault.
 *
 * The hub prints its pin at startup ("HUB_CERT_PIN = sha256/..."); the user
 * copies it here once. Kept out of the composable so the save rules can be
 * unit tested without a device.
 */
object HubPairing {
    private val PIN_PATTERN = Regex("^sha256/[A-Za-z0-9+/]{43}=$")

    sealed interface Outcome {
        data object Saved : Outcome
        data object InvalidPin : Outcome
        data object PinRequired : Outcome
    }

    fun isValidPin(pin: String): Boolean = PIN_PATTERN.matches(pin.trim())

    /**
     * Save the hub URL, key and pin.
     *
     * - A pin that is typed must match `sha256/<43 base64 chars>=`.
     * - An https hub outside the emulator/loopback needs a pin, typed now or
     *   already saved for that same hub.
     * - The key stays bound to its hub: keeping an existing key while pairing
     *   a different hub saves the new hub without a key.
     */
    fun save(
        vault: CredentialVault,
        endpoint: String,
        editingApiKey: String,
        editingPin: String,
    ): Outcome {
        val url = HubEndpoint.normalize(endpoint)
        val pin = editingPin.trim().ifEmpty { null }
        if (pin != null && !isValidPin(pin)) return Outcome.InvalidPin
        val savedPin = vault.getCertificatePin(url)?.trim()?.ifEmpty { null }
        if (pin == null && savedPin == null && HubApiFactory.requiresVaultPin(url)) {
            return Outcome.PinRequired
        }
        val typedKey = editingApiKey.trim().ifEmpty { null }
        val keyForThisHub = vault.getApiKey(url)?.trim()?.ifEmpty { null }
        when {
            typedKey != null -> vault.setCredentials(url, typedKey, pin)
            keyForThisHub == null -> vault.setCredentials(url, null, pin)
            pin != null -> vault.setCertificatePin(pin)
        }
        return Outcome.Saved
    }
}
