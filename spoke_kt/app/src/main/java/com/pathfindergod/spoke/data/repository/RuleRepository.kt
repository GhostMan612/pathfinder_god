// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.repository

import android.util.Log
import androidx.sqlite.db.SimpleSQLiteQuery
import com.pathfindergod.spoke.data.local.RuleDetailSource
import com.pathfindergod.spoke.data.local.RuleFtsEntity
import com.pathfindergod.spoke.data.local.RuleV2Detail
import com.pathfindergod.spoke.data.local.RuleV2Edge
import com.pathfindergod.spoke.data.local.RuleV2Hit
import com.pathfindergod.spoke.data.local.RulesDatabase
import com.pathfindergod.spoke.data.local.toEdge
import com.pathfindergod.spoke.data.local.toFtsEntity
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject

object FtsQuerySanitizer {
    const val MAX_TOKENS = 12

    private val tokenPattern = Regex("""[\p{L}\p{N}]+""")
    private const val EMPTY_LITERAL = "\"\""

    fun tokens(raw: String): List<String> =
        tokenPattern.findAll(raw)
            .map { it.value.lowercase() }
            .take(MAX_TOKENS)
            .toList()

    fun sanitize(raw: String): String =
        tokens(raw).joinToString(" OR ") { "\"$it\"" }.ifEmpty { EMPTY_LITERAL }

    fun andOr(raw: String): Pair<String, String> {
        val literals = tokens(raw).map { "\"$it\"" }
        if (literals.isEmpty()) {
            return EMPTY_LITERAL to EMPTY_LITERAL
        }
        return literals.joinToString(" AND ") to literals.joinToString(" OR ")
    }
}

