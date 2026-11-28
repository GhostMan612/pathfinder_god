// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface HomebrewDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertEntity(entity: HomebrewEntityLocal)

    @Query("SELECT * FROM homebrew_entities WHERE id = :id")
    suspend fun entityById(id: String): HomebrewEntityLocal?

    @Query(
        "SELECT * FROM homebrew_entities WHERE (:system IS NULL OR system = :system) " +
            "AND (:category IS NULL OR category = :category) " +
            "AND (:query IS NULL OR name LIKE '%' || :query || '%' OR raw_text LIKE '%' || :query || '%') " +
            "ORDER BY name"
    )
    suspend fun searchEntities(
        query: String?,
        system: String?,
        category: String?,
    ): List<HomebrewEntityLocal>

    @Query("SELECT * FROM homebrew_entities ORDER BY name")
    suspend fun allEntities(): List<HomebrewEntityLocal>

    @Query("SELECT * FROM homebrew_entities WHERE sync_state = 'PENDING_UPSERT'")
    suspend fun pendingUpserts(): List<HomebrewEntityLocal>

    @Query("SELECT * FROM homebrew_entities WHERE sync_state = 'PENDING_DELETE'")
    suspend fun pendingDeletes(): List<HomebrewEntityLocal>

    @Query("UPDATE homebrew_entities SET sync_state = 'SYNCED' WHERE id = :id")
    suspend fun markEntitySynced(id: String)

    @Query("UPDATE homebrew_entities SET sync_state = 'PENDING_DELETE' WHERE id = :id")
    suspend fun markEntityPendingDelete(id: String)

    @Query("DELETE FROM homebrew_entities WHERE id = :id")
    suspend fun hardDeleteEntity(id: String)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertOverride(override: CampaignRuleOverrideLocal)

    @Query(
        "SELECT * FROM campaign_rule_overrides WHERE campaign_id = :campaignId " +
            "AND target_entity_id = :targetEntityId"
    )
    suspend fun overrideFor(
        campaignId: String,
        targetEntityId: String,
    ): CampaignRuleOverrideLocal?

    @Query("SELECT * FROM campaign_rule_overrides WHERE campaign_id = :campaignId")
    suspend fun overridesForCampaign(campaignId: String): List<CampaignRuleOverrideLocal>

    @Query("SELECT * FROM campaign_rule_overrides")
    suspend fun allOverrides(): List<CampaignRuleOverrideLocal>

    @Query("SELECT * FROM campaign_rule_overrides WHERE sync_state = 'PENDING_UPSERT'")
    suspend fun pendingOverrideUpserts(): List<CampaignRuleOverrideLocal>

    @Query("SELECT * FROM campaign_rule_overrides WHERE sync_state = 'PENDING_DELETE'")
    suspend fun pendingOverrideDeletes(): List<CampaignRuleOverrideLocal>

    @Query(
        "UPDATE campaign_rule_overrides SET sync_state = 'SYNCED' " +
            "WHERE campaign_id = :campaignId AND target_entity_id = :targetEntityId"
    )
    suspend fun markOverrideSynced(campaignId: String, targetEntityId: String)

    @Query(
        "UPDATE campaign_rule_overrides SET sync_state = 'PENDING_DELETE' " +
            "WHERE campaign_id = :campaignId AND target_entity_id = :targetEntityId"
    )
    suspend fun markOverridePendingDelete(campaignId: String, targetEntityId: String)

    @Query(
        "DELETE FROM campaign_rule_overrides " +
            "WHERE campaign_id = :campaignId AND target_entity_id = :targetEntityId"
    )
    suspend fun hardDeleteOverride(campaignId: String, targetEntityId: String)

    @Query("SELECT COUNT(*) FROM homebrew_entities WHERE sync_state != 'SYNCED'")
    suspend fun pendingEntityCount(): Int

    @Query("SELECT COUNT(*) FROM campaign_rule_overrides WHERE sync_state != 'SYNCED'")
    suspend fun pendingOverrideCount(): Int
}
