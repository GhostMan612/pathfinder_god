// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.network

abstract class FakeHubApiBase : HubApi {
    override suspend fun listHomebrewEntities(
        system: String?,
        category: String?,
    ): List<HomebrewEntityDto> = emptyList()

    override suspend fun createHomebrewEntity(request: HomebrewEntityDto): HomebrewEntityDto = request

    override suspend fun updateHomebrewEntity(
        entityId: String,
        request: HomebrewEntityDto,
    ): HomebrewEntityDto = request

    override suspend fun deleteHomebrewEntity(entityId: String): BooleanResult = BooleanResult(true)

    override suspend fun listRuleOverrides(campaignId: String): List<CampaignRuleOverrideDto> = emptyList()

    override suspend fun setRuleOverride(
        campaignId: String,
        targetEntityId: String,
        request: CampaignRuleOverrideDto,
    ): CampaignRuleOverrideDto = request

    override suspend fun deleteRuleOverride(
        campaignId: String,
        targetEntityId: String,
    ): BooleanResult = BooleanResult(true)
}
