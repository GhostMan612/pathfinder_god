// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.rules

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import com.pathfindergod.spoke.ui.motion.StaggerIn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.pathfindergod.spoke.R
import com.pathfindergod.spoke.data.local.AppDatabase
import com.pathfindergod.spoke.data.local.AppPreferences
import com.pathfindergod.spoke.data.local.DatabaseAssetManager
import com.pathfindergod.spoke.data.local.RuleOrigin
import com.pathfindergod.spoke.data.local.RulesDatabase
import com.pathfindergod.spoke.data.network.HubApiFactory
import com.pathfindergod.spoke.data.repository.HomebrewRepository
import com.pathfindergod.spoke.data.repository.RuleRepository
import com.pathfindergod.spoke.ui.designsystem.Dimens
import com.pathfindergod.spoke.ui.designsystem.GodBadge
import com.pathfindergod.spoke.ui.designsystem.GodChip
import com.pathfindergod.spoke.ui.designsystem.GodEmptyState
import com.pathfindergod.spoke.ui.designsystem.GodLiveRegion
import com.pathfindergod.spoke.ui.designsystem.GodLoadingBook
import com.pathfindergod.spoke.ui.designsystem.GodStatusText
import com.pathfindergod.spoke.ui.designsystem.GodTags
import com.pathfindergod.spoke.ui.designsystem.GodTextField
import com.pathfindergod.spoke.ui.designsystem.Spacing
import com.pathfindergod.spoke.ui.designsystem.godTouchSize
import com.pathfindergod.spoke.ui.theme.TextSecondary
import com.pathfindergod.spoke.ui.viewmodel.HomebrewEditorState
import com.pathfindergod.spoke.ui.viewmodel.RuleOriginFilter
import com.pathfindergod.spoke.ui.viewmodel.RuleSearchViewModel

private class RuleVmFactory(
    private val repository: RuleRepository,
    private val homebrewRepository: HomebrewRepository? = null,
) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T =
        RuleSearchViewModel(repository, homebrewRepository = homebrewRepository) as T
}

@Composable
internal fun rememberRuleSearchState(): RuleSearchState {
    val context = LocalContext.current
    var database by remember { mutableStateOf<RulesDatabase?>(null) }
    var failed by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        try {
            DatabaseAssetManager.ensureExtracted(context.applicationContext)
            database = RulesDatabase.get(context.applicationContext)
        } catch (_: Exception) {
            failed = true
        }
    }
    if (failed) return RuleSearchState(null, true)
    val current = database ?: return RuleSearchState(null, false)
    val homebrewRepository = remember(context.applicationContext) {
        val prefs = AppPreferences(context.applicationContext)
        HomebrewRepository(
            database = AppDatabase.get(context.applicationContext),
            apiFor = { url -> HubApiFactory.get(url) },
            hubUrlProvider = { prefs.baseUrl() },
        )
    }
    val repository = remember(current) {
        RuleRepository(current, homebrewRepository = homebrewRepository, campaignId = "local")
    }
    val vm = viewModel<RuleSearchViewModel>(
        factory = remember(current, homebrewRepository) {
            RuleVmFactory(repository, homebrewRepository)
        },
    )
    return RuleSearchState(vm, false)
}

internal data class RuleSearchState(
    val viewModel: RuleSearchViewModel?,
    val failed: Boolean,
)

@Composable
fun RuleSearchScreen() {
    val state = rememberRuleSearchState()
    val viewModel = state.viewModel
    if (viewModel == null) {
        Box(
            modifier = Modifier.fillMaxSize(),
            contentAlignment = Alignment.Center,
        ) {
            // `failed` used to return null too, so a corrupt asset, a full disk
            // or a failed rename rendered "Unearthing the rulebook..." forever
            // with no error, no retry and no way to tell a broken install from a
            // slow one.
            if (state.failed) {
                GodStatusText(text = stringResource(R.string.rules_extract_failed))
            } else {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    GodLoadingBook(modifier = Modifier.size(240.dp))
                    GodStatusText(
                        text = stringResource(R.string.rules_extracting),
                        modifier = Modifier.padding(top = Spacing.md),
                    )
                }
            }
        }
    } else {
        val detailState by viewModel.detailState.collectAsStateWithLifecycle()
        val uiState by viewModel.state.collectAsStateWithLifecycle()
        Box(modifier = Modifier.fillMaxSize()) {
            OracleBody(viewModel = viewModel)
            if (detailState.selectedEntity != null ||
                detailState.isLoadingDetail ||
                detailState.detailError != null
            ) {
                RuleDetailContent(
                    detailState = detailState,
                    onBack = viewModel::navigateBackDetail,
                    onClose = viewModel::closeEntityDetail,
                    onOpenEntity = viewModel::openEntityDetail,
                    onPatch = { id, patch, notes -> viewModel.applyPatchOverride(id, patch, notes) },
                    onDisable = viewModel::disableCoreRule,
                    onRestore = viewModel::restoreCoreRule,
                    onEditHomebrew = { id, name, system, category, rawText, traits ->
                        viewModel.openHomebrewEditor(
                            com.pathfindergod.spoke.ui.viewmodel.HomebrewEditorState(
                                id = id,
                                name = name,
                                system = system,
                                category = category,
                                traits = traits.joinToString(", "),
                                rawText = rawText,
                                isNew = false,
                            )
                        )
                    },
                    onDeleteHomebrew = viewModel::deleteHomebrew,
                )
            }
            uiState.editorState?.let { editor ->
                HomebrewEditorDialog(
                    state = editor,
                    onSave = viewModel::saveHomebrew,
                    onDelete = viewModel::deleteHomebrew,
                    onCancel = viewModel::closeHomebrewEditor,
                )
            }
        }
    }
}

