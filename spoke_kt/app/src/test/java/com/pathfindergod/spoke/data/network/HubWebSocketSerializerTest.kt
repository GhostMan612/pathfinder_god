// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.data.network

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class HubWebSocketSerializerTest {
    private val json = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
        encodeDefaults = true
    }

    @Test
    fun `turn request carries snake case opt in flag on the wire`() {
        val encoded = json.encodeToString(
            StreamTurnRequest.serializer(),
            StreamTurnRequest(
                campaignId = 1,
                action = "I attempt a stealth check",
                supportsProcessors = true,
            ),
        )
        assertTrue(encoded.contains("\"supports_processors\":true"))
        assertTrue(encoded.contains("\"campaign_id\":1"))
    }

    @Test
    fun `default turn request does not opt in`() {
        val encoded = json.encodeToString(
            StreamTurnRequest.serializer(),
            StreamTurnRequest(campaignId = 1, action = "I look around"),
        )
        assertTrue(encoded.contains("\"supports_processors\":false"))
    }

    @Test
    fun `processor state frame deserializes snake case fields`() {
        val frame = """
            {"type":"processor_state","schema_version":1,"resume_token":"tok",
             "resume_kind":"skill_check","payload":{"options":[{"skill":"Stealth","dc":12}]}}
        """.trimIndent()
        val event = json.decodeFromString(StreamEvent.serializer(), frame)
        assertEquals("processor_state", event.type)
        assertEquals(1, event.schemaVersion)
        assertEquals("tok", event.resumeToken)
        assertEquals("skill_check", event.resumeKind)
        assertTrue(event.payload.containsKey("options"))
    }

    @Test
    fun `resume request serializes literal snake case keys`() {
        val encoded = json.encodeToString(
            StreamResumeRequest.serializer(),
            StreamResumeRequest(
                resumeToken = "tok",
                resumeKind = "spell_slot",
                payload = mapOf("slot_rank" to JsonPrimitive(2)),
            ),
        )
        assertTrue(encoded.contains("\"schema_version\":1"))
        assertTrue(encoded.contains("\"resume_token\":\"tok\""))
        assertTrue(encoded.contains("\"resume_kind\":\"spell_slot\""))
        assertTrue(encoded.contains("\"slot_rank\":2"))
    }

    @Test
    fun `resume error code and unknown fields are tolerated`() {
        val frame = """
            {"type":"resume_error","code":"invalid_resume","message":"rejected",
             "resume_kind":"future_kind","extra_field":1}
        """.trimIndent()
        val event = json.decodeFromString(StreamEvent.serializer(), frame)
        assertEquals("resume_error", event.type)
        assertEquals("invalid_resume", event.code)
        assertEquals("future_kind", event.resumeKind)
    }
}
