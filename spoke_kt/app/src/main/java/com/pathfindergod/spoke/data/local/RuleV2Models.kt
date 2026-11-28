// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "meta")
data class RulesMetaAnchor(
    @PrimaryKey val key: String,
    val value: String,
)

data class RuleV2Hit(
    val rowId: Long,
    val entityId: String,
    val name: String,
    val rawContent: String,
    val system: String,
    val category: String,
    val sourceBook: String,
)

fun RuleV2Hit.toFtsEntity(): RuleFtsEntity =
    RuleFtsEntity(rowId, name, rawContent, system, category, sourceBook, entityId)

data class RuleV2Edge(
    val relType: String,
    val dstId: String?,
    val dstRaw: String,
)

data class RuleV2Detail(
    val id: String,
    val system: String,
    val category: String,
    val name: String,
    val sourceBook: String,
    val license: String,
    val isRemaster: Boolean,
    val mechanicsJson: String,
    val rawText: String,
    val traits: List<String>,
    val outgoingEdges: List<RuleV2Edge>,
    val incomingEdges: List<RuleV2Edge>,
)

typealias RuleEntityWithGraph = RuleV2Detail

interface RuleDetailSource {
    suspend fun load(entityId: String, maxEdges: Int): RuleV2Detail?
}

data class RuleV2DetailRow(
    val id: String,
    val system: String,
    val category: String,
    val name: String,
    val sourceBook: String,
    val license: String,
    val isRemaster: Boolean,
    val mechanicsJson: String,
    val rawText: String,
)

data class RuleV2TraitRow(
    val trait: String,
)

data class RuleV2EdgeRow(
    val relType: String,
    val dstId: String?,
    val dstRaw: String,
)

fun RuleV2EdgeRow.toEdge(): RuleV2Edge = RuleV2Edge(relType, dstId, dstRaw)
