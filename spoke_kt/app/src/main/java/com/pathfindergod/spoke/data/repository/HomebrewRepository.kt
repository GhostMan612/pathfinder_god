// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.repository

import com.pathfindergod.spoke.data.local.AppDatabase
import com.pathfindergod.spoke.data.local.CampaignRuleOverrideLocal
import com.pathfindergod.spoke.data.local.HomebrewDao
import com.pathfindergod.spoke.data.local.HomebrewEntityLocal
import com.pathfindergod.spoke.data.network.CampaignRuleOverrideDto
import com.pathfindergod.spoke.data.network.HomebrewEntityDto
import com.pathfindergod.spoke.data.network.HubApi
import java.time.Instant
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

data class SyncResult(
    val pushed: Int = 0,
    val pulled: Int = 0,
    val errors: List<String> = emptyList(),
)

class HomebrewRepository(
    private val dao: HomebrewDao,
    private val apiFor: (String) -> HubApi,
    private val hubUrlProvider: () -> String?,
    private val json: Json = Json { ignoreUnknownKeys = true },
) {
    constructor(
        database: AppDatabase,
        apiFor: (String) -> HubApi,
        hubUrlProvider: () -> String?,
    ) : this(database.homebrewDao(), apiFor, hubUrlProvider)

    suspend fun upsertHomebrew(
        id: String,
        system: String,
        category: String,
        name: String,
        level: Int?,
        rarity: String,
        sourceBook: String,
        license: String,
        isRemaster: Int,
        mechanicsJson: String,
        rawText: String,
        traits: List<String>,
    ): HomebrewEntityLocal {
        val slug = name.trim().lowercase().replace(Regex("[^a-z0-9]+"), "-").trim('-')
        val canonicalId = id.ifBlank { "HB:$system:$category:$slug" }
        val existing = dao.entityById(canonicalId)
        val entity = HomebrewEntityLocal(
            id = canonicalId,
            system = system,
            category = category,
            slug = slug.ifEmpty { "unnamed" },
            name = name,
            level = level,
            rarity = rarity,
            sourceBook = sourceBook,
            license = license,
            isRemaster = isRemaster,
            mechanicsJson = mechanicsJson,
            rawText = rawText,
            traitsJson = json.encodeToString(traits),
            updatedAt = existing?.updatedAt ?: Instant.now().toString(),
            syncState = "PENDING_UPSERT",
        )
        dao.upsertEntity(entity)
        pushEntity(entity)
        return dao.entityById(canonicalId) ?: entity
    }

    suspend fun deleteHomebrew(id: String) {
        val entity = dao.entityById(id) ?: return
        if (entity.syncState == "PENDING_UPSERT" || entity.syncState == "PENDING_DELETE") {
            val api = hubApi() ?: run {
                dao.hardDeleteEntity(id)
                return
            }
            runCatching { api.deleteHomebrewEntity(id) }
            dao.hardDeleteEntity(id)
            return
        }
        dao.markEntityPendingDelete(id)
        val api = hubApi() ?: return
        runCatching {
            api.deleteHomebrewEntity(id)
            dao.hardDeleteEntity(id)
        }
    }

    suspend fun upsertOverride(
        campaignId: String,
        targetEntityId: String,
        mode: String,
        homebrewEntityId: String?,
        patchJson: String?,
        notes: String,
    ) {
        val existing = dao.overrideFor(campaignId, targetEntityId)
        val override = CampaignRuleOverrideLocal(
            campaignId = campaignId,
            targetEntityId = targetEntityId,
            overrideMode = mode,
            homebrewEntityId = homebrewEntityId,
            patchJson = patchJson,
            notes = notes,
            updatedAt = existing?.updatedAt ?: Instant.now().toString(),
            syncState = "PENDING_UPSERT",
        )
        dao.upsertOverride(override)
        val api = hubApi() ?: return
        runCatching {
            api.setRuleOverride(campaignId, targetEntityId, override.toDto())
            dao.markOverrideSynced(campaignId, targetEntityId)
        }
    }

    suspend fun deleteOverride(campaignId: String, targetEntityId: String) {
        val existing = dao.overrideFor(campaignId, targetEntityId) ?: return
        if (existing.syncState == "PENDING_UPSERT") {
            val api = hubApi()
            if (api != null) {
                runCatching { api.deleteRuleOverride(campaignId, targetEntityId) }
            }
            dao.hardDeleteOverride(campaignId, targetEntityId)
            return
        }
        dao.markOverridePendingDelete(campaignId, targetEntityId)
        val api = hubApi() ?: return
        runCatching {
            api.deleteRuleOverride(campaignId, targetEntityId)
            dao.hardDeleteOverride(campaignId, targetEntityId)
        }
    }

    suspend fun syncWithHub(campaignId: String?): SyncResult {
        val api = hubApi() ?: return SyncResult(errors = listOf("Hub unavailable"))
        var pushed = 0
        val errors = mutableListOf<String>()
        for (entity in dao.pendingUpserts()) {
            val result = runCatching { api.updateHomebrewEntity(entity.id, entity.toDto()) }
            if (result.isSuccess) {
                dao.markEntitySynced(entity.id)
                pushed++
            } else {
                errors.add("homebrew ${entity.id}: ${result.exceptionOrNull()?.message ?: "failed"}")
            }
        }
        for (entity in dao.pendingDeletes()) {
            val result = runCatching { api.deleteHomebrewEntity(entity.id) }
            if (result.isSuccess) {
                dao.hardDeleteEntity(entity.id)
                pushed++
            } else {
                errors.add("delete ${entity.id}: ${result.exceptionOrNull()?.message ?: "failed"}")
            }
        }
        for (override in dao.pendingOverrideUpserts()) {
            val result = runCatching {
                api.setRuleOverride(
                    override.campaignId,
                    override.targetEntityId,
                    override.toDto(),
                )
            }
            if (result.isSuccess) {
                dao.markOverrideSynced(override.campaignId, override.targetEntityId)
                pushed++
            } else {
                errors.add("override ${override.targetEntityId}: ${result.exceptionOrNull()?.message ?: "failed"}")
            }
        }
        for (override in dao.pendingOverrideDeletes()) {
            val result = runCatching {
                api.deleteRuleOverride(override.campaignId, override.targetEntityId)
            }
            if (result.isSuccess) {
                dao.hardDeleteOverride(override.campaignId, override.targetEntityId)
                pushed++
            } else {
                errors.add("override delete ${override.targetEntityId}: ${result.exceptionOrNull()?.message ?: "failed"}")
            }
        }
        var pulled = 0
        val remoteEntities = runCatching { api.listHomebrewEntities() }
        if (remoteEntities.isSuccess) {
            for (dto in remoteEntities.getOrDefault(emptyList())) {
                val local = dao.entityById(dto.id)
                if (local != null && local.syncState != "SYNCED") continue
                dao.upsertEntity(dto.toLocal())
                pulled++
            }
        } else {
            errors.add("pull homebrew: ${remoteEntities.exceptionOrNull()?.message ?: "failed"}")
        }
        if (campaignId != null) {
            val remoteOverrides = runCatching { api.listRuleOverrides(campaignId) }
            if (remoteOverrides.isSuccess) {
                for (dto in remoteOverrides.getOrDefault(emptyList())) {
                    val local = dao.overrideFor(dto.campaignId, dto.targetEntityId)
                    if (local != null && local.syncState != "SYNCED") continue
                    dao.upsertOverride(dto.toLocal())
                    pulled++
                }
            } else {
                errors.add("pull overrides: ${remoteOverrides.exceptionOrNull()?.message ?: "failed"}")
            }
        }
        return SyncResult(pushed, pulled, errors)
    }

    suspend fun pendingCount(): Int = dao.pendingEntityCount() + dao.pendingOverrideCount()

    suspend fun allHomebrew(): List<HomebrewEntityLocal> = dao.allEntities()

    suspend fun overrides(campaignId: String?): List<CampaignRuleOverrideLocal> =
        campaignId?.let { dao.overridesForCampaign(it) } ?: dao.allOverrides()

    private suspend fun pushEntity(entity: HomebrewEntityLocal) {
        val api = hubApi() ?: return
        runCatching {
            api.updateHomebrewEntity(entity.id, entity.toDto())
            dao.markEntitySynced(entity.id)
        }
    }

    private fun hubApi(): HubApi? {
        val url = hubUrlProvider()?.takeIf { it.isNotBlank() } ?: return null
        return runCatching { apiFor(url) }.getOrNull()
    }

    private fun HomebrewEntityLocal.toDto() = HomebrewEntityDto(
        id = id,
        system = system,
        category = category,
        slug = slug,
        name = name,
        level = level,
        rarity = rarity,
        sourceBook = sourceBook,
        license = license,
        isRemaster = isRemaster,
        mechanicsJson = mechanicsJson,
        rawText = rawText,
        traits = runCatching { json.decodeFromString<List<String>>(traitsJson) }
            .getOrDefault(emptyList()),
        createdAt = updatedAt,
        updatedAt = updatedAt,
    )

    private fun HomebrewEntityDto.toLocal() = HomebrewEntityLocal(
        id = id,
        system = system,
        category = category,
        slug = slug,
        name = name,
        level = level,
        rarity = rarity,
        sourceBook = sourceBook,
        license = license,
        isRemaster = isRemaster,
        mechanicsJson = mechanicsJson,
        rawText = rawText,
        traitsJson = json.encodeToString(traits),
        updatedAt = updatedAt,
        syncState = "SYNCED",
    )

    private fun CampaignRuleOverrideLocal.toDto() = CampaignRuleOverrideDto(
        campaignId = campaignId,
        targetEntityId = targetEntityId,
        overrideMode = overrideMode,
        homebrewEntityId = homebrewEntityId,
        patchJson = patchJson,
        notes = notes,
        createdAt = updatedAt,
        updatedAt = updatedAt,
    )

    private fun CampaignRuleOverrideDto.toLocal() = CampaignRuleOverrideLocal(
        campaignId = campaignId,
        targetEntityId = targetEntityId,
        overrideMode = overrideMode,
        homebrewEntityId = homebrewEntityId,
        patchJson = patchJson,
        notes = notes,
        updatedAt = updatedAt,
        syncState = "SYNCED",
    )
}
