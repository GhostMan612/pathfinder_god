<!-- As Above, So Below. As Within, So Without. The Future Dictates the Past and the Past is Always Present. -->
# Native Android Spoke — build, Hub connection and device checks

The old Flutter spoke (`spoke/`) was retired in Phase 22. The supported app is
`spoke_kt/` (Kotlin, Jetpack Compose). Its current **Setup → Tether** UI contains
a manual **Hub URL** field and **CONNECT** button; it does not expose a
**Find hub automatically** picker. The laptop may advertise mDNS, but the
current Settings screen does not consume that discovery feed.

## Debug installation and first connection

1. Open `spoke_kt/` in Android Studio and deploy the **debug** app to a device,
   or run `./gradlew assembleDebug` inside `spoke_kt/`.
2. Start the Python Hub on your laptop and confirm
   `http://localhost:8000/health` returns JSON with `"status":"ok"`.
3. For an emulator on the same computer, use `http://10.0.2.2:8000`.
   **10.0.2.2 does not point to your laptop from a physical phone.**
4. On a phone connected to the same private Wi-Fi or laptop hotspot, pair
   over HTTPS as described in [Pair a phone](#pair-a-phone). Allow inbound TCP
   8000 in Windows Firewall (Private profile).
5. Verify the connection status. Test `https://<current-laptop-LAN-IP>:8000/health`
   in the phone's browser if the app cannot connect.

Over plain HTTP the app sends its API key only to the emulator and loopback
(`10.0.2.2`, `localhost`, `127.0.0.1`). A hub bound to a Wi-Fi address requires
the key, so a physical phone pairs over HTTPS. Release builds allow cleartext only
to `10.0.2.2`.

## Pair a phone

1. On the laptop, generate the cert for the hub's address:
   `python hub/scripts/make_hub_cert.py --san <PFGOD_HOST address>`.
2. Start the hub with `PFGOD_TLS_ENABLED=true` and the cert paths set
   (see `hub/README.md`). The console shows `HUB_CERT_PIN = sha256/...`.
3. In the app, open **Settings**, enter `https://<PFGOD_HOST address>:8000`,
   the API key, and the logged pin under **Certificate Pin**, then **CONNECT**.
4. A wrong pin fails the TLS handshake; an https Wi-Fi hub with no pin shows
   "Enter the hub's certificate pin". Regenerating the cert changes the pin.
5. Debug builds can start pointed at your hub: add
   `PFGOD_HUB_URL=https://<PFGOD_HOST address>:8000` to `spoke_kt/local.properties`
   (git-ignored). A URL saved in Settings still wins.

Do not disable release network security to make a phone connect.

## Device smoke tests

CI compiles the `androidTest` APK, but **does not execute** instrumentation
tests on a physical device. Connect the phone with ADB authorization, bring up
a reachable Hub, and from `spoke_kt/` run:

```powershell
.\gradlew.bat connectedDebugAndroidTest --no-daemon --console=plain "-Pandroid.testInstrumentationRunnerArguments.hubBaseUrl=http://<current-laptop-LAN-IP>:8000"
```

Use a real, current laptop IP address in the command. Keep test credentials out
of logs. Save the device model, run result and Hub health response as review
evidence; a passing GitHub build or instrumentation **compilation** alone is
not a real-device PASS.

See [Windows Hub setup](setup-hub-windows.md) and
[troubleshooting](troubleshooting.md) for firewall and connectivity checks.
