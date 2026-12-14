// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.data.network

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import okhttp3.Request
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNotSame
import org.junit.Assert.assertSame
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class HubApiFactoryTest {
    @After
    fun tearDown() {
        HubApiFactory.shutdown()
        HubApiFactory.resetForTest()
        HubEndpoint.configureDefault(null)
    }

    @Test
    fun bareLanIpIsNormalizedAndRetrofitBuildsWithoutNetwork() {
        assertEquals("http://192.168.1.5:8000/", HubEndpoint.normalize(" 192.168.1.5:8000 "))
        assertNotNull(HubApiFactory.get("192.168.1.5:8000"))
    }

    @Test
    fun secureEndpointAndDefaultArePreserved() {
        assertEquals("https://example.com:8000/", HubEndpoint.normalize("https://example.com:8000/"))
        assertEquals("http://10.0.2.2:8000/", HubEndpoint.normalize(" "))
        assertNotNull(HubApiFactory.get("   "))
        assertEquals("wss://example.com:8000/stream", HubEndpoint.streamUrl("https://example.com:8000"))
        assertEquals("ws://10.0.2.2:8000/stream", HubEndpoint.streamUrl(""))
    }

    @Test
    fun malformedOrUnsafeUrlsAreRejectedBeforeConnecting() {
        val invalid = listOf(
            "ftp://example.com", "http://", "http://user:secret@example.com",
            "http://example.com/subpath", "https://example.com/?token=secret",
            "https://example.com/#fragment", "http://example.com:0",
        )
        invalid.forEach { value ->
            assertThrows(IllegalArgumentException::class.java) {
                HubApiFactory.get(value)
            }
        }
    }

    @Test
    fun stickyWebSocketReconnectUsesSameReleaseTransportGate() {
        assertTrue(
            HubEndpoint.isStreamPermitted("wss://hub.example.test/stream", false, false)
        )
        assertFalse(
            HubEndpoint.isStreamPermitted("ws://192.168.1.7:8000/stream", false, false)
        )
        assertTrue(
            HubEndpoint.isStreamPermitted("ws://192.168.1.7:8000/stream", true, false)
        )
        assertTrue(
            HubEndpoint.isStreamPermitted("ws://10.0.2.2:8000/stream", false, true)
        )
        assertFalse(
            HubEndpoint.isStreamPermitted("ws://10.0.2.2:8000/stream", true, false)
        )
        assertFalse(
            HubEndpoint.isStreamPermitted("ws://hub.example.test/other", true, false)
        )
        assertFalse(
            HubEndpoint.isStreamPermitted("wss://user:secret@hub.example.test/stream", false, false)
        )
        assertFalse(
            HubEndpoint.isStreamPermitted("wss://hub.example.test/stream?token=secret", false, false)
        )
        assertFalse(
            HubEndpoint.isStreamPermitted("http://hub.example.test/stream", true, false)
        )
    }

    @Test
    fun getReturnsApiBackedByPinnedClient() {
        // The bundled pin is for the emulator/loopback dev cert only (WO-03).
        val api = HubApiFactory.get("https://localhost:8000")
        assertNotNull(api)
        val okHttpClient = HubApiFactory.okHttpClient
        assertNotNull(okHttpClient)
        val pinner = okHttpClient.certificatePinner
        assertNotNull(pinner)
        val pins = pinner.pins
        assertTrue("Certificate pinner must contain pins", pins.isNotEmpty())
        assertTrue(
            "Certificate pinner must contain HUB_CERT_PIN",
            pins.any { it.toString().contains(HubTlsClient.HUB_CERT_PIN) },
        )
    }

    @Test
    fun productionCleartextPolicyMatchesBundledNetworkConfig() {
        assertTrue(HubEndpoint.requiresHttpsInRelease("192.168.1.5:8000"))
        assertFalse(HubEndpoint.requiresHttpsInRelease("https://example.com:443"))
        assertFalse(HubEndpoint.requiresHttpsInRelease("http://10.0.2.2:8000"))
        assertTrue(HubEndpoint.isEmulatorOnlyAddress("10.0.2.2:8000"))
        assertFalse(HubEndpoint.isEmulatorOnlyAddress("10.0.2.20:8000"))
        assertFalse(HubEndpoint.isEmulatorOnlyAddress("http://192.168.1.7:8000"))
    }

    // ---- WO-03: one client per (hub, pin) -------------------------------

    @Test
    fun eachHubGetsItsOwnVaultPin() {
        val vault = PinMapVault(pins = mapOf(URL_1 to PIN_A, URL_2 to PIN_B))
        HubApiFactory.init(vault)

        HubApiFactory.get(URL_1)
        assertEquals(PIN_A, HubApiFactory.currentPinForTest())
        HubApiFactory.get(URL_2)
        assertEquals(PIN_B, HubApiFactory.currentPinForTest())
    }

    @Test
    fun newPinForTheSameHubRebuildsTheClient() {
        val vault = PinMapVault(pins = mapOf(URL_1 to PIN_A), hubUrl = URL_1)
        HubApiFactory.init(vault)

        val firstApi = HubApiFactory.get(URL_1)
        val firstClient = HubApiFactory.okHttpClient
        assertSame(firstApi, HubApiFactory.get(URL_1))

        vault.pins[HubEndpoint.normalize(URL_1)] = PIN_B
        val secondApi = HubApiFactory.get(URL_1)

        assertNotSame(firstApi, secondApi)
        assertNotSame(firstClient, HubApiFactory.okHttpClient)
        assertEquals(PIN_B, HubApiFactory.currentPinForTest())
        assertTrue(HubApiFactory.okHttpClient.certificatePinner.pins.any { it.toString().contains(PIN_B) })
    }

    @Test
    fun lanHttpsHubWithoutAPinIsRefusedBeforeConnecting() {
        val vault = PinMapVault(hubUrl = URL_1)
        HubApiFactory.init(vault)

        assertThrows(MissingPinException::class.java) { HubApiFactory.pinFor(URL_1) }
        assertTrue(HubApiFactory.requiresVaultPin(URL_1))

        // Building the API does not crash a screen; the call fails instead,
        // before any socket opens, so the key never leaves the phone.
        assertNotNull(HubApiFactory.get(URL_1))
        val request = Request.Builder().url("${HubEndpoint.normalize(URL_1)}health").build()
        assertThrows(MissingPinException::class.java) {
            HubApiFactory.okHttpClient.newCall(request).execute().use { }
        }
    }

    @Test
    fun bundledPinOnlyCoversEmulatorLoopbackAndPlainHttp() {
        HubApiFactory.init(PinMapVault())
        assertEquals(HubTlsClient.HUB_CERT_PIN, HubApiFactory.pinFor("https://10.0.2.2:8000"))
        assertEquals(HubTlsClient.HUB_CERT_PIN, HubApiFactory.pinFor("https://127.0.0.1:8000"))
        assertEquals(HubTlsClient.HUB_CERT_PIN, HubApiFactory.pinFor("192.168.1.5:8000"))
        assertFalse(HubApiFactory.requiresVaultPin("http://192.168.1.5:8000"))
        assertTrue(HubApiFactory.requiresVaultPin("https://hub.example.test:8000"))
    }

    // ---- WO-03: build-time default hub ----------------------------------

    @Test
    fun configuredDefaultHubIsUsedForABlankUrl() {
        HubEndpoint.configureDefault("https://192.168.1.5:8000")
        assertEquals("https://192.168.1.5:8000/", HubEndpoint.normalize(" "))

        HubEndpoint.configureDefault("")
        assertEquals("http://10.0.2.2:8000/", HubEndpoint.normalize(" "))

        HubEndpoint.configureDefault("ftp://not-a-hub")
        assertEquals("http://10.0.2.2:8000/", HubEndpoint.normalize(""))
    }

    private companion object {
        // Synthetic LAN addresses (AGENTS.md: synthetic data only).
        const val URL_1 = "https://192.168.1.5:8000"
        const val URL_2 = "https://192.168.1.6:8000"
        const val PIN_A = "sha256/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
        // Canonical base64: OkHttp decodes a pin and re-encodes it, so a
        // string whose padding bits are set (like 43 Bs) reads back differently.
        const val PIN_B = "sha256/BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBA="
    }
}
