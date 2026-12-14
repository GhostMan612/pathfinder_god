// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.data.network

import java.io.IOException

/**
 * WO-03 (H4): an https hub on the LAN has no certificate pin in the vault.
 *
 * The bundled HUB_CERT_PIN belongs to the emulator/loopback development cert
 * only. Rather than silently pinning a LAN hub to it (every request then dies
 * in the TLS handshake with a confusing error), the client refuses the call
 * before any connection is opened and Settings asks for the hub's pin.
 *
 * It is an IOException so a request made through Retrofit or a WebSocket
 * fails like any other network error instead of crashing a screen that
 * builds its API during composition.
 */
class MissingPinException(val hubUrl: String) :
    IOException("Enter the hub's certificate pin for $hubUrl")
