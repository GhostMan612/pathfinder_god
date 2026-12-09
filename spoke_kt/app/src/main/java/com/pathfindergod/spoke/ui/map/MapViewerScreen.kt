// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.map

import android.app.ActivityManager
import android.content.Context
import androidx.compose.animation.core.FloatExponentialDecaySpec
import androidx.compose.animation.core.animateDecay
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.drawscope.Fill
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.unit.Velocity
import com.pathfindergod.spoke.R
import com.pathfindergod.spoke.data.network.MapFogPolygonDto
import com.pathfindergod.spoke.data.network.MapGridDto
import com.pathfindergod.spoke.data.network.MapRulerDto
import com.pathfindergod.spoke.data.network.MapSceneCodec
import com.pathfindergod.spoke.service.ExportService
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.pathfindergod.spoke.data.local.MapEntity
import com.pathfindergod.spoke.ui.designsystem.Dimens
import com.pathfindergod.spoke.ui.designsystem.GodBackLink
import com.pathfindergod.spoke.ui.designsystem.GodCard
import com.pathfindergod.spoke.ui.designsystem.GodChip
import com.pathfindergod.spoke.ui.designsystem.GodEmptyState
import com.pathfindergod.spoke.ui.designsystem.GodStatusText
import com.pathfindergod.spoke.ui.designsystem.GodTags
import com.pathfindergod.spoke.ui.designsystem.Spacing
import com.pathfindergod.spoke.ui.designsystem.godRtlText
import com.pathfindergod.spoke.ui.designsystem.godTouchSize
import com.pathfindergod.spoke.ui.theme.GoldAccent
import com.pathfindergod.spoke.ui.theme.TextPrimary
import com.pathfindergod.spoke.ui.theme.TextSecondary
import com.pathfindergod.spoke.ui.viewmodel.MapViewModel

const val MIN_ZOOM = 0.5f
const val MAX_ZOOM = 6f

@Composable
fun MapViewerScreen(
    mapId: String,
    viewModel: MapViewModel,
    onBack: () -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val map = state.maps.firstOrNull { it.id == mapId }
    if (map == null) {
        Box(
            modifier = Modifier.fillMaxSize(),
            contentAlignment = Alignment.Center,
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                GodEmptyState(text = stringResource(R.string.map_lost))
                GodBackLink(
                    text = godRtlText(R.string.map_back, R.string.map_back_rtl),
                    onClick = onBack,
                    testTag = GodTags.MAP_BACK,
                    modifier = Modifier.padding(top = Spacing.md),
                )
            }
        }
    } else {
        MapCanvas(map = map, onBack = onBack)
    }
}

