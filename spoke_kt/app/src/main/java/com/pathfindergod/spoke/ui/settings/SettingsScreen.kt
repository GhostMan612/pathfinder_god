// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.settings

import android.content.Context
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.os.Build
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.pathfindergod.spoke.R
import com.pathfindergod.spoke.data.local.AppPreferences
import com.pathfindergod.spoke.data.network.HubApiFactory
import com.pathfindergod.spoke.data.network.HubEndpoint
import com.pathfindergod.spoke.data.security.SpokeCredentialVault
import com.pathfindergod.spoke.data.security.VaultState
import com.pathfindergod.spoke.service.AudioService
import com.pathfindergod.spoke.service.HubConnectionStatus
import com.pathfindergod.spoke.service.HubForegroundService
import com.pathfindergod.spoke.ui.designsystem.Dimens
import com.pathfindergod.spoke.ui.designsystem.GodCard
import com.pathfindergod.spoke.ui.designsystem.GodChip
import com.pathfindergod.spoke.ui.designsystem.GodLiveRegion
import com.pathfindergod.spoke.ui.designsystem.GodPrimaryButton
import com.pathfindergod.spoke.ui.designsystem.GodSectionHeader
import com.pathfindergod.spoke.ui.designsystem.GodTags
import com.pathfindergod.spoke.ui.designsystem.GodTextField
import com.pathfindergod.spoke.ui.designsystem.Spacing
import com.pathfindergod.spoke.ui.theme.CritRed
import com.pathfindergod.spoke.ui.theme.GoldAccent
import com.pathfindergod.spoke.ui.theme.StatusGreen
import com.pathfindergod.spoke.ui.theme.TextPrimary
import com.pathfindergod.spoke.ui.theme.TextSecondary

