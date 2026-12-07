package com.dutrairs.zettelapp.ui.settings

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.dutrairs.zettelapp.core.Core
import com.dutrairs.zettelapp.core.Ok
import com.dutrairs.zettelapp.core.tr
import com.dutrairs.zettelapp.ui.AppViewModel
import com.dutrairs.zettelapp.ui.Keys
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.doubleOrNull
import kotlin.math.roundToInt

/** A feature the link suggester can weigh (core.suggest.FEATURES), and whether it is on. */
@Serializable
data class SuggestFeature(val key: String, val label: String, val on: Boolean = true)

private fun JsonElement?.asDoubleOr(default: Double): Double = (this as? JsonPrimitive)?.doubleOrNull ?: default

// The desktop's prior strength goes from 0.5 to 100: a slider over these reads better than a linear one.
private val PRIORS = listOf(0.5, 1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 15.0, 20.0, 30.0, 50.0, 75.0, 100.0)

private fun number(value: Double): String = if (value % 1.0 == 0.0) "${value.toInt()}" else "$value"

/** A labelled slider with its value on the right; its ticks stay hidden, the number says where it is. */
@Composable
private fun LabelledSlider(
    label: String,
    value: Float,
    shown: String,
    range: ClosedFloatingPointRange<Float>,
    steps: Int,
    onChange: (Float) -> Unit,
) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(label, Modifier.weight(1f), style = MaterialTheme.typography.labelLarge)
        Text(shown, style = MaterialTheme.typography.bodyMedium)
    }
    Slider(
        value = value,
        onValueChange = onChange,
        valueRange = range,
        steps = steps,
        colors = SliderDefaults.colors(activeTickColor = Color.Transparent, inactiveTickColor = Color.Transparent),
    )
}

/** Settings ▸ Link suggestions: the features weighed, how many are shown and how sure they must be. */
@Composable
fun SuggestionTuningDialog(vm: AppViewModel, onDismiss: () -> Unit) {
    var features by remember { mutableStateOf<List<SuggestFeature>?>(null) }
    var limit by remember { mutableStateOf(8) }
    var minimum by remember { mutableStateOf(10) } // percent
    var prior by remember { mutableStateOf(PRIORS.indexOf(10.0)) }
    var forgetting by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        runCatching {
            val prefs: Map<String, JsonElement> = Core.call(
                "get_settings", "keys" to listOf(Keys.SUGGEST_LIMIT, Keys.SUGGEST_MIN_PROB, Keys.SUGGEST_PRIOR),
            )
            limit = prefs[Keys.SUGGEST_LIMIT].asDoubleOr(8.0).toInt().coerceIn(1, 25)
            minimum = (prefs[Keys.SUGGEST_MIN_PROB].asDoubleOr(0.1) * 100).roundToInt().coerceIn(5, 95)
            val strength = prefs[Keys.SUGGEST_PRIOR].asDoubleOr(10.0)
            prior = PRIORS.indices.minBy { kotlin.math.abs(PRIORS[it] - strength) }
            features = Core.call<List<SuggestFeature>>("suggestion_features")
        }
    }
    val shown = features ?: return
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Link suggestions")) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                Text(tr("Features used by the Naive Bayes classifier"), style = MaterialTheme.typography.labelLarge)
                shown.forEachIndexed { i, f ->
                    Row(
                        Modifier.fillMaxWidth().clickable { features = shown.toMutableList().also { it[i] = f.copy(on = !f.on) } },
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Checkbox(checked = f.on, onCheckedChange = null, modifier = Modifier.padding(8.dp))
                        Text(f.label, style = MaterialTheme.typography.bodyMedium)
                    }
                }
                LabelledSlider(tr("Show at most"), limit.toFloat(), "$limit", 1f..25f, 23) { limit = it.roundToInt() }
                LabelledSlider(tr("Minimum match"), minimum.toFloat(), "$minimum%", 5f..95f, 17) { minimum = it.roundToInt() }
                LabelledSlider(tr("Prior strength"), prior.toFloat(), number(PRIORS[prior]), 0f..(PRIORS.size - 1).toFloat(), PRIORS.size - 2) {
                    prior = it.roundToInt()
                }
                Text(
                    tr("Pseudo-observations behind the prior belief. Higher = trust the prior longer."),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                TextButton(onClick = { forgetting = true }, Modifier.padding(top = 8.dp)) { Text(tr("Forget dismissed suggestions")) }
            }
        },
        confirmButton = {
            TextButton(onClick = {
                onDismiss()
                // None ticked means all of them, as on the desktop.
                vm.putSetting(Keys.SUGGEST_FEATURES, shown.filter { it.on }.map { it.key })
                vm.putSetting(Keys.SUGGEST_LIMIT, limit)
                vm.putSetting(Keys.SUGGEST_MIN_PROB, minimum / 100.0)
                vm.putSetting(Keys.SUGGEST_PRIOR, PRIORS[prior])
            }) { Text(tr("Save")) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
    if (forgetting) {
        AlertDialog(
            onDismissRequest = { forgetting = false },
            title = { Text(tr("Forget dismissed suggestions")) },
            text = { Text(tr("Dismissed suggestions will be suggested again and stop counting as negative examples. Continue?")) },
            confirmButton = {
                TextButton(onClick = {
                    forgetting = false
                    vm.launchCore { Core.call<Ok>("forget_dismissed_suggestions") }
                }) { Text(tr("OK")) }
            },
            dismissButton = { TextButton(onClick = { forgetting = false }) { Text(tr("Cancel")) } },
        )
    }
}

private val WEIGHTS = listOf(
    Keys.SEARCH_FUZZY_WEIGHT to "Fuzzy match weight",
    Keys.SEARCH_LEXICAL_WEIGHT to "Full-text weight",
    Keys.SEARCH_SEMANTIC_WEIGHT to "Semantic weight",
    Keys.SEARCH_ONTOLOGY_WEIGHT to "Tag and ontology weight",
)

/** Settings ▸ Search: what each kind of match counts for in the ranking (in twentieths, as the desktop's 0.05 steps). */
@Composable
fun SearchRankingDialog(vm: AppViewModel, onDismiss: () -> Unit) {
    var weights by remember { mutableStateOf<Map<String, Int>?>(null) }
    LaunchedEffect(Unit) {
        runCatching {
            val prefs: Map<String, JsonElement> = Core.call("get_settings", "keys" to WEIGHTS.map { it.first })
            weights = WEIGHTS.associate { (key, _) -> key to (prefs[key].asDoubleOr(0.25) * 20).roundToInt().coerceIn(0, 20) }
        }
    }
    val now = weights ?: return
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(tr("Ranking")) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                WEIGHTS.forEach { (key, label) ->
                    val w = now.getValue(key)
                    LabelledSlider(tr(label), w.toFloat(), "%.2f".format(w / 20.0), 0f..20f, 19) {
                        weights = now + (key to it.roundToInt())
                    }
                }
                Text(
                    tr("Only the proportions between the weights matter. A weight of 0 turns that kind of match off."),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        },
        confirmButton = {
            TextButton(onClick = {
                onDismiss()
                now.forEach { (key, w) -> vm.putSetting(key, w / 20.0) }
            }) { Text(tr("Save")) }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel")) } },
    )
}
