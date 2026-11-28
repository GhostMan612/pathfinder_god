// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.repository

import com.pathfindergod.spoke.data.local.RuleV2Detail
import com.pathfindergod.spoke.data.local.RuleV2Edge
import com.pathfindergod.spoke.data.local.RuleV2Hit
import com.pathfindergod.spoke.data.local.toFtsEntity
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RuleV2MappingTest {
    @Test
    fun hitMapsToLegacyFtsEntityForComposeCallSites() {
        val hit = RuleV2Hit(
            rowId = 42L,
            entityId = "2E:spell:synthetic-spell",
            name = "Synthetic Spell",
            rawContent = "Synthetic text.",
            system = "2E",
            category = "spell",
            sourceBook = "Synthetic Book",
        )
        val entity = hit.toFtsEntity()
        assertEquals(42L, entity.rowId)
        assertEquals("Synthetic Spell", entity.name)
        assertEquals("Synthetic text.", entity.rawContent)
        assertEquals("2E", entity.system)
        assertEquals("spell", entity.category)
        assertEquals("Synthetic Book", entity.sourceBook)
    }

    @Test
    fun detailCarriesDecodedMechanicsAndGraph() {
        val detail = RuleV2Detail(
            id = "2E:spell:synthetic-spell",
            system = "2E",
            category = "spell",
            name = "Synthetic Spell",
            sourceBook = "Synthetic Book",
            license = "OGL",
            isRemaster = true,
            mechanicsJson = "{\"rarity\":\"common\"}",
            rawText = "Synthetic spell text.",
            traits = listOf("arcane", "evocation"),
            outgoingEdges = listOf(RuleV2Edge("UUID_REF", "2E:condition:stunned", "Stunned")),
            incomingEdges = emptyList(),
        )
        assertTrue(detail.isRemaster)
        assertTrue(detail.mechanicsJson.startsWith("{"))
        assertEquals(2, detail.traits.size)
        assertEquals("UUID_REF", detail.outgoingEdges.single().relType)
        assertFalse(detail.incomingEdges.isNotEmpty())
    }
}