@Composable
private fun MapCanvas(
    map: MapEntity,
    onBack: () -> Unit,
) {
    val context = LocalContext.current
    var gmLayer by rememberSaveable { mutableStateOf(true) }
    var cubed by rememberSaveable { mutableStateOf(false) }
    val scene = remember(map.sceneJson) { map.sceneJson?.let(MapSceneCodec::decode) }
    val textMeasurer = rememberTextMeasurer()
    val lowRam = remember {
        (context.getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager)
            ?.isLowRamDevice == true
    }
    val canCube = scene != null && !lowRam
    LaunchedEffect(canCube) {
        if (!canCube) cubed = false
    }
    var scale by remember { mutableFloatStateOf(1f) }
    var offset by remember { mutableStateOf(Offset.Zero) }
    val zoomInLabel = stringResource(R.string.a11y_map_zoom_in)
    val zoomOutLabel = stringResource(R.string.a11y_map_zoom_out)
    val zoomResetLabel = stringResource(R.string.a11y_map_zoom_reset)
    val zoomLabel = stringResource(R.string.a11y_map_zoom, (scale * 100f).toInt())
    // BP-08: view.announceForAccessibility() is deprecated (and a no-op under
    // several TalkBack versions). Announcements now go through a live region:
    // changing `announcement` marks it LiveRegionMode.Polite, which makes
    // accessibility services read the new text without needing the View API.
    var announcement by remember { mutableStateOf("") }
    val announce: (Float) -> Unit = { newScale ->
        announcement = zoomPercentAnnouncement(context, newScale)
    }
    val zoomActions = listOf(
        CustomAccessibilityAction(zoomInLabel) {
            scale = (scale * 1.5f).coerceIn(MIN_ZOOM, MAX_ZOOM)
            announce(scale)
            true
        },
        CustomAccessibilityAction(zoomOutLabel) {
            scale = (scale / 1.5f).coerceIn(MIN_ZOOM, MAX_ZOOM)
            announce(scale)
            true
        },
        CustomAccessibilityAction(zoomResetLabel) {
            scale = 1f
            offset = Offset.Zero
            announce(scale)
            true
        },
    )
    val decoded by produceState<ImageBitmap?>(initialValue = null, map.id, gmLayer, cubed) {
        if (cubed) {
            value = null
            return@produceState
        }
        value = MapImageDecoder.decode(
            if (gmLayer) map.gmBase64Png else map.playerBase64Png,
            VIEWER_PX,
        )
    }
    val bitmap = decoded
    Column(modifier = Modifier.fillMaxSize().padding(Spacing.lg)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            GodBackLink(
                text = godRtlText(R.string.map_back, R.string.map_back_rtl),
                onClick = onBack,
                testTag = GodTags.MAP_BACK,
            )
            Icon(
                imageVector = Icons.Filled.Share,
                contentDescription = stringResource(R.string.map_share),
                tint = GoldAccent,
                modifier = Modifier
                    .clickable(
                        onClickLabel = stringResource(R.string.a11y_map_share),
                        role = Role.Button,
                    ) {
                        ExportService.shareMapImage(
                            context,
                            if (gmLayer) map.gmBase64Png else map.playerBase64Png,
                            map.prompt,
                        )
                    }
                    .testTag(GodTags.MAP_SHARE)
                    .godTouchSize()
                    .padding(Spacing.xs),
            )
        }
        Row(
            modifier = Modifier.fillMaxWidth().padding(top = Spacing.xs),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (canCube) {
                GodChip(
                    label = stringResource(R.string.map_mode_flat),
                    selected = !cubed,
                    onClick = {
                        cubed = false
                        announcement = context.getString(R.string.map_mode_flat_announcement)
                    },
                    testTag = GodTags.MAP_MODE_FLAT,
                    contentDescription = stringResource(R.string.a11y_map_mode_flat),
                )
                Spacer(Modifier.size(Spacing.md))
                GodChip(
                    label = stringResource(R.string.map_mode_cubed),
                    selected = cubed,
                    onClick = {
                        cubed = true
                        announcement = context.getString(R.string.map_mode_cubed_announcement)
                    },
                    testTag = GodTags.MAP_MODE_CUBED,
                    contentDescription = stringResource(R.string.a11y_map_mode_cubed),
                )
            }
            Spacer(Modifier.weight(1f))
            if (!cubed) {
                GodChip(
                    label = stringResource(R.string.map_layer_gm),
                    selected = gmLayer,
                    onClick = { gmLayer = true },
                    testTag = GodTags.MAP_LAYER_GM,
                )
                Spacer(Modifier.size(Spacing.md))
                GodChip(
                    label = stringResource(R.string.map_layer_player),
                    selected = !gmLayer,
                    onClick = { gmLayer = false },
                    testTag = GodTags.MAP_LAYER_PLAYER,
                )
            }
        }
        Text(
            text = map.prompt,
            style = MaterialTheme.typography.titleMedium,
            color = TextPrimary,
            modifier = Modifier.padding(top = Spacing.xs),
        )
        GodCard(
            modifier = Modifier.fillMaxWidth().weight(1f).padding(top = Spacing.md),
            contentPadding = PaddingValues(Dimens.gridSpacing),
        ) {
            if (cubed && scene != null) {
                MapDiorama(
                    scene = scene,
                    prompt = map.prompt,
                    modifier = Modifier.fillMaxSize().testTag(GodTags.MAP_DIORAMA),
                    onFailed = {
                        cubed = false
                        announcement = context.getString(R.string.map_3d_failed)
                    },
                )
            } else {
            BoxWithConstraints(
                modifier = Modifier.fillMaxSize(),
                contentAlignment = Alignment.Center,
            ) {
                val density = LocalDensity.current
                val viewportWidth = with(density) { maxWidth.toPx() }
                val viewportHeight = with(density) { maxHeight.toPx() }
                val clamp: (Offset) -> Offset = { raw ->
                    val clamped = mapBoundsClamp(
                        offsetX = raw.x,
                        offsetY = raw.y,
                        viewportWidth = viewportWidth,
                        viewportHeight = viewportHeight,
                        scale = scale,
                    )
                    Offset(clamped[0], clamped[1])
                }
                if (bitmap != null) {
                    Image(
                        bitmap = bitmap,
                        contentDescription = null,
                        modifier = Modifier
                            .fillMaxSize()
                            .semantics {
                                contentDescription = map.prompt
                                stateDescription = zoomLabel
                                customActions = zoomActions
                            }
                            .testTag(GodTags.MAP_CANVAS)
                            // One gesture detector, not two.
                            //
                            // detectTransformGestures and detectDragGestures
                            // were both attached to this node. Whichever crossed
                            // touch slop first consumed the change, which
                            // cancelled the other: a fast flick gave panning but
                            // left the velocity tracker empty, so the entire
                            // animateDecay fling block was unreachable and the
                            // map had no inertia; a slow drag let the transform
                            // detector see canceled=true and park, so pinch-zoom
                            // did not register for that gesture either.
                            //
                            // The fling never fired even once, so folding the
                            // pan/zoom into a single detector is not a
                            // regression: it makes pinch and panning reliable
                            // on every gesture.
                            .pointerInput(Unit) {
                                detectTransformGestures(panZoomLock = true) { _, pan, zoom, _ ->
                                    scale = (scale * zoom).coerceIn(MIN_ZOOM, MAX_ZOOM)
                                    offset = clamp(offset + pan)
                                }
                            }
                            .graphicsLayer(
                                scaleX = scale,
                                scaleY = scale,
                                translationX = offset.x,
                                translationY = offset.y,
                            ),
                    )
                } else {
                    GodStatusText(text = stringResource(R.string.map_unresolved))
                }
                // Rulers (REA pass-1 §5.6b; Owlbear SDK Ruler vocabulary):
                // line + "15 ft (3 cells)" label, drawn under the fog overlay
                // (same order as stage.js: tokens, rulers, fog last). Uses
                // the same letterbox + pan/zoom transform as the image and
                // the fog overlay. No rulers draws nothing.
                val rulers = scene?.rulers.orEmpty()
                if (bitmap != null && scene != null && scene.grid.w > 0 && rulers.isNotEmpty()) {
                    val rulerGold = Color(0xFFFFD54F)
                    Canvas(
                        modifier = Modifier
                            .fillMaxSize()
                            .graphicsLayer(
                                scaleX = scale,
                                scaleY = scale,
                                translationX = offset.x,
                                translationY = offset.y,
                            ),
                    ) {
                        val bmpW = bitmap.width.toFloat()
                        val bmpH = bitmap.height.toFloat()
                        val fit = minOf(size.width / bmpW, size.height / bmpH)
                        val originX = (size.width - bmpW * fit) / 2f
                        val originY = (size.height - bmpH * fit) / 2f
                        val cellPx = bmpW * fit / scene.grid.w.toFloat()
                        val labelStyle = TextStyle(color = rulerGold, fontSize = 12.sp)
                        for (ruler in rulers) {
                            val x0 = originX + (ruler.start.x + 0.5f) * cellPx
                            val y0 = originY + (ruler.start.y + 0.5f) * cellPx
                            val x1 = originX + (ruler.end.x + 0.5f) * cellPx
                            val y1 = originY + (ruler.end.y + 0.5f) * cellPx
                            val dashed = ruler.style.equals("DASHED", ignoreCase = true)
                            drawLine(
                                color = rulerGold,
                                start = Offset(x0, y0),
                                end = Offset(x1, y1),
                                strokeWidth = (cellPx * 0.06f).coerceAtLeast(1.5f),
                                pathEffect = if (dashed) {
                                    PathEffect.dashPathEffect(floatArrayOf(cellPx * 0.25f, cellPx * 0.15f), 0f)
                                } else {
                                    null
                                },
                            )
                            drawCircle(color = rulerGold, radius = (cellPx * 0.08f).coerceAtLeast(2f), center = Offset(x0, y0))
                            drawCircle(color = rulerGold, radius = (cellPx * 0.08f).coerceAtLeast(2f), center = Offset(x1, y1))
                            val label = rulerLabel(ruler, scene.grid)
                            val layout = textMeasurer.measure(label, labelStyle)
                            drawText(
                                textMeasurer = textMeasurer,
                                text = label,
                                topLeft = Offset(
                                    (x0 + x1) / 2f - layout.size.width / 2f,
                                    (y0 + y1) / 2f - layout.size.height - 4f,
                                ),
                                style = labelStyle,
                            )
                        }
                    }
                }
                // Fog-of-war polygon overlay (clean-room, REA pass-1 §5.3).
                // The flat map is a PNG drawn with ContentScale.Fit, so the
                // fog rings are mapped through the same letterbox math, then
                // the same pan/zoom graphicsLayer as the image. Even-odd
                // fill leaves cut holes (revealed areas) transparent. A fog
                // with no polygons draws nothing (density-only behavior).
                val fogPolygons = scene?.fog?.polygons.orEmpty()
                if (bitmap != null && scene != null && scene.grid.w > 0 && fogPolygons.isNotEmpty()) {
                    val fog = scene.fog!!
                    val fogColor = runCatching {
                        Color(android.graphics.Color.parseColor(fog.color))
                    }.getOrDefault(Color(0xFF0A0D14)).copy(alpha = 0.88f)
                    Canvas(
                        modifier = Modifier
                            .fillMaxSize()
                            .graphicsLayer(
                                scaleX = scale,
                                scaleY = scale,
                                translationX = offset.x,
                                translationY = offset.y,
                            ),
                    ) {
                        val bmpW = bitmap.width.toFloat()
                        val bmpH = bitmap.height.toFloat()
                        val fit = minOf(size.width / bmpW, size.height / bmpH)
                        val originX = (size.width - bmpW * fit) / 2f
                        val originY = (size.height - bmpH * fit) / 2f
                        val cellPx = bmpW * fit / scene.grid.w.toFloat()
                        val path = fogOverlayPath(fogPolygons, originX, originY, cellPx)
                        if (fog.filled) drawPath(path, fogColor, style = Fill)
                        if (fog.strokeWidth > 0f) {
                            drawPath(
                                path,
                                fogColor.copy(alpha = 1f),
                                style = Stroke(width = fog.strokeWidth),
                            )
                        }
                    }
                }
            }
            }
        }
        // Replaces view.announceForAccessibility(). The zero height keeps it out
        // of the layout visually; the live region is what makes TalkBack speak
        // the new text when `announcement` changes.
        if (announcement.isNotEmpty()) {
            Text(
                text = announcement,
                modifier = Modifier
                    .size(0.dp)
                    .semantics { liveRegion = LiveRegionMode.Polite },
            )
        }
    }
}