@Composable
fun SettingsScreen(onOpenCredits: () -> Unit) {
    val context = LocalContext.current
    val prefs = remember { AppPreferences(context) }
    val audio = remember { AudioService.get(context) }
    val vault = remember { SpokeCredentialVault.get(context) }
    var url by rememberSaveable { mutableStateOf(prefs.baseUrl()) }
    var editingApiKey by remember { mutableStateOf("") }
    var editingPin by remember { mutableStateOf("") }
    var showKeyInput by remember { mutableStateOf(false) }
    var vaultVersion by remember { mutableIntStateOf(0) }
    var hubUrlError by rememberSaveable { mutableStateOf<Int?>(null) }
    var music by rememberSaveable { mutableStateOf(prefs.musicEnabled()) }
    var sfx by rememberSaveable { mutableStateOf(prefs.sfxEnabled()) }
    var haptics by rememberSaveable { mutableStateOf(prefs.hapticsEnabled()) }
    var track by rememberSaveable { mutableStateOf(prefs.bgmTrack()) }
    var pit by rememberSaveable { mutableStateOf(prefs.pitEnabled()) }
    val status by HubForegroundService.status.collectAsStateWithLifecycle()

    val vaultState = remember(vaultVersion) { vault.getState() }
    val currentKey = remember(vaultVersion, url) { vault.getApiKey(url) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(Dimens.cardPadding)
            .verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(Dimens.cardPaddingTight),
    ) {
        GodSectionHeader(
            text = stringResource(R.string.settings_title),
            prominent = true,
        )
        GodSectionHeader(text = stringResource(R.string.settings_section_tether))

        if (vaultState == VaultState.CORRUPT) {
            GodCard(
                title = {
                    Text(
                        text = stringResource(R.string.settings_vault_corrupt_title),
                        style = MaterialTheme.typography.titleMedium,
                        color = CritRed,
                    )
                },
                borderColor = CritRed,
            ) {
                Text(
                    text = stringResource(R.string.settings_vault_corrupt_message),
                    style = MaterialTheme.typography.bodySmall,
                    color = TextSecondary,
                    modifier = Modifier.padding(top = Spacing.xs),
                )
                GodPrimaryButton(
                    text = stringResource(R.string.settings_vault_reset),
                    onClick = {
                        try {
                            vault.clear()
                            prefs.clearSelectedCampaignId()
                            editingApiKey = ""
                            showKeyInput = false
                            vaultVersion++
                        } catch (_: Exception) {
                            hubUrlError = R.string.settings_vault_storage_error
                        }
                    },
                    testTag = GodTags.SETTINGS_VAULT_RESET,
                    modifier = Modifier.padding(top = Spacing.sm),
                )
            }
        }

        GodCard(
            title = {
                Text(
                    text = stringResource(R.string.settings_hub_url),
                    style = MaterialTheme.typography.titleMedium,
                    color = GoldAccent,
                )
            },
        ) {
            GodTextField(
                value = url,
                onValueChange = {
                    url = it
                    hubUrlError = null
                },
                placeholder = HubEndpoint.defaultBaseUrl,
                modifier = Modifier.fillMaxWidth().padding(top = Spacing.sm),
            )
            Text(
                text = stringResource(R.string.settings_hub_transport_notice),
                style = MaterialTheme.typography.bodySmall,
                color = TextSecondary,
                modifier = Modifier.padding(top = Spacing.xs),
            )
            Text(
                text = stringResource(R.string.settings_hub_api_key),
                style = MaterialTheme.typography.titleMedium,
                color = GoldAccent,
                modifier = Modifier.padding(top = Spacing.md),
            )

            if (currentKey != null && !showKeyInput) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = Spacing.xs),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    GodChip(
                        label = stringResource(R.string.settings_hub_key_active),
                        onClick = {},
                        selected = true,
                        borderColor = StatusGreen,
                    )
                    Text(
                        text = "••••••••••••",
                        style = MaterialTheme.typography.bodyMedium,
                        color = TextSecondary,
                    )
                }
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = Spacing.sm),
                    horizontalArrangement = Arrangement.spacedBy(Spacing.sm),
                ) {
                    GodPrimaryButton(
                        text = stringResource(R.string.settings_hub_replace_key),
                        onClick = {
                            showKeyInput = true
                            editingApiKey = ""
                        },
                        testTag = GodTags.SETTINGS_REPLACE_KEY,
                        modifier = Modifier.weight(1f),
                    )
                    GodPrimaryButton(
                        text = stringResource(R.string.settings_hub_clear_key),
                        onClick = {
                            try {
                                vault.setApiKey(null)
                                showKeyInput = false
                                editingApiKey = ""
                                vaultVersion++
                            } catch (_: Exception) {
                                hubUrlError = R.string.settings_vault_storage_error
                            }
                        },
                        testTag = GodTags.SETTINGS_CLEAR_KEY,
                        modifier = Modifier.weight(1f),
                    )
                }
            } else {
                GodTextField(
                    value = editingApiKey,
                    onValueChange = { editingApiKey = it },
                    placeholder = stringResource(R.string.settings_hub_api_key_placeholder),
                    password = true,
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = Spacing.xs)
                        .testTag(GodTags.SETTINGS_API_KEY),
                )
                Text(
                    text = stringResource(R.string.settings_hub_api_key_hint),
                    style = MaterialTheme.typography.bodySmall,
                    color = TextSecondary,
                    modifier = Modifier.padding(top = Spacing.xs),
                )
            }

            Text(
                text = stringResource(R.string.settings_hub_cert_pin),
                style = MaterialTheme.typography.titleMedium,
                color = GoldAccent,
                modifier = Modifier.padding(top = Spacing.md),
            )
            GodTextField(
                value = editingPin,
                onValueChange = {
                    editingPin = it
                    hubUrlError = null
                },
                placeholder = stringResource(R.string.settings_hub_cert_pin_placeholder),
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = Spacing.xs)
                    .testTag(GodTags.SETTINGS_CERT_PIN),
            )
            Text(
                text = stringResource(R.string.settings_hub_cert_pin_hint),
                style = MaterialTheme.typography.bodySmall,
                color = TextSecondary,
                modifier = Modifier.padding(top = Spacing.xs),
            )

            hubUrlError?.let { res ->
                Text(
                    text = stringResource(res),
                    style = MaterialTheme.typography.bodySmall,
                    color = CritRed,
                    modifier = Modifier.padding(top = Spacing.xs),
                )
            }
            GodPrimaryButton(
                text = stringResource(R.string.settings_connect),
                onClickLabel = stringResource(R.string.a11y_settings_connect),
                enabled = vaultState != VaultState.CORRUPT,
                onClick = {
                    if (vaultState == VaultState.CORRUPT) {
                        hubUrlError = R.string.settings_vault_corrupt_title
                        return@GodPrimaryButton
                    }
                    val endpoint = try {
                        HubEndpoint.normalize(url)
                    } catch (_: IllegalArgumentException) {
                        hubUrlError = R.string.settings_hub_url_invalid
                        return@GodPrimaryButton
                    }
                    val hardware = Build.HARDWARE.lowercase()
                    val model = Build.MODEL.lowercase()
                    val emulator = hardware.contains("ranchu") ||
                        hardware.contains("goldfish") ||
                        model.contains("emulator")
                    if (HubEndpoint.isEmulatorOnlyAddress(endpoint) && !emulator) {
                        hubUrlError = R.string.settings_hub_url_emulator_only
                        return@GodPrimaryButton
                    }
                    val debugBuild = context.applicationInfo.flags and
                        ApplicationInfo.FLAG_DEBUGGABLE != 0
                    if (!debugBuild && HubEndpoint.requiresHttpsInRelease(endpoint)) {
                        hubUrlError = R.string.settings_hub_url_requires_https
                        return@GodPrimaryButton
                    }
                    val outcome = try {
                        HubPairing.save(vault, endpoint, editingApiKey, editingPin)
                    } catch (_: Exception) {
                        hubUrlError = R.string.settings_vault_storage_error
                        return@GodPrimaryButton
                    }
                    when (outcome) {
                        HubPairing.Outcome.InvalidPin -> {
                            hubUrlError = R.string.settings_hub_cert_pin_invalid
                            return@GodPrimaryButton
                        }
                        HubPairing.Outcome.PinRequired -> {
                            hubUrlError = R.string.settings_hub_cert_pin_required
                            return@GodPrimaryButton
                        }
                        HubPairing.Outcome.Saved -> Unit
                    }
                    audio.buttonPress()
                    prefs.updateBaseUrl(endpoint)
                    HubApiFactory.refreshClient()
                    editingApiKey = ""
                    editingPin = ""
                    showKeyInput = false
                    vaultVersion++
                    url = prefs.baseUrl()
                    hubUrlError = null
                    restartLink(context, prefs.streamUrl())
                },
                testTag = GodTags.SETTINGS_CONNECT,
                modifier = Modifier.padding(top = Spacing.md),
            )
        }
        GodCard(
            testTag = GodTags.SETTINGS_HUB_STATUS,
        ) {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(
                        modifier = Modifier
                            .size(Dimens.statusDot)
                            .background(statusColor(status), CircleShape),
                    )
                    Column(modifier = Modifier.padding(start = Spacing.md)) {
                        Text(
                            text = status.name,
                            style = MaterialTheme.typography.titleMedium,
                            color = TextPrimary,
                        )
                        Text(
                            text = prefs.baseUrl(),
                            style = MaterialTheme.typography.bodyMedium,
                            color = TextSecondary,
                        )
                    }
                }
                if (status == HubConnectionStatus.AUTH_FAILED) {
                    Text(
                        text = stringResource(R.string.settings_hub_auth_failed),
                        style = MaterialTheme.typography.bodySmall,
                        color = CritRed,
                        modifier = Modifier.padding(top = Spacing.sm),
                    )
                }
            }
        }
        GodLiveRegion(
            text = stringResource(R.string.a11y_hub_status, status.name),
            tag = GodTags.SETTINGS_HUB_STATUS + ":announce",
            modifier = Modifier.fillMaxWidth(),
        )

        GodSectionHeader(text = stringResource(R.string.settings_section_feedback))
        ToggleRow(
            key = "music",
            label = stringResource(R.string.settings_music),
            value = music,
        ) {
            music = it
            prefs.setMusicEnabled(it)
            audio.syncMusic()
            if (it) audio.buttonPress() else audio.playTap()
        }
        ToggleRow(
            key = "sfx",
            label = stringResource(R.string.settings_sound_effects),
            value = sfx,
        ) {
            sfx = it
            prefs.setSfxEnabled(it)
            if (it) audio.playTap()
        }
        ToggleRow(
            key = "haptics",
            label = stringResource(R.string.settings_haptics),
            value = haptics,
        ) {
            haptics = it
            prefs.setHapticsEnabled(it)
            if (it) audio.buttonPress()
        }
        GodCard(
            title = {
                Text(
                    text = stringResource(R.string.settings_music_track),
                    style = MaterialTheme.typography.titleMedium,
                    color = GoldAccent,
                )
            },
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = Spacing.sm),
                horizontalArrangement = Arrangement.spacedBy(Spacing.sm),
            ) {
                listOf(AudioService.BGM_INN, AudioService.BGM_TAVERN).forEach { item ->
                    GodChip(
                        label = trackLabel(item),
                        selected = track == item,
                        onClick = {
                            track = item
                            prefs.setBgmTrack(item)
                            audio.syncMusic()
                            audio.buttonPress()
                        },
                        onClickLabel = stringResource(
                            R.string.a11y_settings_track,
                            trackLabel(item),
                        ),
                        testTag = GodTags.settingsTrack(item),
                        modifier = Modifier.weight(1f),
                    )
                }
            }
        }

        GodSectionHeader(text = stringResource(R.string.settings_section_dice))
        ToggleRow(
            key = "pit",
            label = stringResource(R.string.settings_pit),
            value = pit,
        ) {
            pit = it
            prefs.setPitEnabled(it)
            if (it) audio.buttonPress() else audio.playTap()
        }

        GodSectionHeader(text = stringResource(R.string.settings_section_credits))
        GodPrimaryButton(
            text = stringResource(R.string.settings_audio_credits),
            onClickLabel = stringResource(R.string.a11y_settings_credits),
            onClick = {
                audio.buttonPress()
                onOpenCredits()
            },
            testTag = GodTags.SETTINGS_CREDITS,
        )
    }
}

