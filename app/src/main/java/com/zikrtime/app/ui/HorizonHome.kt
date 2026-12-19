@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)

package com.zikrtime.app.ui

import android.provider.Settings
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.ui.BiasAlignment
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.gestures.scrollable
import androidx.compose.ui.layout.layout
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.*
import androidx.compose.ui.res.*
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*
import com.zikrtime.app.R
import com.zikrtime.app.data.Cities
import com.zikrtime.app.data.Store
import com.zikrtime.app.prayer.*
import com.zikrtime.app.ui.theme.LocalDarkTheme
import java.time.Duration
import java.time.ZonedDateTime

/** One native scroll owner covers both the open landscape and the sheet. No drag sheet,
 * nested scrolling hand-off, blur, or bitmap allocation in a scroll frame. */
@Composable
fun HorizonHome(now: ZonedDateTime, prayer: Prayer, at: ZonedDateTime, times: PrayerTimes,
    content: @Composable ColumnScope.() -> Unit) {
    val scroll = rememberScrollState()
    val density = LocalDensity.current
    val large = density.fontScale > 1.3f
    val dark = LocalDarkTheme.current
    val context = LocalContext.current
    val nav = LocalNav.current
    val scheme = MaterialTheme.colorScheme
    val view = LocalView.current
    val motion = remember(AppEvents.resumeCount) {
        Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) > 0f
    }
    val period = if (com.zikrtime.app.BuildConfig.DEBUG && com.zikrtime.app.QaHooks.skyPreview != null)
        com.zikrtime.app.QaHooks.skyPreview!! else naturalPeriod(now.toInstant(), times[Prayer.FAJR].toInstant(),
            times[Prayer.SUNRISE].toInstant(), times[Prayer.MAGHRIB].toInstant(), times[Prayer.ISHA].toInstant())
    val remaining = ((Duration.between(now, at).toMillis().coerceAtLeast(0) + 59_999L) / 60_000L)
    val countdown = stringResource(R.string.home_in_time, durationText(remaining))
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val status = WindowInsets.statusBars.asPaddingValues().calculateTopPadding()
        val compactHeight = status + if (large) 112.dp else 76.dp
        // Keep the next prayer prominent while bringing the schedule into view sooner.
        val revealHeight = maxOf((maxHeight * .52f).coerceAtMost(550.dp), status + if (large) 330.dp else 310.dp)
        var measuredHero by remember { mutableIntStateOf(0) }
        val collapsePx = (if (measuredHero > 0) measuredHero - with(density) { compactHeight.toPx() }
            else with(density) { (revealHeight - compactHeight).toPx() }).coerceAtLeast(1f)
        val compact by remember(collapsePx) { derivedStateOf { scroll.value / collapsePx >= .86f } }
        // A transparent composable still owns a hit target. Retain the measured space
        // during collapse but stop placing its content once it is fully invisible.
        val shortcutsHidden by remember(collapsePx) { derivedStateOf { scroll.value >= collapsePx * .72f } }
        // A light sheet uses dark status icons only once it reaches the system bar.
        val lightStatus = compact && !dark
        if (nav.stack.isEmpty() && nav.tab == Tab.PRAYER) SideEffect {
            (view.context as? android.app.Activity)?.let { activity ->
                androidx.core.view.WindowCompat.getInsetsController(activity.window, view).apply {
                    isAppearanceLightStatusBars = lightStatus
                    isAppearanceLightNavigationBars = !dark
                }
            }
        }

        val topScrim = remember { Brush.verticalGradient(0f to Color(0xB309242D), .44f to Color(0x2409242D), .66f to Color.Transparent) }
        val sideScrim = remember { Brush.horizontalGradient(listOf(Color(0xCD071D24), Color(0x89072126), Color.Transparent)) }
        val artHeight = maxOf(revealHeight, with(density) { measuredHero.toDp() }) + 24.dp
        // Crop around the mosque in the part of the window above the sheet, not behind it.
        val stackShortcuts = large || maxWidth < 345.dp
        val wideArt = maxWidth > artHeight * 1.16f
        val imageId = when {
            wideArt && period == NaturalPeriod.NIGHT -> R.drawable.horizon_night
            wideArt -> R.drawable.horizon_dawn
            period == NaturalPeriod.NIGHT -> R.drawable.horizon_portrait_night
            else -> R.drawable.horizon_portrait_day
        }
        // Once the opaque panel covers the image, avoid drawing its gradients and
        // parallax layer. Keep the 34dp corners and 2dp of antialiasing visible.
        Box(Modifier.matchParentSize().drawWithContent {
            val hero = if (measuredHero > 0) measuredHero.toFloat() else revealHeight.toPx()
            val bottom = (hero + 36.dp.toPx() - scroll.value).coerceIn(0f, size.height)
            if (bottom > compactHeight.toPx() || scroll.value < collapsePx) {
                clipRect(bottom = bottom) { this@drawWithContent.drawContent() }
            }
        }.background(Color(0xFF353E36))) {
            if (!(com.zikrtime.app.BuildConfig.DEBUG && com.zikrtime.app.QaHooks.hideScene)) {
                Image(painterResource(imageId), null, Modifier.fillMaxWidth().height(artHeight).graphicsLayer {
                    // Image overfill keeps the frame covered throughout its small parallax travel.
                    scaleX = 1.04f; scaleY = 1.04f
                    translationY = if (motion) -scroll.value.coerceAtMost(collapsePx.toInt()) * .055f else 0f
                }, contentScale = ContentScale.Crop, alignment = if (wideArt) Alignment.Center else BiasAlignment(0f, .34f))
            }
            Box(Modifier.matchParentSize().drawBehind {
                val p = (scroll.value / collapsePx).coerceIn(0f, 1f)
                // Local protection for typography, leaving the mosque and warm light exposed.
                clipRect(bottom = minOf(artHeight.toPx(), size.height)) {
                    drawRect(topScrim)
                    drawRect(sideScrim)
                    val tint = when (period) {
                        NaturalPeriod.DAWN -> Color(0x12E6B18D)
                        NaturalPeriod.SUNSET -> Color(0x28C67A49)
                        else -> Color.Transparent
                    }
                    if (tint != Color.Transparent) drawRect(tint)
                    if (p > 0f) drawRect(Color(0xFF061D24).copy(alpha = p * .28f))
                }
            })
        }

        Column(Modifier.fillMaxSize().drawWithContent {
            clipRect(top = status.toPx()) { this@drawWithContent.drawContent() }
        }.testTag("horizon_scroll").semantics { testTagsAsResourceId = true }
            .verticalScroll(scroll)) {
            Column(Modifier.fillMaxWidth().heightIn(min = revealHeight).onSizeChanged { measuredHero = it.height }.padding(horizontal = 24.dp)
                .padding(top = status + 8.dp)
                .layout { child, constraints ->
                    val placeable = child.measure(constraints)
                    layout(placeable.width, placeable.height) {
                        if (!shortcutsHidden) placeable.place(0, 0)
                    }
                }
                .graphicsLayer {
                    compositingStrategy = CompositingStrategy.ModulateAlpha
                    alpha = ((.72f - scroll.value / collapsePx) / .12f).coerceIn(0f, 1f)
                }
                .then(if (shortcutsHidden) Modifier.clearAndSetSemantics {} else Modifier),
                verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(R.string.app_name), color = Porcelain, modifier = Modifier.weight(1f),
                        style = MaterialTheme.typography.titleLarge)
                    IconButton(onClick = { nav.open(Screen.READING_REMINDERS) },
                        modifier = Modifier.testTag("home_reading_reminders")) {
                        Icon(Icons.Default.Notifications, clarityCopy(UiClarity0825.Reading),
                            tint = Porcelain, modifier = Modifier.size(22.dp))
                    }
                    ThemeQuickButton(compact = true, onLandscape = true)
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    TextButton(onClick = { nav.open(Screen.CITY) },
                        modifier = Modifier.testTag("home_change_city"),
                        contentPadding = PaddingValues(end = 8.dp)) {
                        Icon(painterResource(R.drawable.ic_mosque), null, tint = Sand, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(6.dp))
                        Column {
                            Text(Cities.displayName(context, Store.location), color = Porcelain,
                                style = MaterialTheme.typography.labelLarge, maxLines = 2)
                            Text(clarityCopy(UiClarity0825.ChangeCity), color = Sand,
                                style = MaterialTheme.typography.labelSmall)
                        }
                    }
                }
                Text(gregorianDate(now.toLocalDate()) + " · " + hijriDate(now.toLocalDate()),
                    color = Porcelain, style = MaterialTheme.typography.labelMedium)
                Text(stringResource(R.string.home_next_prayer), color = Porcelain.copy(alpha = .88f), style = MaterialTheme.typography.labelLarge)
                Text(prayerName(prayer), color = Porcelain, style = MaterialTheme.typography.headlineLarge,
                    fontSize = 28.sp)
                BigClock(at, if (large) 44.sp else 60.sp, Porcelain, modifier = Modifier.testTag("horizon_time").semantics { testTagsAsResourceId = true }, weight = FontWeight.Normal)
                Text(countdown, color = Sand, style = MaterialTheme.typography.labelLarge,
                    modifier = Modifier.clip(RoundedCornerShape(18.dp)).background(Color(0xB319211D))
                        .padding(horizontal = 12.dp, vertical = 7.dp))
                Spacer(Modifier.weight(1f))
                // One direct path to each mode. Spoken labels remain complete in large-text layouts.
                QuranShortcuts(stackShortcuts, nav)
                Spacer(Modifier.height(10.dp))
            }
            Column(Modifier.fillMaxWidth().testTag("horizon_panel").semantics { testTagsAsResourceId = true }
                .clip(RoundedCornerShape(topStart = 34.dp, topEnd = 34.dp))
                .background(scheme.background)
                .padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
                Spacer(Modifier.height(4.dp))
                content()
                Spacer(Modifier.height(if (large) 140.dp else 96.dp))
                Spacer(Modifier.windowInsetsBottomHeight(WindowInsets.navigationBars))
            }
        }

        val compactAlpha by remember(collapsePx) { derivedStateOf {
            ((scroll.value / collapsePx - .72f) / .22f).coerceIn(0f, 1f)
        } }
        val showCompact by remember(collapsePx) { derivedStateOf { scroll.value > collapsePx * .72f } }
        if (showCompact) {
            Column(Modifier.fillMaxWidth().height(compactHeight)
                // Intercept touches above the schedule while allowing a drag to reveal the artwork.
                .scrollable(state = scroll, orientation = Orientation.Vertical, reverseDirection = true)
                .graphicsLayer { compositingStrategy = CompositingStrategy.ModulateAlpha; alpha = compactAlpha }
                .background(scheme.background)
                .padding(top = status).padding(horizontal = 20.dp)
                .testTag("horizon_compact").semantics { testTagsAsResourceId = true },
                verticalArrangement = Arrangement.Center) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Column(Modifier.weight(1f)) {
                        Text(stringResource(R.string.home_next_prayer), style = MaterialTheme.typography.labelSmall,
                            color = scheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text(prayerName(prayer), style = MaterialTheme.typography.titleMedium,
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    BigClock(at, if (large) 22.sp else 30.sp, scheme.onSurface, weight = FontWeight.Medium)
                    ThemeQuickButton(compact = true)
                }
            }
        }
    }
}