private fun zoomPercentAnnouncement(context: Context, scale: Float): String =
    context.getString(R.string.a11y_map_zoom, (scale * 100f).toInt())

/** Build one even-odd path from fog polygons (outer rings + holes). */
private fun fogOverlayPath(
    polygons: List<MapFogPolygonDto>,
    originX: Float,
    originY: Float,
    cellPx: Float,
): Path = Path().apply {
    fillType = PathFillType.EvenOdd
    for (polygon in polygons) {
        addRing(polygon.points, originX, originY, cellPx)
        for (hole in polygon.holes) addRing(hole, originX, originY, cellPx)
    }
}

private fun Path.addRing(
    points: List<List<Float>>,
    originX: Float,
    originY: Float,
    cellPx: Float,
) {
    if (points.size < 3) return
    val first = points.first()
    if (first.size < 2) return
    moveTo(originX + first[0] * cellPx, originY + first[1] * cellPx)
    for (point in points.drop(1)) {
        if (point.size < 2) continue
        lineTo(originX + point[0] * cellPx, originY + point[1] * cellPx)
    }
    close()
}

/** "15 ft (3 cells)" for a ruler, mirroring hub distance_cells + scale. */
private fun rulerLabel(ruler: MapRulerDto, grid: MapGridDto): String {
    val dx = kotlin.math.abs(ruler.end.x - ruler.start.x)
    val dy = kotlin.math.abs(ruler.end.y - ruler.start.y)
    val cells = when ((ruler.measurement.ifBlank { grid.measurement }).lowercase()) {
        "chebyshev" -> maxOf(dx, dy).toFloat()
        "manhattan" -> (dx + dy).toFloat()
        "euclidean" -> kotlin.math.hypot(dx.toFloat(), dy.toFloat())
        else -> {
            // Alternating (PF2e): diagonal steps cost 1, 2, 1, 2, ... cells.
            val straight = maxOf(dx, dy) - minOf(dx, dy)
            val diagonals = minOf(dx, dy)
            (straight + (diagonals / 2) * 3 + (diagonals % 2)).toFloat()
        }
    }
    val scaleFeet = grid.scale.trim().takeWhile { it.isDigit() || it == '.' }
        .toFloatOrNull() ?: 5f
    val feet = cells * scaleFeet
    fun fmt(value: Float): String =
        if (value == value.toInt().toFloat()) value.toInt().toString()
        else "%.1f".format(value)
    return "${fmt(feet)} ft (${fmt(cells)} cells)"
}
