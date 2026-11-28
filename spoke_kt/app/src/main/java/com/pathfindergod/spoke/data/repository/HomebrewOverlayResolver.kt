// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.repository

import com.pathfindergod.spoke.data.local.CampaignRuleOverrideLocal
import com.pathfindergod.spoke.data.local.HomebrewEntityLocal
import com.pathfindergod.spoke.data.local.RuleOrigin
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject

data class OverlayRule(
    val id: String,
    val name: String,
    val system: String,
    val category: String,
    val sourceBook: String,
    val license: String,
    val level: Int?,
    val rarity: String,
    val mechanicsJson: String,
    val rawText: String,
    val traits: List<String>,
    val origin: RuleOrigin = RuleOrigin.CORE,
    val notes: String = "",
)

data class OverlayInput(
    val coreRules: List<OverlayRule>,
    val homebrew: List<HomebrewEntityLocal>,
    val overrides: List<CampaignRuleOverrideLocal>,
    val campaignId: String?,
    val query: String? = null,
    val system: String? = null,
    val category: String? = null,
    val showDisabled: Boolean = false,
    val includeHomebrew: Boolean = true,
)

object HomebrewOverlayResolver {
    private val json = Json { ignoreUnknownKeys = true }

    fun resolve(input: OverlayInput): List<OverlayRule> {
        val active = input.overrides
            .filter { it.campaignId == input.campaignId && it.syncState != "PENDING_DELETE" }
            .associateBy { it.targetEntityId }
        val usedHomebrew = mutableSetOf<String>()
        val output = mutableListOf<OverlayRule>()
        for (core in input.coreRules) {
            val override = active[core.id]
            if (override == null) {
                output.add(core)
                continue
            }
            when (override.overrideMode) {
                "DISABLE" -> {
                    if (input.showDisabled) {
                        output.add(core.copy(origin = RuleOrigin.CAMPAIGN_DISABLED, notes = override.notes))
                    }
                }
                "REPLACE" -> {
                    val replacement = override.homebrewEntityId?.let { id ->
                        input.homebrew.firstOrNull { it.id == id && it.syncState != "PENDING_DELETE" }
                    }
                    if (replacement != null) {
                        usedHomebrew.add(replacement.id)
                        output.add(replacement.toOverlay(RuleOrigin.CAMPAIGN_OVERRIDE, override.notes))
                    } else {
                        output.add(core)
                    }
                }
                "PATCH" -> {
                    output.add(core.patch(override.patchJson, override.notes))
                }
                else -> output.add(core)
            }
        }
        if (input.includeHomebrew) {
            for (entity in input.homebrew) {
                if (entity.syncState == "PENDING_DELETE" || entity.id in usedHomebrew) continue
                if (!matches(entity, input)) continue
                output.add(entity.toOverlay(RuleOrigin.HOMEBREW, ""))
            }
        }
        return output
    }

    fun mergeMechanics(base: String, patch: String?): String {
        if (patch.isNullOrBlank()) return base
        val merged = runCatching { json.parseToJsonElement(base).jsonObject.toMap().toMutableMap() }
            .getOrElse { mutableMapOf() }
        runCatching { json.parseToJsonElement(patch).jsonObject }
            .getOrNull()?.let { patchObject ->
                for ((key, value) in patchObject) {
                    merged[key] = value
                }
            }
        return json.encodeToString(JsonObject(merged))
    }

    private fun OverlayRule.patch(patchJson: String?, notes: String): OverlayRule {
        if (patchJson.isNullOrBlank()) {
            return copy(origin = RuleOrigin.CAMPAIGN_PATCH, notes = notes)
        }
        val patch = runCatching { json.parseToJsonElement(patchJson).jsonObject }.getOrNull()
            ?: return copy(origin = RuleOrigin.CAMPAIGN_PATCH, notes = notes)
        val rawText = patch["raw_text"]?.toString()?.trim('"') ?: rawText
        val rawSource = patch["source_book"]?.toString()?.trim('"') ?: sourceBook
        val patchNotes = patch["notes"]?.toString()?.trim('"') ?: notes
        return copy(
            sourceBook = rawSource,
            rawText = rawText,
            mechanicsJson = mergeMechanics(mechanicsJson, patch["mechanics"]?.toString()),
            origin = RuleOrigin.CAMPAIGN_PATCH,
            notes = patchNotes,
        )
    }

    private fun HomebrewEntityLocal.toOverlay(origin: RuleOrigin, notes: String): OverlayRule =
        OverlayRule(
            id = id,
            name = name,
            system = system,
            category = category,
            sourceBook = sourceBook,
            license = license,
            level = level,
            rarity = rarity,
            mechanicsJson = mechanicsJson,
            rawText = rawText,
            traits = runCatching { json.decodeFromString<List<String>>(traitsJson) }
                .getOrDefault(emptyList()),
            origin = origin,
            notes = notes,
        )

    private fun matches(entity: HomebrewEntityLocal, input: OverlayInput): Boolean {
        input.system?.takeIf { it.isNotBlank() }?.let { system ->
            if (!entity.system.equals(system, ignoreCase = true)) return false
        }
        input.category?.takeIf { it.isNotBlank() }?.let { category ->
            if (!entity.category.equals(category, ignoreCase = true)) return false
        }
        input.query?.trim()?.takeIf { it.isNotEmpty() }?.let { query ->
            val needle = query.lowercase()
            if (!entity.name.lowercase().contains(needle) &&
                !entity.rawText.lowercase().contains(needle)
            ) return false
        }
        return true
    }
}
