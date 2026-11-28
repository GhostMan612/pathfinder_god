// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

@file:OptIn(ExperimentalLayoutApi::class)

package com.pathfindergod.spoke.ui.rules

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.pathfindergod.spoke.data.local.CreatureStatblock
import com.pathfindergod.spoke.data.local.ParsedRuleMechanics
import com.pathfindergod.spoke.data.local.RuleV2Edge
import com.pathfindergod.spoke.ui.designsystem.Dimens
import com.pathfindergod.spoke.ui.designsystem.GodBadge
import com.pathfindergod.spoke.ui.designsystem.GodCard
import com.pathfindergod.spoke.ui.designsystem.GodChip
import com.pathfindergod.spoke.ui.designsystem.GodStatusText
import com.pathfindergod.spoke.ui.designsystem.Spacing
import com.pathfindergod.spoke.ui.theme.TextPrimary
import com.pathfindergod.spoke.ui.theme.TextSecondary
import com.pathfindergod.spoke.ui.viewmodel.RuleDetailUiState

@Composable
fun RuleDetailContent(
    detailState: RuleDetailUiState,
    onBack: () -> Unit,
    onClose: () -> Unit,
    onOpenEntity: (String) -> Unit,
    modifier: Modifier = Modifier,
    onPatch: (String, String, String) -> Unit = { _, _, _ -> },
    onDisable: (String) -> Unit = {},
    onRestore: (String) -> Unit = {},
    onEditHomebrew: (String, String, String, String, String, List<String>) -> Unit = { _, _, _, _, _, _ -> },
    onDeleteHomebrew: (String) -> Unit = {},
) {
    val entity = detailState.selectedEntity
    if (entity == null) {
        Box(modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            GodStatusText(text = detailState.detailError ?: "Rule unavailable")
        }
        return
    }
    val parsed = detailState.parsedMechanics
    Surface(modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(Spacing.lg),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(
                    onClick = onBack,
                    enabled = detailState.navigationStack.isNotEmpty(),
                ) {
                    Icon(Icons.Filled.ArrowBack, contentDescription = "Back to previous rule")
                }
                Text(
                    text = "Rules Detail",
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    color = TextPrimary,
                )
                Spacer(Modifier.weight(1f))
                IconButton(onClick = onClose) {
                    Icon(Icons.Filled.Close, contentDescription = "Close rule detail")
                }
            }
            if (detailState.navigationStack.isNotEmpty()) {
                GodStatusText(
                    text = detailState.navigationStack.joinToString(" -> ") { shortLabel(it) } + " -> Back",
                )
            }
            GodCard(
                modifier = Modifier.fillMaxWidth(),
                testTag = "rule:detail:header",
                title = {
                    Text(text = entity.name, color = TextPrimary, fontWeight = FontWeight.Bold)
                },
            ) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.xs)) {
                    GodBadge(text = entity.system)
                    GodBadge(text = entity.category)
                    parsed?.level?.takeIf { it.isNotBlank() }?.let { GodBadge(text = "Level $it") }
                    parsed?.rarity?.takeIf { it.isNotBlank() }?.let { GodBadge(text = it) }
                    GodBadge(text = entity.license)
                    if (entity.isRemaster) {
                        GodBadge(text = "Remaster")
                    }
                }
                GodStatusText(text = entity.sourceBook)
                val traditions = parsed?.traditions.orEmpty()
                if (traditions.isNotEmpty()) {
                    GodStatusText(text = "Traditions: ${traditions.joinToString(", ")}")
                }
                val traits = entity.traits.filterNot {
                    it.startsWith("tradition:") || it.startsWith("class_spell:")
                }
                if (traits.isNotEmpty()) {
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.xs)) {
                        traits.forEach { trait -> GodBadge(text = trait) }
                    }
                }
            }
            var houseNote by remember(entity.id) { mutableStateOf("") }
            GodCard(
                modifier = Modifier.fillMaxWidth(),
                testTag = "rule:detail:house-rules",
                title = { Text(text = "House Rules", color = TextPrimary) },
            ) {
                androidx.compose.material3.OutlinedTextField(
                    value = houseNote,
                    onValueChange = { houseNote = it },
                    label = { Text("House rule note") },
                    modifier = Modifier.fillMaxWidth(),
                )
                FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.xs)) {
                    GodChip(
                        label = "Patch",
                        role = Role.Button,
                        onClick = { onPatch(entity.id, "{}", houseNote) },
                        testTag = "rule:detail:patch",
                    )
                    GodChip(
                        label = "Disable",
                        role = Role.Button,
                        onClick = { onDisable(entity.id) },
                        testTag = "rule:detail:disable",
                    )
                    GodChip(
                        label = "Restore Core",
                        role = Role.Button,
                        onClick = { onRestore(entity.id) },
                        testTag = "rule:detail:restore",
                    )
                }
            }
            if (parsed?.hasContent() == true) {
                GodCard(
                    modifier = Modifier.fillMaxWidth(),
                    testTag = "rule:detail:mechanics",
                    title = { Text(text = "Mechanics", color = TextPrimary) },
                ) {
                    DetailRow(label = "Actions", value = parsed.actions)
                    parsed.traditions.takeIf { it.isNotEmpty() }?.let {
                        DetailRow(label = "Traditions", value = it.joinToString(", "))
                    }
                    DetailRow(label = "Range", value = parsed.range)
                    DetailRow(label = "Area", value = parsed.area)
                    DetailRow(label = "Target", value = parsed.target)
                    DetailRow(label = "Defense", value = parsed.defense)
                    DetailRow(label = "Duration", value = parsed.duration)
                    parsed.prerequisites.takeIf { it.isNotEmpty() }?.let {
                        DetailRow(label = "Prerequisites", value = it.joinToString("; "))
                    }
                }
            }
            parsed?.statblock?.takeIf { it.hasContent() }?.let { statblock ->
                GodCard(
                    modifier = Modifier.fillMaxWidth(),
                    testTag = "rule:detail:statblock",
                    title = { Text(text = "Statblock", color = TextPrimary) },
                ) {
                    StatblockRows(statblock)
                }
            }
            GraphCard(
                title = "Casts Spells",
                edges = entity.outgoingEdges.filter { it.relType == "CASTS_SPELL" },
                tag = "casts",
                onOpenEntity = onOpenEntity,
            )
            GraphCard(
                title = "Requires Feats",
                edges = entity.outgoingEdges.filter { it.relType == "REQUIRES_FEAT" },
                tag = "requires",
                onOpenEntity = onOpenEntity,
            )
            GraphCard(
                title = "Referenced Rules",
                edges = entity.outgoingEdges.filter { it.relType == "UUID_REF" },
                tag = "refs",
                onOpenEntity = onOpenEntity,
            )
            GraphCard(
                title = "Referenced By",
                edges = entity.incomingEdges,
                tag = "incoming",
                onOpenEntity = onOpenEntity,
            )
            GodCard(
                modifier = Modifier.fillMaxWidth(),
                testTag = "rule:detail:raw",
                title = { Text(text = "Rules Text", color = TextPrimary) },
            ) {
                Text(text = entity.rawText, color = TextPrimary)
            }
        }
    }
}

