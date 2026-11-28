// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.local

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class RuleMechanicsParserTest {
    @Test
    fun parsesSpellMetadataAndMergesTraditionTraits() {
        val json = """
            {"level":{"value":3},"rarity":"common","traditions":["arcane"],
             "actions":{"value":2},"range":{"value":"30 feet"},
             "area":{"value":"20-foot burst"},"target":{"value":"1 creature"},
             "defense":{"value":"DC 20"},"duration":{"value":"1 round"}}
        """.trimIndent()
        val parsed = RuleMechanicsParser.parse(json, listOf("tradition:arcane", "evocation"))
        assertEquals("3", parsed.level)
        assertEquals("2", parsed.actions)
        assertEquals("30 feet", parsed.range)
        assertEquals("20-foot burst", parsed.area)
        assertEquals("1 creature", parsed.target)
        assertEquals("DC 20", parsed.defense)
        assertEquals("1 round", parsed.duration)
        assertEquals(listOf("arcane"), parsed.traditions)
        assertTrue(parsed.hasContent())
    }

    @Test
    fun parsesFeatPrerequisites() {
        val json = """
            {"level":{"value":1},"prerequisites":[{"value":"trained in Crafting"}],
             "actionType":{"value":"passive"}}
        """.trimIndent()
        val parsed = RuleMechanicsParser.parse(json)
        assertEquals(listOf("trained in Crafting"), parsed.prerequisites)
        assertEquals("1", parsed.level)
    }

    @Test
    fun parsesCreatureStatblock() {
        val json = """
            {"rarity":"common",
             "attributes":{"ac":{"value":24},"hp":{"value":120,"max":120},
               "speed":{"value":25},
               "resistances":[{"type":"poison","value":5}]},
             "strikes":[{"name":"Javelin","attack":{"value":18}}]}
        """.trimIndent()
        val parsed = RuleMechanicsParser.parse(json)
        val statblock = parsed.statblock
        assertNotNull(statblock)
        assertEquals("24", statblock!!.ac)
        assertEquals("120", statblock.hp)
        assertEquals("25", statblock.speed)
        assertEquals(listOf("poison 5"), statblock.resistances)
        assertEquals(listOf("Javelin 18"), statblock.strikes)
        assertTrue(statblock.hasContent())
    }

    @Test
    fun malformedAndEmptyJsonFallBackGracefully() {
        val malformed = RuleMechanicsParser.parse("{not json", listOf("tradition:divine"))
        assertEquals(listOf("divine"), malformed.traditions)
        val empty = RuleMechanicsParser.parse("")
        assertFalse(empty.hasContent())
    }
}
