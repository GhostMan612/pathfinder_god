// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.launch

import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.scale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.pathfindergod.spoke.R
import com.pathfindergod.spoke.ui.theme.ParchmentSurface
import com.pathfindergod.spoke.ui.theme.TextPrimary
import kotlinx.coroutines.delay

/**
 * Layer 3 (HuntingDog P6 template): full-bleed branded launch screen shown
 * once, after the system splash dismisses, then fading into the app.
 *
 * Bounded by design: the seal scales/fades in over ~700 ms and the screen
 * dismisses itself after [BRAND_HOLD_MS]. There is no loop and no wait on
 * network, hub, or database state, so it can never stick. Uses only the
 * existing seal vector (no invented logo, no web-fetched image, no video,
 * no Lottie/Coil — Compose animation, already a dependency, is enough).
 */
@Composable
fun LaunchScreen(
    onDone: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var started by remember { mutableStateOf(false) }
    val sealAlpha by animateFloatAsState(
        targetValue = if (started) 1f else 0f,
        animationSpec = tween(durationMillis = 700, easing = FastOutSlowInEasing),
        label = "launch_seal_alpha",
    )
    val sealScale by animateFloatAsState(
        targetValue = if (started) 1f else 0.92f,
        animationSpec = tween(durationMillis = 700, easing = FastOutSlowInEasing),
        label = "launch_seal_scale",
    )
    LaunchedEffect(Unit) {
        started = true
        delay(BRAND_HOLD_MS)
        onDone()
    }
    Box(
        modifier = modifier
            .fillMaxSize()
            .background(ParchmentSurface)
            .testTag("launch_screen"),
        contentAlignment = Alignment.Center,
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Image(
                painter = painterResource(R.drawable.splash_seal),
                contentDescription = stringResource(R.string.app_name),
                modifier = Modifier
                    .size(120.dp)
                    .scale(sealScale)
                    .alpha(sealAlpha),
            )
            Spacer(modifier = Modifier.height(24.dp))
            Text(
                text = stringResource(R.string.app_name),
                style = MaterialTheme.typography.headlineMedium,
                color = TextPrimary,
                modifier = Modifier.alpha(sealAlpha),
            )
        }
    }
}

/** Brand hold before fading into the app. Single-shot; see [LaunchScreen]. */
private const val BRAND_HOLD_MS = 1200L
