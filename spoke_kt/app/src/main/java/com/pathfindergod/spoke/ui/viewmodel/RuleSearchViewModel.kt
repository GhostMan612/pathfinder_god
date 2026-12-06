// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.viewmodel

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.pathfindergod.spoke.data.local.ParsedRuleMechanics
import com.pathfindergod.spoke.data.local.RuleDetailSource
import com.pathfindergod.spoke.data.local.RuleEntityWithGraph
import com.pathfindergod.spoke.data.local.RuleFtsEntity
import com.pathfindergod.spoke.data.local.RuleMechanicsParser
import com.pathfindergod.spoke.data.local.RuleOrigin
import com.pathfindergod.spoke.data.repository.HomebrewRepository
import com.pathfindergod.spoke.data.repository.RuleRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject

enum class RuleOriginFilter { ALL, HOMEBREW }

data class HomebrewEditorState(
    val id: String = "",
    val name: String = "",
    val system: String = "2E",
    val category: String = "spell",
    val level: String = "",
    val rarity: String = "common",
    val traits: String = "",
    val rawText: String = "",
    val isNew: Boolean = true,
    val targetEntityId: String? = null,
    val mode: String = "PATCH",
)

data class RuleSearchUiState(
    val query: String = "",
    val results: List<RuleFtsEntity> = emptyList(),
    val isLoading: Boolean = false,
    val campaignId: String = "local",
    val originFilter: RuleOriginFilter = RuleOriginFilter.ALL,
    val showDisabled: Boolean = false,
    val pendingSyncCount: Int = 0,
    val syncStatus: String? = null,
    val editorState: HomebrewEditorState? = null,
)

data class RuleDetailUiState(
    val selectedEntity: RuleEntityWithGraph? = null,
    val parsedMechanics: ParsedRuleMechanics? = null,
    val navigationStack: List<String> = emptyList(),
    val isLoadingDetail: Boolean = false,
    val detailError: String? = null,
)

object RuleDetailNavigation {
    fun push(stack: List<String>, currentId: String?): List<String> =
        if (currentId.isNullOrBlank()) stack else stack + currentId

    fun pop(stack: List<String>): Pair<String?, List<String>> =
        if (stack.isEmpty()) null to emptyList() else stack.last() to stack.dropLast(1)
}

