// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.

package com.pathfindergod.spoke.ui.rules

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import com.pathfindergod.spoke.ui.designsystem.Spacing
import com.pathfindergod.spoke.ui.viewmodel.HomebrewEditorState

@Composable
fun HomebrewEditorDialog(
    state: HomebrewEditorState,
    onSave: (HomebrewEditorState) -> Unit,
    onDelete: (String) -> Unit,
    onCancel: () -> Unit,
) {
    var name by remember(state.id) { mutableStateOf(state.name) }
    var system by remember(state.id) { mutableStateOf(state.system) }
    var category by remember(state.id) { mutableStateOf(state.category) }
    var level by remember(state.id) { mutableStateOf(state.level) }
    var rarity by remember(state.id) { mutableStateOf(state.rarity) }
    var traits by remember(state.id) { mutableStateOf(state.traits) }
    var rawText by remember(state.id) { mutableStateOf(state.rawText) }
    AlertDialog(
        onDismissRequest = onCancel,
        title = { Text(text = if (state.isNew) "New Homebrew Rule" else "Edit Homebrew Rule") },
        text = {
            Column(modifier = Modifier.fillMaxWidth()) {
                OutlinedTextField(
                    value = name,
                    onValueChange = { name = it },
                    label = { Text("Name") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                TextButton(onClick = { system = if (system == "2E") "1E" else "2E" }) {
                    Text(text = "System: $system")
                }
                OutlinedTextField(
                    value = category,
                    onValueChange = { category = it },
                    label = { Text("Category") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = level,
                    onValueChange = { level = it },
                    label = { Text("Level") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = rarity,
                    onValueChange = { rarity = it },
                    label = { Text("Rarity") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = traits,
                    onValueChange = { traits = it },
                    label = { Text("Traits (comma-separated)") },
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = rawText,
                    onValueChange = { rawText = it },
                    label = { Text("Rules Text") },
                    minLines = 3,
                    modifier = Modifier.fillMaxWidth().padding(top = Spacing.xs),
                )
            }
        },
        confirmButton = {
            TextButton(
                onClick = {
                    onSave(
                        state.copy(
                            name = name,
                            system = system,
                            category = category,
                            level = level,
                            rarity = rarity,
                            traits = traits,
                            rawText = rawText,
                        )
                    )
                },
                enabled = name.isNotBlank(),
            ) {
                Text(text = "Save", style = MaterialTheme.typography.labelLarge)
            }
        },
        dismissButton = {
            TextButton(onClick = onCancel) { Text("Cancel") }
            if (!state.isNew && state.id.isNotBlank()) {
                TextButton(onClick = { onDelete(state.id) }) { Text("Delete") }
            }
        },
    )
}
