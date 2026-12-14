// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.viewmodel

import com.pathfindergod.spoke.R
import com.pathfindergod.spoke.data.network.AskRequest
import com.pathfindergod.spoke.data.network.AskResponse
import com.pathfindergod.spoke.data.network.BuildCharacterRequest
import com.pathfindergod.spoke.data.network.BuildCharacterResponse
import com.pathfindergod.spoke.data.network.CombatSceneRequest
import com.pathfindergod.spoke.data.network.CombatSceneResponse
import com.pathfindergod.spoke.data.network.CreateCampaignRequest
import com.pathfindergod.spoke.data.network.CreateCampaignResponse
import com.pathfindergod.spoke.data.network.EncounterRequest
import com.pathfindergod.spoke.data.network.EncounterResponse
import com.pathfindergod.spoke.data.network.EndTurnRequest
import com.pathfindergod.spoke.data.network.EndTurnResponse
import com.pathfindergod.spoke.data.network.GenerateRequest
import com.pathfindergod.spoke.data.network.GmProcessorStreamSource
import com.pathfindergod.spoke.data.network.GmResumeSink
import com.pathfindergod.spoke.data.network.GmStreamSource
import com.pathfindergod.spoke.data.network.HubApi
import com.pathfindergod.spoke.data.network.HubCampaignSummary
import com.pathfindergod.spoke.data.network.LootResponse
import com.pathfindergod.spoke.data.network.MapGenerateResponse
import com.pathfindergod.spoke.data.network.MapRequest
import com.pathfindergod.spoke.data.network.PartySyncRequest
import com.pathfindergod.spoke.data.network.PartySyncResponse
import com.pathfindergod.spoke.data.network.SoloStateResponse
import com.pathfindergod.spoke.data.network.StreamEvent
import com.pathfindergod.spoke.data.network.StreamResumeRequest
import com.pathfindergod.spoke.data.network.StrikeRequest
import com.pathfindergod.spoke.data.network.StrikeResponse
import com.pathfindergod.spoke.data.network.SummarizeRequest
import com.pathfindergod.spoke.data.network.SummarizeResponse
import com.pathfindergod.spoke.data.network.TurnRequest
import com.pathfindergod.spoke.data.network.TurnResponse
import com.pathfindergod.spoke.ui.strings.UiText
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GmChatViewModelTest {

    private open class FakeHubApi : com.pathfindergod.spoke.data.network.FakeHubApiBase() {
        var lastAskRequest: AskRequest? = null
        var lastTurnRequest: TurnRequest? = null

        override suspend fun ask(request: AskRequest): AskResponse {
            lastAskRequest = request
            return AskResponse(
                answer = "Flanking makes the foe off-guard.",
                backend = "ollama",
                mode = "campaign",
                edition = request.edition,
                sources = listOf(
                    mapOf(
                        "source_book" to JsonPrimitive("Player Core"),
                        "name" to JsonPrimitive("Flanking"),
                    ),
                ),
            )
        }

        override suspend fun createSoloCampaign(request: CreateCampaignRequest): CreateCampaignResponse =
            CreateCampaignResponse(
                campaignId = 1,
                name = request.name,
                edition = request.edition,
                openingNarration = "Welcome to SAMPLE CRYPT.",
            )

        override suspend fun takeSoloTurn(campaignId: Int, request: TurnRequest): TurnResponse {
            lastTurnRequest = request
            return TurnResponse(
                campaignId = campaignId,
                turnNum = 2,
                narration = "REST fallback resolved the turn.",
                diceRolls = listOf(
                    mapOf(
                        "notation" to JsonPrimitive("d20"),
                        "rolls" to JsonArray(listOf(JsonPrimitive(15))),
                        "total" to JsonPrimitive(18),
                    ),
                ),
                hpChanges = listOf(
                    mapOf(
                        "name" to JsonPrimitive("SAMPLE GOBLIN"),
                        "hp" to JsonPrimitive(4),
                        "max_hp" to JsonPrimitive(12),
                        "damage" to JsonPrimitive(8),
                    ),
                ),
                conditions = emptyList(),
                location = "SAMPLE CRYPT",
                phase = "combat",
                round = 2,
                activeCombatant = "SAMPLE HERO",
                choices = listOf("Press the attack", "Step back"),
                seed = request.seed ?: 99,
                source = "fallback",
                kind = "attack",
            )
        }

        override suspend fun getSoloState(campaignId: Int): SoloStateResponse =
            SoloStateResponse(
                campaignId = campaignId,
                name = "SAMPLE CAMPAIGN",
                edition = "2e",
                phase = "combat",
                round = 3,
                location = "SAMPLE CRYPT",
                activeCombatantId = 10,
                combatants = listOf(
                    mapOf(
                        "id" to JsonPrimitive(10),
                        "name" to JsonPrimitive("SAMPLE HERO"),
                        "conditions" to JsonArray(
                            listOf(
                                JsonObject(
                                    mapOf(
                                        "name" to JsonPrimitive("frightened"),
                                        "value" to JsonPrimitive(1),
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            )

        override suspend fun resolveStrike(request: StrikeRequest): StrikeResponse =
            throw UnsupportedOperationException()

        override suspend fun setCombatScene(request: CombatSceneRequest): CombatSceneResponse =
            throw UnsupportedOperationException()

        override suspend fun endTurn(request: EndTurnRequest): EndTurnResponse =
            throw UnsupportedOperationException()

        override suspend fun generateLoot(request: GenerateRequest): LootResponse =
            throw UnsupportedOperationException()

        override suspend fun generateMap(request: MapRequest): MapGenerateResponse =
            throw UnsupportedOperationException()

        override suspend fun generateCharacter(request: BuildCharacterRequest): BuildCharacterResponse =
            throw UnsupportedOperationException()

        override suspend fun summarizeSession(request: SummarizeRequest): SummarizeResponse =
            throw UnsupportedOperationException()

        override suspend fun generateEncounter(request: EncounterRequest): EncounterResponse =
            throw UnsupportedOperationException()

        override suspend fun syncPartyMember(campaignId: Int, request: PartySyncRequest): PartySyncResponse =
            throw UnsupportedOperationException()

        override suspend fun getCampaignParty(campaignId: Int): List<Map<String, JsonElement>> =
            throw UnsupportedOperationException()

        override suspend fun listCampaigns(): List<HubCampaignSummary> =
            throw UnsupportedOperationException()
    }

    private class FakeResumeSink : GmResumeSink {
        val sent = mutableListOf<StreamResumeRequest>()
        var closeCalls = 0

        override fun sendResume(request: StreamResumeRequest): Boolean {
            sent.add(request)
            return true
        }

        override fun close(code: Int, reason: String) {
            closeCalls++
        }
    }

    private class FakeProcessorStream(
        private val events: List<StreamEvent>,
        private val gate: CompletableDeferred<Unit>? = null,
    ) : GmProcessorStreamSource {
        var supportsProcessors = false

        override fun streamTurn(
            url: String,
            campaignId: Int,
            action: String,
            actor: String,
            seed: Int?,
        ): Flow<StreamEvent> = streamTurn(url, campaignId, action, actor, seed, false)

        override fun streamTurn(
            url: String,
            campaignId: Int,
            action: String,
            actor: String,
            seed: Int?,
            supportsProcessors: Boolean,
        ): Flow<StreamEvent> {
            this.supportsProcessors = supportsProcessors
            return flow {
                events.forEach { event ->
                    if (event.type == "end" && gate != null) gate.await()
                    emit(event)
                }
            }
        }
    }

    private fun processorEvent(): StreamEvent = StreamEvent(
        type = "processor_state",
        resumeToken = "tok",
        resumeKind = "skill_check",
        payload = mapOf(
            "prompt" to JsonPrimitive("Choose a skill"),
            "options" to JsonArray(
                listOf(
                    JsonObject(
                        mapOf(
                            "skill" to JsonPrimitive("Stealth"),
                            "dc" to JsonPrimitive(12),
                        ),
                    ),
                ),
            ),
        ),
    )

    private fun processorResult(): TurnResponse = TurnResponse(
        campaignId = 1,
        turnNum = 1,
        narration = "You slip past the guard.",
        diceRolls = emptyList(),
        hpChanges = emptyList(),
        conditions = emptyList(),
        location = "SAMPLE HALL",
        phase = "exploration",
        round = 1,
        activeCombatant = null,
        choices = emptyList(),
        seed = 42,
        source = "llm",
        kind = "skill",
    )

    @Test
    fun `ask populates answer backend and sources from POST ask`() {
        val api = FakeHubApi()
        val stream = GmStreamSource { _, _, _, _, _ -> flowOf() }
        val vm = GmChatViewModel(
            api = api,
            streamClient = stream,
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.ask("How does flanking work?", edition = "2e")

        val state = vm.state.value
        assertFalse(state.isBusy)
        assertNull(state.error)
        assertEquals(1, state.entries.size)
        val entry = state.entries.single()
        assertTrue(entry.isAsk)
        assertEquals("How does flanking work?", entry.prompt)
        assertEquals("Flanking makes the foe off-guard.", entry.narration)
        assertEquals("ollama", entry.backend)
        assertEquals(listOf("Player Core - Flanking"), entry.sources)
    }

    @Test
    fun `takeTurn streams dice hp conditions narration and final state over websocket`() {
        val api = FakeHubApi()
        val finalResult = TurnResponse(
            campaignId = 1,
            turnNum = 1,
            narration = "You strike SAMPLE GOBLIN. It reels backward.",
            diceRolls = listOf(
                mapOf(
                    "notation" to JsonPrimitive("d20"),
                    "rolls" to JsonArray(listOf(JsonPrimitive(17))),
                    "total" to JsonPrimitive(21),
                ),
            ),
            hpChanges = listOf(
                mapOf(
                    "name" to JsonPrimitive("SAMPLE GOBLIN"),
                    "hp" to JsonPrimitive(6),
                    "max_hp" to JsonPrimitive(12),
                    "damage" to JsonPrimitive(6),
                ),
            ),
            conditions = listOf(
                mapOf(
                    "combatant" to JsonPrimitive("SAMPLE GOBLIN"),
                    "name" to JsonPrimitive("off-guard"),
                    "value" to JsonPrimitive(1),
                ),
            ),
            location = "SAMPLE HALL",
            phase = "combat",
            round = 1,
            activeCombatant = "SAMPLE HERO",
            choices = listOf("Strike again", "Raise shield", "Step away"),
            seed = 42,
            source = "llm",
            kind = "attack",
        )
        val stream = GmStreamSource { _, campaignId, _, _, _ ->
            flowOf(
                StreamEvent(
                    type = "start",
                    campaignId = campaignId,
                    turnNum = 1,
                    phase = "combat",
                    round = 1,
                ),
                StreamEvent(
                    type = "dice",
                    diceRolls = finalResult.diceRolls,
                ),
                StreamEvent(
                    type = "hp",
                    hpChanges = finalResult.hpChanges,
                ),
                StreamEvent(
                    type = "conditions",
                    conditions = finalResult.conditions,
                ),
                StreamEvent(
                    type = "narration",
                    text = "You strike SAMPLE GOBLIN. ",
                ),
                StreamEvent(
                    type = "narration",
                    text = "It reels backward.",
                ),
                StreamEvent(
                    type = "end",
                    result = finalResult,
                ),
            )
        }
        val vm = GmChatViewModel(
            api = api,
            streamClient = stream,
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I strike SAMPLE GOBLIN", seed = 42)

        val state = vm.state.value
        assertFalse(state.isBusy)
        assertNull(state.error)
        assertNull(api.lastTurnRequest)
        assertEquals("combat", state.campaignState.phase)
        assertEquals(1, state.campaignState.round)
        assertEquals("SAMPLE HALL", state.campaignState.location)
        assertEquals("SAMPLE HERO", state.campaignState.activeCombatant)
        assertEquals(listOf("Strike again", "Raise shield", "Step away"), state.activeChoices)

        val entry = state.entries.single()
        assertEquals(1, entry.turnNum)
        assertEquals("You strike SAMPLE GOBLIN. It reels backward.", entry.narration)
        assertEquals(21, entry.diceRolls.single().total)
        assertEquals("SAMPLE GOBLIN", entry.hpChanges.single().name)
        assertEquals(6, entry.hpChanges.single().deltaAmount)
        assertFalse(entry.hpChanges.single().isHeal)
        assertEquals("off-guard", entry.conditions.single().name)
    }

    @Test
    fun `takeTurn falls back to REST takeSoloTurn when websocket fails`() {
        val api = FakeHubApi()
        val failingStream = GmStreamSource { _, _, _, _, _ ->
            flow<StreamEvent> {
                throw IllegalStateException("socket closed")
            }
        }
        val vm = GmChatViewModel(
            api = api,
            streamClient = failingStream,
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I attack SAMPLE GOBLIN", seed = 99)

        val state = vm.state.value
        assertFalse(state.isBusy)
        assertNull(state.error)
        assertEquals("I attack SAMPLE GOBLIN", api.lastTurnRequest?.action)
        val entry = state.entries.single()
        assertEquals(2, entry.turnNum)
        assertEquals("REST fallback resolved the turn.", entry.narration)
        assertEquals(18, entry.diceRolls.single().total)
        assertEquals(8, entry.hpChanges.single().deltaAmount)
        assertEquals(listOf("Press the attack", "Step back"), state.activeChoices)
    }

    @Test
    fun `opted in turn exposes a processor and submit sends a typed resume`() {
        val api = FakeHubApi()
        val result = TurnResponse(
            campaignId = 1,
            turnNum = 1,
            narration = "You slip past the guard.",
            diceRolls = emptyList(),
            hpChanges = emptyList(),
            conditions = emptyList(),
            location = "SAMPLE HALL",
            phase = "exploration",
            round = 1,
            activeCombatant = null,
            choices = emptyList(),
            seed = 42,
            source = "llm",
            kind = "skill",
        )
        val gate = CompletableDeferred<Unit>()
        val stream = FakeProcessorStream(
            listOf(
                StreamEvent(type = "start", turnNum = 1),
                processorEvent(),
                StreamEvent(type = "end", result = result),
            ),
            gate,
        )
        val sink = FakeResumeSink()
        val vm = GmChatViewModel(
            api = api,
            streamClient = stream,
            resumeSink = sink,
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I attempt a stealth check", seed = 42)

        assertTrue(stream.supportsProcessors)
        val pending = vm.state.value.pendingProcessor
        assertTrue(pending != null)
        assertEquals("skill_check", pending!!.kind)
        assertEquals("Stealth DC 12", pending.options.single().label)
        assertTrue(vm.state.value.isBusy)

        vm.submitProcessor(0)

        assertEquals(1, sink.sent.size)
        assertEquals("tok", sink.sent.single().resumeToken)
        assertEquals("skill_check", sink.sent.single().resumeKind)
        assertEquals(JsonPrimitive("Stealth"), sink.sent.single().payload["skill"])
        assertEquals(JsonPrimitive(12), sink.sent.single().payload["dc"])
        gate.complete(Unit)
        assertFalse(vm.state.value.isBusy)
        assertNull(vm.state.value.pendingProcessor)
        assertNull(api.lastTurnRequest)
    }

    @Test
    fun `timeout error keeps socket open and applies the following end state`() {
        val result = TurnResponse(
            campaignId = 1,
            turnNum = 1,
            narration = "Fallback narration.",
            diceRolls = emptyList(),
            hpChanges = emptyList(),
            conditions = emptyList(),
            location = "SAMPLE HALL",
            phase = "exploration",
            round = 1,
            activeCombatant = null,
            choices = emptyList(),
            seed = 42,
            source = "fallback",
            kind = "skill",
        )
        val stream = FakeProcessorStream(
            listOf(
                StreamEvent(type = "start", turnNum = 1),
                processorEvent(),
                StreamEvent(type = "resume_error", code = "timeout", message = "Resume timed out."),
                StreamEvent(type = "end", result = result),
            ),
        )
        val sink = FakeResumeSink()
        val vm = GmChatViewModel(
            api = FakeHubApi(),
            streamClient = stream,
            resumeSink = sink,
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I attempt a stealth check", seed = 42)

        assertFalse(vm.state.value.isBusy)
        assertNull(vm.state.value.pendingProcessor)
        assertNull(vm.state.value.error)
        assertEquals(0, sink.closeCalls)
        assertEquals("Fallback narration.", vm.state.value.entries.single().narration)
    }

    @Test
    fun `invalid resume error closes the socket and clears pending state`() {
        val stream = FakeProcessorStream(
            listOf(
                StreamEvent(type = "start", turnNum = 1),
                processorEvent(),
                StreamEvent(
                    type = "resume_error",
                    code = "invalid_resume",
                    message = "Invalid resume token.",
                ),
            ),
        )
        val sink = FakeResumeSink()
        val vm = GmChatViewModel(
            api = FakeHubApi(),
            streamClient = stream,
            resumeSink = sink,
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I attempt a stealth check", seed = 42)

        assertFalse(vm.state.value.isBusy)
        assertNull(vm.state.value.pendingProcessor)
        assertTrue(vm.state.value.error != null)
        assertEquals(1, sink.closeCalls)
    }

    @Test
    fun `opted in socket drop before processor state does not call REST fallback`() {
        val api = FakeHubApi()
        val stream = object : GmProcessorStreamSource {
            override fun streamTurn(
                url: String,
                campaignId: Int,
                action: String,
                actor: String,
                seed: Int?,
            ): Flow<StreamEvent> = flow { throw IllegalStateException("closed") }

            override fun streamTurn(
                url: String,
                campaignId: Int,
                action: String,
                actor: String,
                seed: Int?,
                supportsProcessors: Boolean,
            ): Flow<StreamEvent> = flow {
                emit(StreamEvent(type = "start", turnNum = 1))
                throw IllegalStateException("socket closed")
            }
        }
        val vm = GmChatViewModel(
            api = api,
            streamClient = stream,
            resumeSink = FakeResumeSink(),
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I attempt a stealth check", seed = 42)

        assertNull(api.lastTurnRequest)
        assertFalse(vm.state.value.isBusy)
        assertTrue(vm.state.value.error != null)
    }

    @Test
    fun `cancelled websocket stream does not fall through to REST takeSoloTurn`() {
        val api = FakeHubApi()
        val stream = object : GmProcessorStreamSource {
            override fun streamTurn(
                url: String,
                campaignId: Int,
                action: String,
                actor: String,
                seed: Int?,
            ): Flow<StreamEvent> = flow { throw CancellationException("turn cancelled") }

            override fun streamTurn(
                url: String,
                campaignId: Int,
                action: String,
                actor: String,
                seed: Int?,
                supportsProcessors: Boolean,
            ): Flow<StreamEvent> = flow {
                emit(StreamEvent(type = "start", turnNum = 1))
                throw CancellationException("turn cancelled")
            }
        }
        val vm = GmChatViewModel(
            api = api,
            streamClient = stream,
            resumeSink = FakeResumeSink(),
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I attempt a stealth check", seed = 42)

        // The turn was already submitted over the socket; a REST retry here
        // would submit a second turn. Cancellation must escape takeTurn
        // instead of landing in the REST fallback.
        assertNull(api.lastTurnRequest)
        assertTrue(vm.state.value.entries.single().narration.isBlank())
    }

    @Test
    fun `cancelProcessor closes the sink and clears the pending processor`() {
        val api = FakeHubApi()
        val gate = CompletableDeferred<Unit>()
        val stream = FakeProcessorStream(
            listOf(
                StreamEvent(type = "start", turnNum = 1),
                processorEvent(),
                StreamEvent(type = "end", result = processorResult()),
            ),
            gate,
        )
        val sink = FakeResumeSink()
        val vm = GmChatViewModel(
            api = api,
            streamClient = stream,
            resumeSink = sink,
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I attempt a stealth check", seed = 42)

        assertTrue(vm.state.value.pendingProcessor != null)
        assertTrue(vm.state.value.isBusy)

        vm.cancelProcessor()

        assertNull(vm.state.value.pendingProcessor)
        assertEquals(1, sink.closeCalls)
        assertEquals(0, sink.sent.size)

        gate.complete(Unit)
        assertFalse(vm.state.value.isBusy)
        assertNull(vm.state.value.pendingProcessor)
        assertNull(api.lastTurnRequest)
    }

    @Test
    fun `status frame keeps the turn busy then end clears the thinking state`() {
        val stream = FakeProcessorStream(
            listOf(
                StreamEvent(type = "start", turnNum = 1),
                StreamEvent(type = "status"),
                StreamEvent(type = "end", result = processorResult()),
            ),
        )
        val vm = GmChatViewModel(
            api = FakeHubApi(),
            streamClient = stream,
            resumeSink = FakeResumeSink(),
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I attempt a stealth check", seed = 42)

        assertFalse(vm.state.value.isBusy)
        assertFalse(vm.state.value.isThinking)
        assertNull(vm.state.value.error)
        assertEquals("You slip past the guard.", vm.state.value.entries.single().narration)
    }

    @Test
    fun `socket drop after status reports the slow hub message`() {
        val api = FakeHubApi()
        val stream = object : GmProcessorStreamSource {
            override fun streamTurn(
                url: String,
                campaignId: Int,
                action: String,
                actor: String,
                seed: Int?,
            ): Flow<StreamEvent> = flow { throw IllegalStateException("closed") }

            override fun streamTurn(
                url: String,
                campaignId: Int,
                action: String,
                actor: String,
                seed: Int?,
                supportsProcessors: Boolean,
            ): Flow<StreamEvent> = flow {
                emit(StreamEvent(type = "start", turnNum = 1))
                emit(StreamEvent(type = "status"))
                throw IllegalStateException("socket closed")
            }
        }
        val vm = GmChatViewModel(
            api = api,
            streamClient = stream,
            resumeSink = FakeResumeSink(),
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I attempt a stealth check", seed = 42)

        val error = vm.state.value.error
        assertTrue(error is UiText.Resource)
        assertEquals(R.string.gm_slow_hub, (error as UiText.Resource).resId)
        assertNull(api.lastTurnRequest)
        assertFalse(vm.state.value.isBusy)
    }

    @Test
    fun `socket drop before status keeps the generic unreachable message`() {
        val stream = object : GmProcessorStreamSource {
            override fun streamTurn(
                url: String,
                campaignId: Int,
                action: String,
                actor: String,
                seed: Int?,
            ): Flow<StreamEvent> = flow { throw IllegalStateException("closed") }

            override fun streamTurn(
                url: String,
                campaignId: Int,
                action: String,
                actor: String,
                seed: Int?,
                supportsProcessors: Boolean,
            ): Flow<StreamEvent> = flow {
                emit(StreamEvent(type = "start", turnNum = 1))
                throw IllegalStateException("socket closed")
            }
        }
        val vm = GmChatViewModel(
            api = FakeHubApi(),
            streamClient = stream,
            resumeSink = FakeResumeSink(),
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.takeTurn("I attempt a stealth check", seed = 42)

        val error = vm.state.value.error
        assertTrue(error is UiText.Resource)
        assertEquals(R.string.gm_chat_failed, (error as UiText.Resource).resId)
    }

    @Test
    fun `refreshCampaignState updates phase round location and conditions`() {
        val api = FakeHubApi()
        val stream = GmStreamSource { _, _, _, _, _ -> flowOf() }
        val vm = GmChatViewModel(
            api = api,
            streamClient = stream,
            streamUrlProvider = { "ws://127.0.0.1:8000/stream" },
            dispatcher = Dispatchers.Unconfined,
        )

        vm.refreshCampaignState(1)

        val campaign = vm.state.value.campaignState
        assertEquals("SAMPLE CAMPAIGN", campaign.name)
        assertEquals("combat", campaign.phase)
        assertEquals(3, campaign.round)
        assertEquals("SAMPLE CRYPT", campaign.location)
        assertEquals("SAMPLE HERO", campaign.activeCombatant)
        assertEquals("frightened", campaign.conditions.single().name)
        assertEquals(1, campaign.conditions.single().value)
    }
}