class RuleRepository(
    private val db: RulesDatabase,
    private val homebrewRepository: HomebrewRepository? = null,
    private val campaignId: String? = null,
    private val includeHomebrew: Boolean = true,
) : RuleDetailSource {
    override suspend fun load(entityId: String, maxEdges: Int): RuleV2Detail? =
        getEntityWithGraph(entityId, maxEdges)

    suspend fun searchWithOverlays(
        query: String,
        limit: Int = 25,
        system: String? = null,
        campaignIdOverride: String? = campaignId,
        includeHomebrewOverride: Boolean = includeHomebrew,
        showDisabled: Boolean = false,
    ): List<RuleFtsEntity> {
        // On-device search is lexical FTS5 only: no vec0 / vector search is
        // wired on the spoke, so there is no on-device vector half to the
        // hub's hybrid search. Do not present this as hybrid/vector search
        // until vec0 is wired; the hub side degrades to the same lexical
        // fallback when its sqlite-vec sidecar is degraded.
        val base = searchTiers(query, system, limit).map { it.toOverlay() }
        if (homebrewRepository == null) {
            return base.map { it.toFtsEntity() }
        }
        val activeCampaign = campaignIdOverride ?: "local"
        val resolved = HomebrewOverlayResolver.resolve(
            OverlayInput(
                coreRules = base,
                homebrew = homebrewRepository.allHomebrew(),
                overrides = homebrewRepository.overrides(activeCampaign),
                campaignId = activeCampaign,
                query = query,
                system = system,
                showDisabled = showDisabled,
                includeHomebrew = includeHomebrewOverride,
            )
        )
        return resolved.map { it.toFtsEntity() }
    }

    private fun RuleFtsEntity.toOverlay(): OverlayRule =
        OverlayRule(
            id = entityId,
            name = name,
            system = system,
            category = category,
            sourceBook = sourceBook,
            license = "",
            level = null,
            rarity = "",
            mechanicsJson = "{}",
            rawText = rawContent,
            traits = emptyList(),
            origin = origin,
            notes = notes,
        )

    private fun OverlayRule.toFtsEntity(): RuleFtsEntity =
        RuleFtsEntity(
            rowId = 0L,
            name = name,
            rawContent = rawText,
            system = system,
            category = category,
            sourceBook = sourceBook,
            entityId = id,
            origin = origin,
            notes = notes,
        )

    suspend fun search(query: String, limit: Int = 25): List<RuleFtsEntity> =
        searchTiers(query, null, limit)

    suspend fun searchInSystem(
        query: String,
        system: String,
        limit: Int = 25,
    ): List<RuleFtsEntity> =
        searchTiers(query, system, limit)

    suspend fun count(query: String): Int {
        if (FtsQuerySanitizer.tokens(query).isEmpty()) {
            return 0
        }
        val (andMatch, orMatch) = FtsQuerySanitizer.andOr(query)
        val exact = countMatch(andMatch)
        return if (exact > 0 || andMatch == orMatch) exact else countMatch(orMatch)
    }

    suspend fun searchStructured(
        query: String,
        system: String?,
        category: String?,
        traits: List<String>?,
        minLevel: Int?,
        maxLevel: Int?,
        remasterOnly: Boolean,
        limit: Int = 25,
    ): List<RuleFtsEntity> {
        val tokens = FtsQuerySanitizer.tokens(query)
        val safeLimit = limit.coerceIn(1, MAX_STRUCTURED_LIMIT)
        val sql = StringBuilder(
            "SELECT $HIT_COLUMNS FROM rules_fts AS f " +
                "JOIN entities AS e ON e.rowid = f.rowid WHERE 1 = 1",
        )
        val args = mutableListOf<Any?>()
        if (tokens.isNotEmpty()) {
            sql.append(" AND rules_fts MATCH ?")
            args.add(FtsQuerySanitizer.andOr(query).second)
        }
        system?.trim()?.takeIf { it.isNotEmpty() }?.let {
            sql.append(" AND e.system = ? COLLATE NOCASE")
            args.add(it)
        }
        category?.trim()?.takeIf { it.isNotEmpty() }?.let {
            sql.append(" AND e.category = ? COLLATE NOCASE")
            args.add(it)
        }
        val literals = traits
            .orEmpty()
            .mapNotNull { raw ->
                val cleaned = raw.trim().lowercase().filter { it.isLetterOrDigit() }
                cleaned.takeIf { it.isNotEmpty() }?.let { "'$it'" }
            }
            .distinct()
        if (literals.isNotEmpty()) {
            sql.append(
                " AND EXISTS (SELECT 1 FROM entity_traits AS t " +
                    "WHERE t.entity_id = e.id AND t.trait IN (${literals.joinToString(",")}))",
            )
        }
        minLevel?.let { sql.append(" AND e.level >= ${it.coerceAtLeast(Int.MIN_VALUE)}") }
        maxLevel?.let { sql.append(" AND e.level <= ${it.coerceAtMost(Int.MAX_VALUE)}") }
        if (remasterOnly) {
            sql.append(" AND e.is_remaster = 1")
        }
        sql.append(" ORDER BY ")
        sql.append(if (tokens.isNotEmpty()) BM25 else "e.name")
        sql.append(" LIMIT $safeLimit")
        return withContext(Dispatchers.IO) {
            db.ruleFtsDao().search(SimpleSQLiteQuery(sql.toString(), args.toTypedArray()))
                .map { it.toFtsEntity() }
        }
    }

    suspend fun getEntityWithGraph(
        entityId: String,
        maxEdges: Int = 25,
    ): RuleV2Detail? {
        val id = entityId.trim()
        if (id.isEmpty()) {
            return null
        }
        val edgeLimit = maxEdges.coerceIn(0, MAX_EDGE_LIMIT)
        return withContext(Dispatchers.IO) {
            val dao = db.ruleFtsDao()
            val row = dao.detail(
                SimpleSQLiteQuery(DETAIL_SQL, arrayOf(id)),
            ).firstOrNull() ?: return@withContext null
            val activeCampaign = campaignId ?: "local"
            val override = homebrewRepository?.overrides(activeCampaign)
                ?.firstOrNull {
                    it.targetEntityId == id && it.syncState != "PENDING_DELETE"
                }
            if (override?.overrideMode == "DISABLE") return@withContext null
            if (override?.overrideMode == "REPLACE") {
                val replacement = override.homebrewEntityId?.let { replacementId ->
                    homebrewRepository?.allHomebrew()
                        ?.firstOrNull { it.id == replacementId }
                }
                if (replacement != null) {
                    return@withContext RuleV2Detail(
                        id = replacement.id,
                        system = replacement.system,
                        category = replacement.category,
                        name = replacement.name,
                        sourceBook = replacement.sourceBook,
                        license = replacement.license,
                        isRemaster = replacement.isRemaster == 1,
                        mechanicsJson = replacement.mechanicsJson,
                        rawText = replacement.rawText.ifBlank { replacement.name },
                        traits = runCatching {
                            Json.decodeFromString<List<String>>(replacement.traitsJson)
                        }.getOrDefault(emptyList()),
                        outgoingEdges = emptyList(),
                        incomingEdges = emptyList(),
                    )
                }
            }
            var detailRawText = row.rawText
            var detailSourceBook = row.sourceBook
            if (override?.overrideMode == "PATCH") {
                val patch = runCatching {
                    Json.parseToJsonElement(override.patchJson ?: "{}").jsonObject
                }.getOrNull()
                patch?.get("raw_text")?.toString()?.trim('"')?.let { detailRawText = it }
                patch?.get("source_book")?.toString()?.trim('"')?.let { detailSourceBook = it }
                val note = patch?.get("notes")?.toString()?.trim('"')
                    ?: override.notes.takeIf { it.isNotBlank() }
                if (!note.isNullOrBlank()) {
                    detailRawText = "$detailRawText\n[House Rule: $note]"
                }
            }
            val traitRows = dao.traits(
                SimpleSQLiteQuery(
                    "SELECT t.trait AS trait FROM entity_traits AS t " +
                        "WHERE t.entity_id = ? ORDER BY t.trait LIMIT $edgeLimit",
                    arrayOf(id),
                ),
            )
            val outgoing = dao.outgoingEdges(
                SimpleSQLiteQuery(edgeSql("src_id", edgeLimit), arrayOf(id)),
            ).map { it.toEdge() }
            val incoming = dao.incomingEdges(
                SimpleSQLiteQuery(edgeSql("dst_id", edgeLimit), arrayOf(id)),
            ).map { it.toEdge() }
            RuleV2Detail(
                id = row.id,
                system = row.system,
                category = row.category,
                name = row.name,
                sourceBook = detailSourceBook,
                license = row.license,
                isRemaster = row.isRemaster,
                mechanicsJson = row.mechanicsJson,
                rawText = detailRawText,
                traits = traitRows.map { it.trait },
                outgoingEdges = outgoing,
                incomingEdges = incoming,
            )
        }
    }

    private suspend fun searchTiers(
        query: String,
        system: String?,
        limit: Int,
    ): List<RuleFtsEntity> {
        if (FtsQuerySanitizer.tokens(query).isEmpty()) {
            return emptyList()
        }
        val safeLimit = limit.coerceIn(1, MAX_STRUCTURED_LIMIT)
        val exact = exactHits(query.trim(), system, safeLimit)
        Log.d("RuleRepo", "query=$query system=$system exact=${exact.size}")
        if (exact.isNotEmpty()) {
            return exact.map { it.toFtsEntity() }
        }
        val (andMatch, orMatch) = FtsQuerySanitizer.andOr(query)
        val known = weightedHits(andMatch, orMatch, system, knownSource = true, safeLimit)
        Log.d("RuleRepo", "known=${known.size} match=$andMatch/$orMatch")
        if (known.isNotEmpty()) {
            return known.map { it.toFtsEntity() }
        }
        return weightedHits(andMatch, orMatch, system, knownSource = false, safeLimit)
            .map { it.toFtsEntity() }
    }

    private suspend fun exactHits(
        query: String,
        system: String?,
        limit: Int,
    ): List<RuleV2Hit> =
        withContext(Dispatchers.IO) {
            val sql = StringBuilder(
                "SELECT $ENTITY_HIT_COLUMNS FROM entities AS e " +
                    "WHERE e.name COLLATE NOCASE = ?",
            )
            val args = mutableListOf<Any?>(query)
            if (system != null) {
                sql.append(" AND e.system = ? COLLATE NOCASE")
                args.add(system)
            }
            sql.append(
                " ORDER BY (e.system = '2E' AND e.is_remaster = 1) DESC, " +
                    "(e.source_book != 'Unknown Source') DESC, e.name LIMIT $limit",
            )
            db.ruleFtsDao().search(SimpleSQLiteQuery(sql.toString(), args.toTypedArray()))
        }

    private suspend fun weightedHits(
        andMatch: String,
        orMatch: String,
        system: String?,
        knownSource: Boolean,
        limit: Int,
    ): List<RuleV2Hit> {
        val strict = matchHits(andMatch, system, knownSource, limit)
        if (strict.isNotEmpty() || andMatch == orMatch) {
            return strict
        }
        return matchHits(orMatch, system, knownSource, limit)
    }

    private suspend fun matchHits(
        match: String,
        system: String?,
        knownSource: Boolean,
        limit: Int,
    ): List<RuleV2Hit> =
        withContext(Dispatchers.IO) {
            val sourceClause = if (knownSource) "!=" else "="
            val sql = StringBuilder(
                "SELECT $HIT_COLUMNS FROM rules_fts AS f " +
                    "JOIN entities AS e ON e.rowid = f.rowid " +
                    "WHERE rules_fts MATCH ? AND e.source_book $sourceClause 'Unknown Source'",
            )
            val args = mutableListOf<Any?>(match)
            if (system != null) {
                sql.append(" AND e.system = ? COLLATE NOCASE")
                args.add(system)
            }
            sql.append(" ORDER BY $BM25 LIMIT $limit")
            db.ruleFtsDao().search(SimpleSQLiteQuery(sql.toString(), args.toTypedArray()))
        }

    private suspend fun countMatch(match: String): Int =
        withContext(Dispatchers.IO) {
            db.ruleFtsDao().count(
                SimpleSQLiteQuery(
                    "SELECT COUNT(*) FROM rules_fts AS f " +
                        "JOIN entities AS e ON e.rowid = f.rowid WHERE rules_fts MATCH ?",
                    arrayOf(match),
                ),
            )
        }

    private companion object {
        const val HIT_COLUMNS =
            "f.rowid AS rowId, e.id AS entityId, e.name AS name, e.raw_text AS rawContent, " +
                "e.system AS system, e.category AS category, e.source_book AS sourceBook"
        const val ENTITY_HIT_COLUMNS =
            "e.rowid AS rowId, e.id AS entityId, e.name AS name, e.raw_text AS rawContent, " +
                "e.system AS system, e.category AS category, e.source_book AS sourceBook"
        const val BM25 = "bm25(rules_fts, 1.0, 1.0, 10.0, 1.0, 1.0)"
        const val MAX_STRUCTURED_LIMIT = 200
        const val MAX_EDGE_LIMIT = 200
        const val DETAIL_SQL =
            "SELECT e.id AS id, e.system AS system, e.category AS category, " +
                "e.name AS name, e.source_book AS sourceBook, e.license AS license, " +
                "e.is_remaster AS isRemaster, " +
                "COALESCE(json(e.mechanics_jsonb), '{}') AS mechanicsJson, " +
                "e.raw_text AS rawText " +
                "FROM entities AS e WHERE e.id = ?"

        fun edgeSql(column: String, limit: Int): String =
            "SELECT g.rel_type AS relType, g.dst_id AS dstId, g.dst_raw AS dstRaw " +
                "FROM entity_edges AS g WHERE g.$column = ? ORDER BY g.id LIMIT $limit"
    }
}