class RuleSearchViewModel(
    private val repository: RuleRepository? = null,
    private val detailSource: RuleDetailSource? = null,
    private val homebrewRepository: HomebrewRepository? = null,
) : ViewModel() {
    private val _state = MutableStateFlow(RuleSearchUiState())
    val state: StateFlow<RuleSearchUiState> = _state.asStateFlow()

    private val _detailState = MutableStateFlow(RuleDetailUiState())
    val detailState: StateFlow<RuleDetailUiState> = _detailState.asStateFlow()

    private var searchJob: Job? = null
    private var detailJob: Job? = null
    private var lastQuery: String = ""
    private var lastSystem: String? = null

    private val loader: RuleDetailSource?
        get() = detailSource ?: repository

    fun search(query: String, system: String? = null, limit: Int = 25) =
        dispatch(query, system, limit, SEARCH_DEBOUNCE_MS)

    fun searchNow(query: String, system: String? = null, limit: Int = 25) =
        dispatch(query, system, limit, 0L)

    fun setOriginFilter(filter: RuleOriginFilter) {
        _state.value = _state.value.copy(originFilter = filter)
        refresh()
    }

    fun toggleShowDisabled() {
        _state.value = _state.value.copy(showDisabled = !_state.value.showDisabled)
        refresh()
    }

    fun openHomebrewEditor(seed: HomebrewEditorState = HomebrewEditorState()) {
        _state.value = _state.value.copy(editorState = seed)
    }

    fun closeHomebrewEditor() {
        _state.value = _state.value.copy(editorState = null)
    }

    fun saveHomebrew(editor: HomebrewEditorState) {
        val repo = homebrewRepository ?: return
        viewModelScope.launch {
            try {
                val traits = editor.traits.split(',')
                    .map { it.trim() }
                    .filter { it.isNotEmpty() }
                val level = editor.level.toIntOrNull()
                repo.upsertHomebrew(
                    id = editor.id,
                    system = editor.system.uppercase(),
                    category = editor.category.lowercase(),
                    name = editor.name,
                    level = level,
                    rarity = editor.rarity.lowercase(),
                    sourceBook = "Homebrew",
                    license = "HOMEBREW",
                    isRemaster = 1,
                    mechanicsJson = "{}",
                    rawText = editor.rawText,
                    traits = traits,
                )
                _state.value = _state.value.copy(
                    editorState = null,
                    pendingSyncCount = repo.pendingCount(),
                    syncStatus = "Homebrew saved offline",
                )
                refresh()
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w("RuleSearch", "homebrew save failed", e)
                _state.value = _state.value.copy(syncStatus = "Homebrew save failed")
            }
        }
    }

    fun deleteHomebrew(id: String) {
        val repo = homebrewRepository ?: return
        viewModelScope.launch {
            try {
                repo.deleteHomebrew(id)
                _state.value = _state.value.copy(
                    pendingSyncCount = repo.pendingCount(),
                    syncStatus = "Homebrew deleted offline",
                    editorState = null,
                )
                closeEntityDetail()
                refresh()
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w("RuleSearch", "homebrew delete failed", e)
            }
        }
    }

    fun applyPatchOverride(entityId: String, patchJson: String, notes: String) {
        applyOverride(entityId, "PATCH", null, patchJson, notes)
    }

    fun applyReplaceOverride(entityId: String, homebrewEntityId: String) {
        applyOverride(entityId, "REPLACE", homebrewEntityId, null, "")
    }

    fun disableCoreRule(entityId: String) {
        applyOverride(entityId, "DISABLE", null, null, "")
    }

    fun restoreCoreRule(entityId: String) {
        val repo = homebrewRepository ?: return
        viewModelScope.launch {
            try {
                repo.deleteOverride(_state.value.campaignId, entityId)
                _state.value = _state.value.copy(
                    pendingSyncCount = repo.pendingCount(),
                    syncStatus = "Core rule restored",
                )
                refresh()
                _detailState.value.selectedEntity?.id?.let { openEntityDetail(it) }
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w("RuleSearch", "override removal failed", e)
            }
        }
    }

    fun triggerHomebrewSync() {
        val repo = homebrewRepository ?: return
        viewModelScope.launch {
            val result = repo.syncWithHub(_state.value.campaignId)
            _state.value = _state.value.copy(
                pendingSyncCount = repo.pendingCount(),
                syncStatus = "Sync: ${result.pushed} pushed, ${result.pulled} pulled" +
                    if (result.errors.isNotEmpty()) " (${result.errors.size} errors)" else "",
            )
            refresh()
        }
    }

    private fun applyOverride(
        entityId: String,
        mode: String,
        homebrewEntityId: String?,
        patchJson: String?,
        notes: String,
    ) {
        val repo = homebrewRepository ?: return
        viewModelScope.launch {
            try {
                repo.upsertOverride(
                    campaignId = _state.value.campaignId,
                    targetEntityId = entityId,
                    mode = mode,
                    homebrewEntityId = homebrewEntityId,
                    patchJson = patchJson,
                    notes = notes,
                )
                _state.value = _state.value.copy(
                    pendingSyncCount = repo.pendingCount(),
                    syncStatus = "House rule saved offline",
                )
                refresh()
                openEntityDetail(entityId)
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w("RuleSearch", "override save failed", e)
            }
        }
    }

    fun clear() {
        searchJob?.cancel()
        closeEntityDetail()
        _state.value = RuleSearchUiState()
    }

    fun openEntityDetail(entityId: String) {
        val stack = RuleDetailNavigation.push(
            _detailState.value.navigationStack,
            _detailState.value.selectedEntity?.id,
        )
        loadDetail(entityId, stack)
    }

    fun navigateBackDetail() {
        val (target, remaining) = RuleDetailNavigation.pop(_detailState.value.navigationStack)
        if (target == null) {
            closeEntityDetail()
            return
        }
        loadDetail(target, remaining)
    }

    fun closeEntityDetail() {
        detailJob?.cancel()
        _detailState.value = RuleDetailUiState()
    }

    private fun loadDetail(entityId: String, stack: List<String>) {
        detailJob?.cancel()
        _detailState.value = _detailState.value.copy(
            navigationStack = stack,
            isLoadingDetail = true,
            detailError = null,
        )
        detailJob = viewModelScope.launch {
            try {
                val detail = loader?.load(entityId, MAX_DETAIL_EDGES)
                if (detail == null) {
                    _detailState.value = _detailState.value.copy(
                        isLoadingDetail = false,
                        detailError = "Rule not found",
                    )
                } else {
                    _detailState.value = RuleDetailUiState(
                        selectedEntity = detail,
                        parsedMechanics = RuleMechanicsParser.parse(detail.mechanicsJson, detail.traits),
                        navigationStack = stack,
                    )
                }
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w("RuleSearch", "detail load failed", e)
                _detailState.value = _detailState.value.copy(
                    isLoadingDetail = false,
                    detailError = e.message ?: "Unable to open rule",
                )
            }
        }
    }

    private fun dispatch(query: String, system: String?, limit: Int, debounceMs: Long) {
        searchJob?.cancel()
        val trimmed = query.trim()
        lastQuery = trimmed
        lastSystem = system
        if (trimmed.isEmpty()) {
            _state.value = _state.value.copy(query = "", results = emptyList(), isLoading = false)
            return
        }
        searchJob = viewModelScope.launch {
            try {
                if (debounceMs > 0L) delay(debounceMs)
                _state.value = _state.value.copy(query = trimmed, isLoading = true)
                val current = _state.value
                val results = repository?.searchWithOverlays(
                    query = trimmed,
                    limit = limit,
                    system = system,
                    campaignIdOverride = current.campaignId,
                    includeHomebrewOverride = true,
                    showDisabled = current.showDisabled,
                ).orEmpty().filter { rule ->
                    current.originFilter == RuleOriginFilter.ALL ||
                        rule.origin == RuleOrigin.HOMEBREW
                }
                _state.value = _state.value.copy(results = results, isLoading = false)
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w("RuleSearch", "query failed", e)
                _state.value = _state.value.copy(results = emptyList(), isLoading = false)
            }
        }
    }

    private fun refresh() {
        if (lastQuery.isNotBlank()) {
            dispatch(lastQuery, lastSystem, DEFAULT_RESULT_LIMIT, 0L)
        }
        homebrewRepository?.let { repo ->
            viewModelScope.launch {
                _state.value = _state.value.copy(pendingSyncCount = repo.pendingCount())
            }
        }
    }

    companion object {
        const val SEARCH_DEBOUNCE_MS = 250L
        const val MAX_DETAIL_EDGES = 40
        const val DEFAULT_RESULT_LIMIT = 25
    }
}
