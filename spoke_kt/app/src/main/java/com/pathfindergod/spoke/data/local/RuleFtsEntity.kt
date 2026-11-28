// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.local

enum class RuleOrigin {
    CORE,
    HOMEBREW,
    CAMPAIGN_PATCH,
    CAMPAIGN_OVERRIDE,
    CAMPAIGN_DISABLED,
}

data class RuleFtsEntity(
    val rowId: Long,
    val name: String,
    val rawContent: String,
    val system: String,
    val category: String,
    val sourceBook: String,
    val entityId: String = "",
    val origin: RuleOrigin = RuleOrigin.CORE,
    val notes: String = "",
)