@Composable
private fun QuranShortcuts(stacked: Boolean, nav: Nav) {
    val read = stringResource(R.string.ql_read_title)
    val listen = stringResource(R.string.qaudio_title)
    @Composable fun ReadingAction(text: String, audio: Boolean, modifier: Modifier) {
        Row(modifier
            .heightIn(min = 50.dp)
            .testTag(if (audio) "home_quran_listen" else "home_quran_open")
            .semantics { testTagsAsResourceId = true }
            .clickable(role = Role.Button) { if (audio) nav.openQuranAudio() else nav.open(Screen.QURAN) }
            .padding(vertical = 9.dp, horizontal = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.Center) {
            if (audio) Icon(Icons.Default.PlayArrow, null, tint = Sand, modifier = Modifier.size(21.dp))
            else Icon(painterResource(R.drawable.ic_nav_knowledge), null, tint = Sand, modifier = Modifier.size(20.dp))
            Spacer(Modifier.width(6.dp))
            Text(text, style = MaterialTheme.typography.labelLarge, color = Porcelain)
        }
    }
    val rail = Modifier.widthIn(max = 488.dp).fillMaxWidth()
        .clip(RoundedCornerShape(18.dp)).background(Color(0xDD092931))
    if (stacked) {
        Column(rail) {
            ReadingAction(read, false, Modifier.fillMaxWidth())
            HorizontalDivider(Modifier.padding(horizontal = 16.dp), color = Sand.copy(alpha = .25f))
            ReadingAction(listen, true, Modifier.fillMaxWidth())
        }
    } else Row(rail, verticalAlignment = Alignment.CenterVertically) {
        ReadingAction(read, false, Modifier.weight(1f))
        Box(Modifier.width(1.dp).height(24.dp).background(Sand.copy(alpha = .35f)))
        ReadingAction(listen, true, Modifier.weight(1f))
    }
}
