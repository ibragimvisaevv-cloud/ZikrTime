@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)
package com.zikrtime.app.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.gestures.scrollable
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.*
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.unit.*
import com.zikrtime.app.ui.theme.LocalDarkTheme

/** Edge-to-edge scene and one continuous scroll surface. Hero height follows text scale. */
@Composable
fun HorizonSection(title: String, subtitle: String? = null, image: Int, heroHeight: Dp = 340.dp,
    hero: @Composable ColumnScope.() -> Unit = {}, content: @Composable ColumnScope.() -> Unit) {
    val scroll = rememberScrollState()
    val density = LocalDensity.current
    val view = LocalView.current
    val dark = LocalDarkTheme.current
    val motion = motionEnabled()
    val scheme = MaterialTheme.colorScheme
    var heroPx by remember { mutableIntStateOf(0) }
    val status = WindowInsets.statusBars.asPaddingValues().calculateTopPadding()
    val compactPx = with(density) { (status + 60.dp).toPx() }
    val transitionPx = with(density) { 64.dp.toPx() }
    val collapsed by remember(compactPx) { derivedStateOf { heroPx > 0 && scroll.value >= heroPx - compactPx } }
    val headerProgress by remember(compactPx, transitionPx, motion) { derivedStateOf {
        if (heroPx == 0) 0f else if (!motion) { if (collapsed) 1f else 0f }
        else ((scroll.value - (heroPx - compactPx - transitionPx)) / transitionPx).coerceIn(0f, 1f)
    } }
    // Observe thresholds during composition. Alpha changes stay on the graphics layer.
    val headerVisible by remember(compactPx, transitionPx, motion) {
        derivedStateOf { headerProgress > 0f }
    }
    val darkIcons by remember(compactPx, transitionPx, motion, dark) {
        derivedStateOf { !dark && headerProgress > .6f }
    }
    val useDarkIcons = darkIcons
    SideEffect { (view.context as? android.app.Activity)?.let {
        androidx.core.view.WindowCompat.getInsetsController(it.window, view).apply {
            isAppearanceLightStatusBars = useDarkIcons
            isAppearanceLightNavigationBars = !dark
        }
    } }
    Box(Modifier.fillMaxSize().background(scheme.background).imePadding()) {
        Box(Modifier.fillMaxWidth().height(with(density) { heroPx.toDp() }.coerceAtLeast(heroHeight) + 80.dp)
            .graphicsLayer { translationY = if (motion) -scroll.value.coerceAtMost(heroPx) * .18f else 0f }) {
            if (!(com.zikrtime.app.BuildConfig.DEBUG && com.zikrtime.app.QaHooks.hideScene)) {
                Image(painterResource(image), null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
            }
            Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(
                Color(0xAB0A1F25), Color(0x920B1B1F), Color(0xC4171B18)))))
        }
        Column(Modifier.fillMaxSize().drawWithContent {
            // Only the landscape reaches behind system icons; scrolling labels stop below them.
            clipRect(top = status.toPx()) { this@drawWithContent.drawContent() }
        }.testTag("section_scroll").semantics { testTagsAsResourceId = true }.verticalScroll(scroll)) {
            CompositionLocalProvider(LocalContentColor provides Porcelain) {
                Column(Modifier.fillMaxWidth().heightIn(min = heroHeight + status).onSizeChanged { heroPx = it.height }
                    .padding(horizontal = 24.dp).padding(top = status + 8.dp, bottom = 30.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        SectionHeading(title, compact = false, modifier = Modifier.weight(1f))
                        ThemeQuickButton(compact = true, onLandscape = true)
                    }
                    if (subtitle != null) Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = Porcelain)
                    hero()
                }
            }
            Column(Modifier.fillMaxWidth().testTag("section_panel").semantics { testTagsAsResourceId = true }
                .clip(RoundedCornerShape(topStart = 32.dp, topEnd = 32.dp)).background(scheme.background)
                .padding(horizontal = 22.dp), verticalArrangement = Arrangement.spacedBy(20.dp)) {
                Spacer(Modifier.height(4.dp))
                content()
                Spacer(Modifier.height(100.dp))
                Spacer(Modifier.windowInsetsBottomHeight(WindowInsets.navigationBars))
            }
        }
        if (headerVisible) Surface(color = scheme.background, modifier = Modifier.fillMaxWidth()
            .scrollable(state = scroll, orientation = Orientation.Vertical, reverseDirection = true)
            .graphicsLayer { alpha = headerProgress }) {
            Row(Modifier.padding(top = status).heightIn(min = 60.dp).padding(horizontal = 24.dp),
                verticalAlignment = Alignment.CenterVertically) {
                SectionHeading(title, compact = true, modifier = Modifier.weight(1f))
                ThemeQuickButton(compact = true)
            }
        }
    }
}