@Composable
private fun DetailRow(label: String, value: String?) {
    if (value.isNullOrBlank()) return
    Row(modifier = Modifier.fillMaxWidth().padding(vertical = Spacing.xs)) {
        Text(text = label, color = TextSecondary, modifier = Modifier.weight(0.35f))
        Text(text = value, color = TextPrimary, modifier = Modifier.weight(0.65f))
    }
}

@Composable
private fun StatblockRows(statblock: CreatureStatblock) {
    DetailRow(label = "AC", value = statblock.ac)
    DetailRow(label = "HP", value = statblock.hp)
    DetailRow(label = "Saves", value = listOf(statblock.fort, statblock.ref, statblock.will)
        .filterNotNull().joinToString(" / ").takeIf { it.isNotBlank() })
    DetailRow(label = "Perception", value = statblock.perception)
    DetailRow(label = "Speed", value = statblock.speed)
    val iwr = listOf(
        tagged("Immunities", statblock.immunities),
        tagged("Weaknesses", statblock.weaknesses),
        tagged("Resistances", statblock.resistances),
    ).filter { it.isNotBlank() }.joinToString("; ")
    DetailRow(label = "IWR", value = iwr)
    DetailRow(label = "Strikes", value = statblock.strikes.joinToString("; ").takeIf { it.isNotBlank() })
}

private fun tagged(label: String, values: List<String>): String =
    if (values.isEmpty()) "" else "$label: ${values.joinToString(", ")}"

@Composable
private fun GraphCard(
    title: String,
    edges: List<RuleV2Edge>,
    tag: String,
    onOpenEntity: (String) -> Unit,
) {
    if (edges.isEmpty()) return
    var expanded by remember { mutableStateOf(false) }
    val visible = if (expanded || edges.size <= MAX_VISIBLE_EDGES) edges else edges.take(MAX_VISIBLE_EDGES)
    GodCard(
        modifier = Modifier.fillMaxWidth(),
        testTag = "rule:detail:graph:$tag",
        title = { Text(text = "$title (${edges.size})", color = TextPrimary) },
    ) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.xs)) {
            visible.forEachIndexed { index, edge ->
                GodChip(
                    label = edgeLabel(edge),
                    enabled = edge.dstId != null,
                    role = Role.Button,
                    onClick = { edge.dstId?.let(onOpenEntity) },
                    testTag = "rule:detail:graph:$tag:$index",
                )
            }
        }
        if (edges.size > MAX_VISIBLE_EDGES) {
            GodChip(
                label = if (expanded) "Show less" else "Show ${edges.size - MAX_VISIBLE_EDGES} more",
                role = Role.Button,
                onClick = { expanded = !expanded },
                testTag = "rule:detail:graph:$tag:more",
            )
        }
    }
}

private fun shortLabel(entityId: String): String =
    entityId.substringAfterLast(':').replace('-', ' ').take(28)

private fun edgeLabel(edge: RuleV2Edge): String {
    val raw = edge.dstRaw.trim()
    return if (raw.startsWith("Compendium.")) {
        raw.substringAfterLast('.').replace('-', ' ').take(40)
    } else {
        raw.take(60)
    }
}

private const val MAX_VISIBLE_EDGES = 8
