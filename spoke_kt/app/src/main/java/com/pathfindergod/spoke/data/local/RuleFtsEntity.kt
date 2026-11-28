// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.local

data class RuleFtsEntity(
    val rowId: Long,
    val name: String,
    val rawContent: String,
    val system: String,
    val category: String,
    val sourceBook: String,
    val entityId: String = "",
)