/** Measure the translated title in the width remaining beside the theme button. */
@Composable
private fun SectionHeading(title: String, compact: Boolean, modifier: Modifier) {
    val base = if (compact) MaterialTheme.typography.titleLarge else MaterialTheme.typography.headlineLarge
    val measurer = rememberTextMeasurer()
    BoxWithConstraints(modifier) {
        val width = constraints.maxWidth
        // Respect font scaling. If even the lower bound is too wide, let the text wrap.
        val range = if (compact) 18..22 else 24..40
        var low = range.first
        var high = range.last
        while (low < high) {
            val mid = (low + high + 1) / 2
            val measured = measurer.measure(title, style = base.copy(fontSize = mid.sp), softWrap = false)
            if (measured.size.width <= width) low = mid else high = mid - 1
        }
        Text(
            text = title,
            modifier = Modifier.testTag(if (compact) "section_compact_title" else "section_title")
                .semantics { heading() },
            style = base.copy(fontSize = low.sp, lineHeight = (low * 1.18f).sp, lineBreak = LineBreak.Heading),
            color = if (compact) LocalContentColor.current else Porcelain,
        )
    }
}

/** Typographic destination tile. Its grid remains distinct with illustration disabled. */
@Composable
fun HorizonDestination(title: String, icon: Int, modifier: Modifier = Modifier, subtitle: String? = null,
    prominent: Boolean = false, onClick: () -> Unit) {
    val scheme = MaterialTheme.colorScheme
    val shape = MaterialTheme.shapes.large
    val interaction = remember { androidx.compose.foundation.interaction.MutableInteractionSource() }
    val fill = if (prominent) scheme.secondaryContainer else scheme.surfaceContainerLow
    Column(modifier.pressScale(interaction).clip(shape).background(fill).border(1.dp, scheme.outlineVariant.copy(alpha = .55f), shape)
        .clickable(interactionSource = interaction, indication = ripple(), role = Role.Button, onClick = onClick).heightIn(min = 138.dp).padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Icon(painterResource(icon), null, tint = scheme.primary, modifier = Modifier.size(26.dp))
            Icon(Icons.AutoMirrored.Filled.ArrowForward, null, tint = scheme.secondary, modifier = Modifier.size(18.dp))
        }
        Text(title, style = MaterialTheme.typography.titleMedium)
        if (subtitle != null) Text(subtitle, style = MaterialTheme.typography.bodySmall, color = scheme.onSurfaceVariant)
    }
}

@Composable
fun HorizonFeature(title: String, icon: Int, onClick: () -> Unit) {
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable(onClick = onClick).padding(vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Icon(painterResource(icon), null, tint = Sand, modifier = Modifier.size(28.dp))
            Text(title, style = MaterialTheme.typography.headlineLarge, color = Porcelain)
        }
        Surface(color = Sand, shape = RoundedCornerShape(50)) {
            Icon(Icons.AutoMirrored.Filled.ArrowForward, null, tint = Color(0xFF163C32), modifier = Modifier.padding(16.dp).size(24.dp))
        }
    }
}
