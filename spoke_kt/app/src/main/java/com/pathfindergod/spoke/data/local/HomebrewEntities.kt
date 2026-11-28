// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.local

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "homebrew_entities",
    indices = [
        Index("name"),
        Index(value = ["system", "category"]),
        Index("sync_state"),
    ],
)
data class HomebrewEntityLocal(
    @PrimaryKey val id: String,
    val system: String,
    val category: String,
    val slug: String,
    val name: String,
    val level: Int? = null,
    val rarity: String = "common",
    @ColumnInfo(name = "source_book") val sourceBook: String = "Homebrew",
    val license: String = "HOMEBREW",
    @ColumnInfo(name = "is_remaster") val isRemaster: Int = 1,
    @ColumnInfo(name = "mechanics_json") val mechanicsJson: String = "{}",
    @ColumnInfo(name = "raw_text") val rawText: String = "",
    @ColumnInfo(name = "traits_json") val traitsJson: String = "[]",
    @ColumnInfo(name = "updated_at") val updatedAt: String = "",
    @ColumnInfo(name = "sync_state") val syncState: String = "SYNCED",
)

@Entity(
    tableName = "campaign_rule_overrides",
    primaryKeys = ["campaign_id", "target_entity_id"],
    indices = [Index("campaign_id"), Index("sync_state")],
)
data class CampaignRuleOverrideLocal(
    @ColumnInfo(name = "campaign_id") val campaignId: String,
    @ColumnInfo(name = "target_entity_id") val targetEntityId: String,
    @ColumnInfo(name = "override_mode") val overrideMode: String,
    @ColumnInfo(name = "homebrew_entity_id") val homebrewEntityId: String? = null,
    @ColumnInfo(name = "patch_json") val patchJson: String? = null,
    val notes: String = "",
    @ColumnInfo(name = "updated_at") val updatedAt: String = "",
    @ColumnInfo(name = "sync_state") val syncState: String = "SYNCED",
)
