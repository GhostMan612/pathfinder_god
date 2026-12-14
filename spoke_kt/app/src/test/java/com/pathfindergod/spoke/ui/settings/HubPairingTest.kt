// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.settings

import com.pathfindergod.spoke.data.network.HubApiFactory
import com.pathfindergod.spoke.data.network.PinMapVault
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** WO-03 (H4): Connect in Settings saves the pin the hub printed. */
class HubPairingTest {
    @After
    fun tearDown() {
        HubApiFactory.resetForTest()
    }

    @Test
    fun savingAPinPassesItToTheVault() {
        val vault = PinMapVault()
        val outcome = HubPairing.save(vault, LAN_HUB, editingApiKey = "pfg_test_key", editingPin = PIN)

        assertEquals(HubPairing.Outcome.Saved, outcome)
        assertEquals(listOf("setCredentials($LAN_HUB_NORMALIZED, true, $PIN)"), vault.writes)
        assertEquals(PIN, vault.getCertificatePin(LAN_HUB))
    }

    @Test
    fun keptKeyAndNewPinOnTheSameHubUpdatesOnlyThePin() {
        val vault = PinMapVault(keys = mapOf(LAN_HUB to "pfg_test_key"), hubUrl = LAN_HUB_NORMALIZED)
        val outcome = HubPairing.save(vault, LAN_HUB, editingApiKey = "", editingPin = PIN)

        assertEquals(HubPairing.Outcome.Saved, outcome)
        assertEquals(listOf("setCertificatePin($PIN)"), vault.writes)
    }

    @Test
    fun malformedPinIsRejectedAndNothingIsSaved() {
        val vault = PinMapVault()
        listOf("sha256/short=", "sha1/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=", "AAAA").forEach { bad ->
            assertEquals(HubPairing.Outcome.InvalidPin, HubPairing.save(vault, LAN_HUB, "", bad))
        }
        assertTrue(vault.writes.isEmpty())
    }

    @Test
    fun lanHttpsHubWithoutAnyPinAsksForOne() {
        val vault = PinMapVault()
        assertEquals(HubPairing.Outcome.PinRequired, HubPairing.save(vault, LAN_HUB, "pfg_test_key", ""))
        assertTrue(vault.writes.isEmpty())
    }

    @Test
    fun savedPinForThisHubIsKeptWhenTheFieldIsBlank() {
        val vault = PinMapVault(pins = mapOf(LAN_HUB to PIN))
        assertEquals(HubPairing.Outcome.Saved, HubPairing.save(vault, LAN_HUB, "pfg_test_key", ""))
        assertEquals(PIN, vault.getCertificatePin(LAN_HUB))
    }

    @Test
    fun emulatorHubNeedsNoPin() {
        val vault = PinMapVault()
        assertEquals(HubPairing.Outcome.Saved, HubPairing.save(vault, "http://10.0.2.2:8000", "", ""))
    }

    @Test
    fun pinFormatCheck() {
        assertTrue(HubPairing.isValidPin(PIN))
        assertTrue(HubPairing.isValidPin(" $PIN "))
        assertFalse(HubPairing.isValidPin("sha256/AAAA"))
    }

    private companion object {
        const val LAN_HUB = "https://192.168.1.5:8000"
        const val LAN_HUB_NORMALIZED = "https://192.168.1.5:8000/"
        const val PIN = "sha256/TCE3TU8VNTncT1r68SgIrCJm9lQhZYzxvb49tbofuHc="
    }
}
