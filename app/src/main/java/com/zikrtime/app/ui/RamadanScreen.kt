package com.zikrtime.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.selection.toggleable
import androidx.compose.ui.semantics.Role
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.FilterChip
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
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.zikrtime.app.R
import com.zikrtime.app.data.Ramadan
import com.zikrtime.app.data.Store
import com.zikrtime.app.prayer.Prayer
import com.zikrtime.app.prayer.PrayerSchedule
import com.zikrtime.app.data.FastingWindow
import com.zikrtime.app.prayer.RegionalTimes
import com.zikrtime.app.prayer.OnlineTimes
import androidx.lifecycle.repeatOnLifecycle
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import com.zikrtime.app.ui.theme.Cream
import com.zikrtime.app.ui.theme.Gold
import com.zikrtime.app.ui.theme.Tabular
import kotlinx.coroutines.delay
import java.time.Duration
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter

/** Обратный отсчёт «ч:мм:сс». */
private fun hms(d: Duration): String {
    val s = d.seconds.coerceAtLeast(0)
    return "%d:%02d:%02d".format(s / 3600, s % 3600 / 60, s % 60)
}

@Composable
private fun fastingRow(now: ZonedDateTime, period: Ramadan.Period?): FastingWindow {
    val day = now.toLocalDate()
    val days = remember(day, now.zone, period, Store.location, Store.method, Store.madhab,
        Store.onlineTimes, RegionalTimes.preferred, RegionalTimes.alternate, OnlineTimes.version,
        Store.adjustment(Prayer.FAJR), Store.adjustment(Prayer.MAGHRIB)) {
        fun row(d: java.time.LocalDate): FastingWindow {
            val times = PrayerSchedule.forDate(d)
            return FastingWindow(d, times[Prayer.FAJR], times[Prayer.MAGHRIB])
        }
        if (period == null) listOf(row(day)) else {
            val first = maxOf(period.start, day.minusDays(1))
            (0L..3L).map { first.plusDays(it) }.filter { it <= period.end }.map(::row)
        }
    }
    return FastingWindow.select(now, days)
}