@Composable
private fun OracleBody(
    viewModel: RuleSearchViewModel,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    var text by rememberSaveable { mutableStateOf("") }
    var edition by rememberSaveable { mutableStateOf<String?>(null) }
    Column(modifier = Modifier.fillMaxSize().padding(Spacing.lg)) {
        GodTextField(
            value = text,
            onValueChange = {
                text = it
                viewModel.search(it, edition)
            },
            placeholder = stringResource(R.string.rules_placeholder),
            trailingIcon = {
                if (text.isNotEmpty()) {
                    Icon(
                        imageVector = Icons.Filled.Clear,
                        contentDescription = stringResource(R.string.rules_clear),
                        tint = TextSecondary,
                        modifier = Modifier
                            .clickable(
                                onClickLabel = stringResource(R.string.a11y_clear_query),
                                role = Role.Button,
                            ) {
                                text = ""
                                viewModel.clear()
                            }
                            .testTag(GodTags.RULES_CLEAR)
                            .godTouchSize(),
                    )
                }
            },
            imeAction = ImeAction.Search,
            keyboardActions = KeyboardActions(onSearch = { viewModel.searchNow(text, edition) }),
            modifier = Modifier.fillMaxWidth().testTag(GodTags.RULES_QUERY),
        )
        Row(
            horizontalArrangement = Arrangement.spacedBy(Spacing.sm),
            modifier = Modifier.fillMaxWidth().padding(top = Spacing.md),
        ) {
            EditionChip(
                label = stringResource(R.string.rules_edition_all),
                tag = GodTags.rulesEdition("all"),
                selected = edition == null,
            ) {
                edition = null
                viewModel.searchNow(text, null)
            }
            EditionChip(
                label = stringResource(R.string.rules_edition_1e),
                tag = GodTags.rulesEdition("1e"),
                selected = edition == "1e",
            ) {
                edition = "1e"
                viewModel.searchNow(text, "1e")
            }
            EditionChip(
                label = stringResource(R.string.rules_edition_2e),
                tag = GodTags.rulesEdition("2e"),
                selected = edition == "2e",
            ) {
                edition = "2e"
                viewModel.searchNow(text, "2e")
            }
        }
        Row(
            horizontalArrangement = Arrangement.spacedBy(Spacing.sm),
            modifier = Modifier.fillMaxWidth().padding(top = Spacing.sm),
        ) {
            GodChip(
                label = "+ Homebrew",
                onClick = { viewModel.openHomebrewEditor() },
                testTag = "rules:add-homebrew",
            )
            GodChip(
                label = "Homebrew",
                selected = state.originFilter == RuleOriginFilter.HOMEBREW,
                onClick = {
                    viewModel.setOriginFilter(
                        if (state.originFilter == RuleOriginFilter.HOMEBREW) {
                            RuleOriginFilter.ALL
                        } else {
                            RuleOriginFilter.HOMEBREW
                        }
                    )
                },
                testTag = "rules:filter-homebrew",
            )
            GodChip(
                label = "Show Disabled",
                selected = state.showDisabled,
                onClick = { viewModel.toggleShowDisabled() },
                testTag = "rules:show-disabled",
            )
            TextButton(onClick = { viewModel.triggerHomebrewSync() }) {
                Text(text = if (state.pendingSyncCount > 0) "Sync (${state.pendingSyncCount})" else "Sync")
            }
        }
        state.syncStatus?.let { status ->
            GodStatusText(text = status, modifier = Modifier.padding(top = Spacing.xs))
        }
        if (state.pendingSyncCount > 0) {
            GodBadge(text = "PENDING SYNC")
        }
        if (state.isLoading) {
            GodStatusText(
                text = stringResource(R.string.rules_seeking),
                modifier = Modifier.padding(top = Spacing.sm),
            )
        }
        if (state.results.isNotEmpty() && !state.isLoading) {
            GodLiveRegion(
                text = stringResource(R.string.a11y_rules_results, state.results.size),
                tag = GodTags.RULES_RESULT_COUNT,
                modifier = Modifier.padding(top = Spacing.xs),
            )
        }
        if (text.isBlank() && state.results.isEmpty()) {
            Box(
                modifier = Modifier.fillMaxWidth().weight(1f),
                contentAlignment = Alignment.Center,
            ) {
                GodEmptyState(text = stringResource(R.string.rules_entry_count))
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxWidth().weight(1f).padding(top = Spacing.md),
                verticalArrangement = Arrangement.spacedBy(Dimens.gridSpacing),
            ) {
                itemsIndexed(state.results, key = { index, _ -> index }) { index, rule ->
                    StaggerIn(index = index, modifier = Modifier.animateItem()) {
                        RuleCard(
                            rule = rule,
                            onRestore = { viewModel.restoreCoreRule(rule.entityId) },
                            onOpenDetail = {
                                if (rule.origin == RuleOrigin.HOMEBREW) {
                                    viewModel.openHomebrewEditor(
                                        HomebrewEditorState(
                                            id = rule.entityId,
                                            name = rule.name,
                                            system = rule.system,
                                            category = rule.category,
                                            rawText = rule.rawContent,
                                            isNew = false,
                                        )
                                    )
                                } else {
                                    viewModel.openEntityDetail(rule.entityId)
                                }
                            },
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun EditionChip(
    label: String,
    tag: String,
    selected: Boolean,
    onSelect: () -> Unit,
) {
    GodChip(
        label = label,
        selected = selected,
        onClick = onSelect,
        horizontalPadding = Spacing.lg,
        testTag = tag,
    )
}
