// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.local

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

data class CreatureStatblock(
    val hp: String? = null,
    val ac: String? = null,
    val fort: String? = null,
    val ref: String? = null,
    val will: String? = null,
    val perception: String? = null,
    val speed: String? = null,
    val immunities: List<String> = emptyList(),
    val weaknesses: List<String> = emptyList(),
    val resistances: List<String> = emptyList(),
    val strikes: List<String> = emptyList(),
) {
    fun hasContent(): Boolean =
        listOf(hp, ac, fort, ref, will, perception, speed).any { !it.isNullOrBlank() } ||
            immunities.isNotEmpty() || weaknesses.isNotEmpty() ||
            resistances.isNotEmpty() || strikes.isNotEmpty()
}

data class ParsedRuleMechanics(
    val level: String? = null,
    val rarity: String? = null,
    val actions: String? = null,
    val traditions: List<String> = emptyList(),
    val prerequisites: List<String> = emptyList(),
    val range: String? = null,
    val area: String? = null,
    val target: String? = null,
    val defense: String? = null,
    val duration: String? = null,
    val statblock: CreatureStatblock? = null,
) {
    fun hasContent(): Boolean =
        !level.isNullOrBlank() || !actions.isNullOrBlank() ||
            traditions.isNotEmpty() || prerequisites.isNotEmpty() ||
            listOf(range, area, target, defense, duration).any { !it.isNullOrBlank() } ||
            (statblock?.hasContent() == true)
}

object RuleMechanicsParser {
    private val json = Json { ignoreUnknownKeys = true }

    fun parse(mechanicsJson: String, traits: List<String> = emptyList()): ParsedRuleMechanics {
        if (mechanicsJson.isBlank()) {
            return ParsedRuleMechanics(traditions = cleanTraditions(traits))
        }
        val root = runCatching { json.parseToJsonElement(mechanicsJson) }
            .getOrNull() as? JsonObject
            ?: return ParsedRuleMechanics(traditions = cleanTraditions(traits))
        return ParsedRuleMechanics(
            level = root.text("level"),
            rarity = root.text("rarity"),
            actions = root.text("actions") ?: root.text("time"),
            traditions = cleanTraditions(
                traits.filter { it.startsWith("tradition:") || it.startsWith("class_spell:") } +
                    root.stringList("traditions")
            ),
            prerequisites = root.prerequisites(),
            range = root.text("range"),
            area = root.text("area"),
            target = root.text("target"),
            defense = root.text("defense"),
            duration = root.text("duration"),
            statblock = root.statblock(),
        )
    }

    private fun cleanTraditions(values: List<String>): List<String> =
        values.map { value ->
            value.removePrefix("tradition:").removePrefix("class_spell:").trim()
        }.filter { it.isNotEmpty() }.distinct()

    private fun asText(element: JsonElement?): String? {
        if (element == null || element is JsonNull) return null
        return when (element) {
            is JsonPrimitive -> element.content.takeIf { it.isNotBlank() }
            is JsonArray -> element.mapNotNull { asText(it) }
                .filter { it.isNotBlank() }
                .joinToString(", ")
                .takeIf { it.isNotBlank() }
            is JsonObject -> {
                val value = element["value"] ?: element["name"] ?: element["label"]
                if (value != null) {
                    asText(value)
                } else {
                    element.entries.mapNotNull { (key, item) ->
                        asText(item)?.let { "$key $it" }
                    }.joinToString(", ").takeIf { it.isNotBlank() }
                }
            }
        }
    }

    private fun JsonObject.text(key: String): String? = asText(this[key])

    private fun JsonObject.stringList(key: String): List<String> {
        val element = this[key] ?: return emptyList()
        return when (element) {
            is JsonArray -> element.mapNotNull { asText(it) }
            else -> asText(element)?.let { listOf(it) } ?: emptyList()
        }
    }

    private fun JsonObject.iwrList(key: String): List<String> {
        val element = this[key] ?: return emptyList()
        return when (element) {
            is JsonArray -> element.mapNotNull { item ->
                if (item is JsonObject) {
                    val type = item.text("type")
                    val value = item.text("value")
                    when {
                        type != null && value != null -> "$type $value"
                        type != null -> type
                        value != null -> value
                        else -> null
                    }
                } else {
                    asText(item)
                }
            }
            else -> asText(element)?.let { listOf(it) } ?: emptyList()
        }
    }

    private fun JsonObject.prerequisites(): List<String> {
        val element = this["prerequisites"] ?: return emptyList()
        val source = if (element is JsonObject) element["value"] ?: element["prerequisites"] else element
        return when (source) {
            is JsonArray -> source.mapNotNull { asText(it) }
            else -> asText(source)?.let { listOf(it) } ?: emptyList()
        }
    }

    private fun JsonObject.statblock(): CreatureStatblock? {
        val attributes = this["attributes"] as? JsonObject
        val saves = this["saves"] as? JsonObject ?: attributes?.get("saves") as? JsonObject
        val hpObject = attributes?.get("hp") as? JsonObject
        val hpValue = hpObject?.text("value")
        val hpMax = hpObject?.text("max")
        val hp = when {
            hpValue.isNullOrBlank() -> hpObject?.text("max")
            hpMax.isNullOrBlank() -> hpValue
            hpValue == hpMax -> hpValue
            else -> "$hpValue/$hpMax"
        }
        val fort = saves?.text("fortitude") ?: saves?.text("fort")
        val ref = saves?.text("reflex") ?: saves?.text("ref")
        val will = saves?.text("will")
        val perception = this.text("perception") ?: attributes?.text("perception")
        val speed = attributes?.text("speed")
        val strikes = when (val raw = this["strikes"]) {
            is JsonArray -> raw.mapNotNull { entry ->
                val strike = entry as? JsonObject ?: return@mapNotNull null
                val name = strike.text("name") ?: return@mapNotNull null
                val attack = strike.get("attack") as? JsonObject
                val bonus = attack?.text("value")
                val label = if (bonus.isNullOrBlank()) name else "$name $bonus"
                label
            }
            else -> emptyList()
        }
        val immunities = attributes?.iwrList("immunities") ?: emptyList()
        val weaknesses = attributes?.iwrList("weaknesses") ?: emptyList()
        val resistances = attributes?.iwrList("resistances") ?: emptyList()
        return CreatureStatblock(
            hp = hp,
            ac = attributes?.text("ac"),
            fort = fort,
            ref = ref,
            will = will,
            perception = perception,
            speed = speed,
            immunities = immunities,
            weaknesses = weaknesses,
            resistances = resistances,
            strikes = strikes,
        )
    }
}