@Composable
@OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
fun RamadanScreen() {
    val nav = LocalNav.current
    val zone = PrayerSchedule.zone()
    var now by remember(zone) { mutableStateOf(ZonedDateTime.now(zone)) }
    val lifecycle = androidx.compose.ui.platform.LocalLifecycleOwner.current.lifecycle
    LaunchedEffect(lifecycle, zone) {
        lifecycle.repeatOnLifecycle(androidx.lifecycle.Lifecycle.State.RESUMED) {
            while (true) {
                now = ZonedDateTime.now(zone)
                delay(1000 - System.currentTimeMillis() % 1000)
            }
        }
    }
    val today = now.toLocalDate()
    val shift = Store.ramadanShift
    val period = remember(today, shift) { Ramadan.currentOrNext(today) }
    val state = fastingRow(now, period)
    val target = state.next(now)
    val stackTimes = androidx.compose.ui.platform.LocalDensity.current.fontScale > 1.3f ||
        androidx.compose.ui.platform.LocalConfiguration.current.screenWidthDp < 350
    val context = androidx.compose.ui.platform.LocalContext.current
    val dateFmt = remember { DateTimeFormatter.ofPattern("d MMMM", com.zikrtime.app.i18n.Lang.locale(context)) }

    ScreenScaffold(title = stringResource(R.string.ramadan_title), onBack = { nav.back() }, showHeading = false) {
        LandscapePanel(R.drawable.horizon_night) {
            Column(Modifier.padding(22.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                val day = period?.dayOf(today)
                androidx.compose.material3.Icon(painterResource(R.drawable.ic_prayer_isha), null, tint = Gold)
                Text(
                    when {
                        period == null -> stringResource(R.string.ramadan_title)
                        day != null -> stringResource(R.string.ramadan_day, day, period.days)
                        else -> stringResource(R.string.ramadan_until, (period.start.toEpochDay() - today.toEpochDay()).toInt())
                    },
                    style = MaterialTheme.typography.titleLarge,
                    color = Cream,
                    textAlign = TextAlign.Center,
                )
                Spacer(Modifier.height(14.dp))
                if (target != null && period?.dayOf(today) != null) {
                    Text(
                        stringResource(if (state.contains(now)) R.string.ramadan_to_iftar else R.string.ramadan_to_suhur_end),
                        style = MaterialTheme.typography.labelLarge, color = Cream.copy(alpha = 0.85f),
                    )
                    Text(hms(Duration.between(now, target)), fontSize = if (stackTimes) 32.sp else 44.sp,
                        fontWeight = FontWeight.Light, color = Gold, style = Tabular)
                }
                Text(if (period != null && day == null) stringResource(R.string.ramadan_starts, state.date.format(dateFmt)) else state.date.format(dateFmt),
                    style = MaterialTheme.typography.bodyMedium, color = Cream)
                Spacer(Modifier.height(12.dp))
                if (stackTimes) {
                    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(18.dp)) {
                        TimeCell(stringResource(R.string.ramadan_suhur), clock(state.dawn), R.drawable.ic_prayer_fajr)
                        TimeCell(stringResource(R.string.ramadan_iftar), clock(state.sunset), R.drawable.ic_prayer_maghrib)
                    }
                } else {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
                        TimeCell(stringResource(R.string.ramadan_suhur), clock(state.dawn), R.drawable.ic_prayer_fajr)
                        TimeCell(stringResource(R.string.ramadan_iftar), clock(state.sunset), R.drawable.ic_prayer_maghrib)
                    }
                }
            }
        }

        if (period != null) {
            val fasted = period.let { p -> (0 until p.days).count { Ramadan.fasted(p.start.plusDays(it.toLong())) } }
            val calendarColumns = if (androidx.compose.ui.platform.LocalDensity.current.fontScale > 1.3f || androidx.compose.ui.platform.LocalConfiguration.current.screenWidthDp < 380) 4 else 6
            ZCard {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(R.string.ramadan_fasts_title), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    Text(stringResource(R.string.ramadan_fasts_count, fasted, period.days), style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                }
                Spacer(Modifier.height(4.dp))
                Text(stringResource(R.string.ramadan_fasts_hint), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(12.dp))
                (1..period.days).chunked(calendarColumns).forEach { row ->
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        row.forEach { n ->
                            val date = period.start.plusDays(n - 1L)
                            val done = Ramadan.fasted(date)
                            val canMark = !date.isAfter(today)
                            val isToday = date == today
                            Box(
                                Modifier
                                    .weight(1f)
                                    .aspectRatio(1f)
                                    .clip(CircleShape)
                                    .background(
                                        when {
                                            done -> Gold
                                            canMark -> MaterialTheme.colorScheme.surfaceContainerHigh
                                            else -> MaterialTheme.colorScheme.surfaceContainerLow
                                        },
                                    )
                                    .then(if (isToday) Modifier.border(2.dp, MaterialTheme.colorScheme.primary, CircleShape) else Modifier)
                                    .semantics { contentDescription = date.format(dateFmt) }
                                    .toggleable(value = done, enabled = canMark, role = Role.Checkbox, onValueChange = { Ramadan.toggle(date) }),
                                contentAlignment = Alignment.Center,
                            ) {
                                if (done) androidx.compose.material3.Icon(painterResource(R.drawable.ic_check), null,
                                    tint = Color(0xFF2B1E00), modifier = Modifier.align(Alignment.BottomEnd).size(14.dp))
                                Text(
                                    n.toString(),
                                    style = MaterialTheme.typography.labelLarge,
                                    color = when {
                                        done -> Color(0xFF2B1E00)
                                        canMark -> MaterialTheme.colorScheme.onSurface
                                        else -> MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.5f)
                                    },
                                )
                            }
                        }
                        repeat(calendarColumns - row.size) { Spacer(Modifier.weight(1f)) }
                    }
                    Spacer(Modifier.height(8.dp))
                }
            }
        }

        ZCard {
            Text(stringResource(R.string.ramadan_start_title), style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(8.dp))
            androidx.compose.foundation.layout.FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf(-1 to R.string.ramadan_shift_earlier, 0 to R.string.ramadan_shift_none, 1 to R.string.ramadan_shift_later).forEach { (v, label) ->
                    FilterChip(selected = shift == v, onClick = { Store.ramadanShift = v }, label = { Text(stringResource(label)) })
                }
            }
            Spacer(Modifier.height(8.dp))
            Text(stringResource(R.string.ramadan_note), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun TimeCell(label: String, time: String, icon: Int) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        androidx.compose.material3.Icon(painterResource(icon), contentDescription = null, tint = Gold, modifier = Modifier.height(24.dp).width(24.dp))
        Text(label, style = MaterialTheme.typography.labelMedium, color = Cream.copy(alpha = 0.8f))
        Text(time, style = MaterialTheme.typography.titleLarge.merge(Tabular), color = Cream)
    }
}

/** Карточка на главном экране: во время Рамадана и за две недели до него. */
@Composable
fun RamadanHomeCard(now: ZonedDateTime, onOpen: () -> Unit) {
    val today = now.toLocalDate()
    val period = remember(today, Store.ramadanShift) { Ramadan.currentOrNext(today) } ?: return
    val day = period.dayOf(today)
    val daysUntil = (period.start.toEpochDay() - today.toEpochDay()).toInt()
    if (day == null && daysUntil > 14) return
    val state = fastingRow(now, period)
    val target = state.next(now)
    ZCard(onClick = onOpen, padding = androidx.compose.foundation.layout.PaddingValues(horizontal = 16.dp, vertical = 14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("🌙", fontSize = 26.sp)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(
                    if (day != null) stringResource(R.string.ramadan_day, day, period.days) else stringResource(R.string.ramadan_until, daysUntil),
                    style = MaterialTheme.typography.titleSmall,
                )
                if (day != null && target != null) Text(
                    stringResource(
                        if (state.contains(now)) R.string.ramadan_home_iftar else R.string.ramadan_home_suhur,
                        clock(if (state.contains(now)) state.sunset else state.dawn),
                        durationText(FastingWindow.minutes(now, target)),
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}
