// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.data.repository

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class FtsSanitizerTest {
    private val quotedLiteral = Regex("\"([^\"]*)\"")

    private fun assertNoMultiWordLiteral(query: String) {
        quotedLiteral.findAll(query).forEach { match ->
            assertFalse(
                "multi-word literal in: $query",
                match.groupValues[1].any { it.isWhitespace() },
            )
        }
    }

    @Test
    fun sanitizeNeverEmitsMultiWordQuotedPhrase() {
        val inputs = listOf(
            "acid splash",
            "monk's feats",
            "cost 1,000 gp",
            "d20 minus 5",
            "fire AND ice OR acid",
            "  leading   spaces  ",
        )
        inputs.forEach { input ->
            val out = FtsQuerySanitizer.sanitize(input)
            assertNoMultiWordLiteral(out)
        }
        assertEquals("\"acid\" OR \"splash\"", FtsQuerySanitizer.sanitize("acid splash"))
    }

    @Test
    fun sanitizeStripsSpecialCharactersAndOperators() {
        val raw = "monk's feats (d20) * - + : \"acid splash\" 1,000"
        assertEquals(
            listOf("monk", "s", "feats", "d20", "acid", "splash", "1", "000"),
            FtsQuerySanitizer.tokens(raw),
        )
        assertEquals(
            "\"monk\" OR \"s\" OR \"feats\" OR \"d20\" OR \"acid\" OR \"splash\" OR \"1\" OR \"000\"",
            FtsQuerySanitizer.sanitize(raw),
        )
        assertEquals("\"\"", FtsQuerySanitizer.sanitize("* : - \""))
    }

    @Test
    fun andOrGeneratesStrictAndFallbackForms() {
        assertEquals(
            "\"acid\" AND \"splash\"" to "\"acid\" OR \"splash\"",
            FtsQuerySanitizer.andOr("acid splash"),
        )
        assertEquals(
            "\"fire\"" to "\"fire\"",
            FtsQuerySanitizer.andOr("fire"),
        )
        assertEquals("\"\"" to "\"\"", FtsQuerySanitizer.andOr("***"))
        val (andForm, orForm) = FtsQuerySanitizer.andOr("monk's feats")
        assertNoMultiWordLiteral(andForm)
        assertNoMultiWordLiteral(orForm)
    }

    @Test
    fun sanitizeCapsTokenCount() {
        val raw = List(FtsQuerySanitizer.MAX_TOKENS + 10) { "token$it" }.joinToString(" ")
        assertEquals(FtsQuerySanitizer.MAX_TOKENS, FtsQuerySanitizer.tokens(raw).size)
        assertEquals(FtsQuerySanitizer.MAX_TOKENS, FtsQuerySanitizer.sanitize(raw).count { it == '"' } / 2)
    }
}