@Composable
private fun ToggleRow(
    key: String,
    label: String,
    value: Boolean,
    onChange: (Boolean) -> Unit,
) {
    GodCard(
        contentPadding = PaddingValues(horizontal = Spacing.lg, vertical = Spacing.md),
        onToggle = onChange,
        toggleValue = value,
        testTag = GodTags.settingsToggle(key),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.titleMedium,
                color = TextPrimary,
            )
            Text(
                text = stringResource(
                    if (value) R.string.settings_on else R.string.settings_off,
                ),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold,
                color = if (value) StatusGreen else TextSecondary,
            )
        }
    }
}

@Composable
private fun trackLabel(track: String): String = when (track) {
    AudioService.BGM_INN -> stringResource(R.string.settings_track_inn)
    else -> stringResource(R.string.settings_track_tavern)
}

private fun statusColor(status: HubConnectionStatus) = when (status) {
    HubConnectionStatus.CONNECTED -> StatusGreen
    HubConnectionStatus.CONNECTING,
    HubConnectionStatus.RETRYING,
    -> GoldAccent
    HubConnectionStatus.DISCONNECTED,
    HubConnectionStatus.AUTH_FAILED,
    -> CritRed
}

private fun restartLink(context: Context, streamUrl: String) {
    val packageName = HubForegroundService::class.java
    ContextCompat.startForegroundService(
        context,
        Intent(context, packageName).setAction(HubForegroundService.ACTION_DISCONNECT),
    )
    ContextCompat.startForegroundService(
        context,
        Intent(context, packageName)
            .setAction(HubForegroundService.ACTION_CONNECT)
            .putExtra(HubForegroundService.EXTRA_URL, streamUrl),
    )
}
