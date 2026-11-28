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
import com.pathfindergod.spoke.data.repository.RuleRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class RuleSearchUiState(
    val query: String = "",
    val results: List<RuleFtsEntity> = emptyList(),
    val isLoading: Boolean = false,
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
) : ViewModel() {
    private val _state = MutableStateFlow(RuleSearchUiState())
    val state: StateFlow<RuleSearchUiState> = _state.asStateFlow()

    private val _detailState = MutableStateFlow(RuleDetailUiState())
    val detailState: StateFlow<RuleDetailUiState> = _detailState.asStateFlow()

    private var searchJob: Job? = null
    private var detailJob: Job? = null

    private val loader: RuleDetailSource?
        get() = detailSource ?: repository

    fun search(query: String, system: String? = null, limit: Int = 25) =
        dispatch(query, system, limit, SEARCH_DEBOUNCE_MS)

    fun searchNow(query: String, system: String? = null, limit: Int = 25) =
        dispatch(query, system, limit, 0L)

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
        if (trimmed.isEmpty()) {
            _state.value = RuleSearchUiState()
            return
        }
        searchJob = viewModelScope.launch {
            try {
                if (debounceMs > 0L) delay(debounceMs)
                _state.value = _state.value.copy(query = trimmed, isLoading = true)
                val results = if (system.isNullOrEmpty()) {
                    repository?.search(trimmed, limit).orEmpty()
                } else {
                    repository?.searchInSystem(trimmed, system, limit).orEmpty()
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

    companion object {
        const val SEARCH_DEBOUNCE_MS = 250L
        const val MAX_DETAIL_EDGES = 40
    }
}
