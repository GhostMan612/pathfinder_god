// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.repository

import com.pathfindergod.spoke.data.local.CampaignRuleOverrideLocal
import com.pathfindergod.spoke.data.local.HomebrewEntityLocal
import com.pathfindergod.spoke.data.local.RuleOrigin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class HomebrewOverlayResolverTest {
    private fun core(id: String = "2E:condition:blinded") = OverlayRule(
        id = id,
        name = "Blinded",
        system = "2E",
        category = "condition",
        sourceBook = "Core Rulebook",
        license = "ORC",
        level = null,
        rarity = "common",
        mechanicsJson = "{\"rarity\":\"common\"}",
        rawText = "core text",
        traits = emptyList(),
    )

    private fun homebrew(id: String = "HB:2E:spell:eldritch-rift") = HomebrewEntityLocal(
        id = id,
        system = "2E",
        category = "spell",
        slug = "eldritch-rift",
        name = "Eldritch Rift",
        level = 4,
        traitsJson = "[\"cosmic-horror\"]",
        rawText = "homebrew text",
        syncState = "SYNCED",
    )

    private fun override(
        mode: String,
        target: String = "2E:condition:blinded",
        homebrewId: String? = null,
        patch: String? = null,
        notes: String = "",
        syncState: String = "SYNCED",
    ) = CampaignRuleOverrideLocal(
        campaignId = "local",
        targetEntityId = target,
        overrideMode = mode,
        homebrewEntityId = homebrewId,
        patchJson = patch,
        notes = notes,
        syncState = syncState,
    )

    @Test
    fun disableHidesByDefaultAndShowsWhenRequested() {
        val input = OverlayInput(
            coreRules = listOf(core()),
            homebrew = emptyList(),
            overrides = listOf(override("DISABLE")),
            campaignId = "local",
        )
        assertTrue(HomebrewOverlayResolver.resolve(input).isEmpty())
        val shown = HomebrewOverlayResolver.resolve(input.copy(showDisabled = true))
        assertEquals(1, shown.size)
        assertEquals(RuleOrigin.CAMPAIGN_DISABLED, shown.single().origin)
    }

    @Test
    fun replaceSubstitutesLinkedHomebrew() {
        val result = HomebrewOverlayResolver.resolve(
            OverlayInput(
                coreRules = listOf(core()),
                homebrew = listOf(homebrew()),
                overrides = listOf(override("REPLACE", homebrewId = "HB:2E:spell:eldritch-rift")),
                campaignId = "local",
            )
        )
        assertEquals(1, result.size)
        assertEquals("Eldritch Rift", result.single().name)
        assertEquals(RuleOrigin.CAMPAIGN_OVERRIDE, result.single().origin)
    }

    @Test
    fun patchMergesNotesWithoutMutatingCore() {
        val original = core()
        val result = HomebrewOverlayResolver.resolve(
            OverlayInput(
                coreRules = listOf(original),
                homebrew = emptyList(),
                overrides = listOf(
                    override("PATCH", patch = "{\"notes\":\"house note\"}", notes = "house note"),
                ),
                campaignId = "local",
            )
        )
        assertEquals(RuleOrigin.CAMPAIGN_PATCH, result.single().origin)
        assertEquals("house note", result.single().notes)
        assertEquals("core text", original.rawText)
    }

    @Test
    fun standaloneHomebrewMergesAndPendingDeleteIsExcluded() {
        val pendingDelete = homebrew("HB:2E:spell:doomed").copy(syncState = "PENDING_DELETE")
        val result = HomebrewOverlayResolver.resolve(
            OverlayInput(
                coreRules = listOf(core()),
                homebrew = listOf(homebrew(), pendingDelete),
                overrides = emptyList(),
                campaignId = "local",
            )
        )
        assertEquals(2, result.size)
        assertEquals(RuleOrigin.HOMEBREW, result.last().origin)
        assertFalse(result.any { it.id == pendingDelete.id })
    }

    @Test
    fun campaignOverrideBeatsStandaloneHomebrew() {
        val result = HomebrewOverlayResolver.resolve(
            OverlayInput(
                coreRules = listOf(core()),
                homebrew = listOf(homebrew()),
                overrides = listOf(override("DISABLE")),
                campaignId = "local",
                showDisabled = true,
            )
        )
        assertEquals(2, result.size)
        assertTrue(result.any { it.origin == RuleOrigin.CAMPAIGN_DISABLED })
        assertTrue(result.any { it.origin == RuleOrigin.HOMEBREW })
    }

    @Test
    fun pendingLocalEditsSurviveReconciliationFilter() {
        val result = HomebrewOverlayResolver.resolve(
            OverlayInput(
                coreRules = listOf(core()),
                homebrew = listOf(homebrew().copy(syncState = "PENDING_UPSERT")),
                overrides = listOf(override("DISABLE", syncState = "PENDING_UPSERT")),
                campaignId = "local",
            )
        )
        assertEquals(1, result.size)
        assertEquals(RuleOrigin.HOMEBREW, result.single().origin)
    }
}
