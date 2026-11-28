// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.local

import androidx.room.Dao
import androidx.room.RawQuery
import androidx.sqlite.db.SupportSQLiteQuery

@Dao
interface RuleFtsDao {
    @RawQuery
    fun search(query: SupportSQLiteQuery): List<RuleV2Hit>

    @RawQuery
    fun count(query: SupportSQLiteQuery): Int

    @RawQuery
    fun detail(query: SupportSQLiteQuery): List<RuleV2DetailRow>

    @RawQuery
    fun traits(query: SupportSQLiteQuery): List<RuleV2TraitRow>

    @RawQuery
    fun outgoingEdges(query: SupportSQLiteQuery): List<RuleV2EdgeRow>

    @RawQuery
    fun incomingEdges(query: SupportSQLiteQuery): List<RuleV2EdgeRow>
}
