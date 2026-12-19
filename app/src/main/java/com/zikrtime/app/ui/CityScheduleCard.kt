@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class, androidx.compose.foundation.layout.ExperimentalLayoutApi::class)

package com.zikrtime.app.ui

import android.content.Intent
import android.net.Uri
import android.widget.Toast
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import com.zikrtime.app.R
import com.zikrtime.app.alarm.FajrAlarm
import com.zikrtime.app.data.Cities
import com.zikrtime.app.data.Store
import com.zikrtime.app.i18n.Lang
import com.zikrtime.app.prayer.*
import com.zikrtime.app.widget.Widgets
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.time.Instant
import java.time.LocalDate
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/** The city confirmation and Settings share the same actual-day decision as Home. */
@Composable
internal fun CityScheduleCard() {
    val context = LocalContext.current
    val city = Store.location
    val name = Cities.displayName(context, city)
    val version = OnlineTimes.version
    val zone = PrayerSchedule.zone()
    val resume = AppEvents.resumeCount
    var date by remember(zone, resume) { mutableStateOf(LocalDate.now(zone)) }
    LaunchedEffect(zone, resume) {
        while (true) {
            date = LocalDate.now(zone)
            val untilMidnight = date.plusDays(1).atStartOfDay(zone).toInstant().toEpochMilli() - System.currentTimeMillis()
            delay(untilMidnight.coerceIn(1000L, 60000L))
        }
    }
    val id = RegionalTimes.cityId()
    val main = id?.let { RegionalFeeds.source(it, date) }
    val other = id?.let { RegionalFeeds.alternative(it, date) }
    val alternative = RegionalTimes.alternate
    val local = if (alternative) other else main
    val publisher = PrayerSchedule.publisher(date)
    val preferred = RegionalTimes.preferred
    val asr = Store.madhab
    val method = Store.method
    val online = Store.onlineTimes
    val shifts = Prayer.entries.map { Store.adjustment(it) }
    val corrected = shifts.any { it != 0 }
    val schedule = remember(date, zone, city, version, preferred, alternative, asr, method, online, shifts) {
        PrayerSchedule.forDate(date, zone)
    }
    val updated = PrayerSchedule.updatedAt(date)
    val onlineCalculation = publisher == null && OnlineTimes.day(date) != null
    val link = when {
        publisher != null -> local?.url
        onlineCalculation -> "https://aladhan.com/prayer-times-api"
        else -> null
    }
    val scope = rememberCoroutineScope()
    var refreshing by remember(city) { mutableStateOf(false) }
    var noChange by remember(city, date) { mutableStateOf(false) }
    var edit by rememberSaveable(city.id, city.name) { mutableStateOf(false) }
    var advanced by rememberSaveable(city.id, city.name) { mutableStateOf(false) }
    var serial by remember(city) { mutableIntStateOf(0) }

    fun applyChanges(fetch: Boolean = true, force: Boolean = false) {
        noChange = false
        // An offline change must reach the alarm and widget even if a network call hangs.
        PrayerAlarms.scheduleNext(context)
        FajrAlarm.schedule(context)
        FridayReminders.schedule(context)
        Widgets.updateAll(context)
        if (!fetch) return
        val ticket = ++serial
        val job = OnlineTimes.refreshSchedule(context, force)
        refreshing = true
        scope.launch {
            job.join()
            if (ticket == serial) {
                refreshing = false
                noChange = force && updated == PrayerSchedule.updatedAt(date) && publisher == PrayerSchedule.publisher(date)
            }
        }
    }

    val topic = stringResource(R.string.s_calc_place, name)
    val cityTitle = (local ?: main)?.let { stringResource(R.string.s_city_plan, if (id == "london") it.name else it.name.substringBefore(" · ")) }
    val sourceLabel = scheduleSourceLabel(date, schedule.polarEstimate)
    val shortDate = date.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(Lang.locale(context)))
    ZCard(modifier = Modifier.testTag("city_schedule_card").semantics { testTagsAsResourceId = true }) {
        Text(name, style = MaterialTheme.typography.headlineSmall)
        Text("$shortDate · UTC${zone.rules.getOffset(Instant.now()).id.replace("Z", "+00:00")}", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.height(12.dp))
        Text(if (publisher == null) topic else cityTitle ?: publisher, style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.primary, modifier = Modifier.testTag("city_schedule_mode"))
        if (publisher == null || corrected) {
            Text(sourceLabel, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.testTag("city_schedule_origin"))
        } else if (" · " in publisher && id != "london") {
            Text(publisher.substringAfter(" · "), style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.testTag("city_schedule_origin"))
        }
        if (id == null) CoordinateZoneChoice(city) {
            edit = false
            advanced = false
            applyChanges()
        }
        val status = when {
            updated != null -> stringResource(R.string.prayer_source_updated, Instant.ofEpochMilli(updated).atZone(zone)
                .format(DateTimeFormatter.ofLocalizedDateTime(FormatStyle.SHORT).withLocale(Lang.locale(context))))
            PrayerSchedule.isBundled(date) -> stringResource(R.string.s_included, date.year.toString())
            publisher != null || onlineCalculation -> stringResource(R.string.s_no_stamp)
            else -> null
        }
        status?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
        if (remember(schedule, publisher, updated) { PrayerSchedule.checkLocalTable(date) }) {
            Text(stringResource(R.string.official_check_locally), style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(vertical = 8.dp))
        }
        if (preferred && id != null && RegionalFeeds.source(id) != null && publisher == null) {
            Text(stringResource(R.string.s_missing), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.secondary)
        }
        if (publisher == null) {
            Text(methodDetails(method) + " · " + madhabName(asr), style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Spacer(Modifier.height(14.dp))
        val wide = LocalDensity.current.fontScale < 1.28f && android.text.format.DateFormat.is24HourFormat(context) &&
            shifts.all { it == 0 } && schedule.times.values.all { it.toLocalDate() == date }
        if (wide) {
            Prayer.entries.chunked(3).forEachIndexed { index, group ->
                if (index != 0) Spacer(Modifier.height(12.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    group.forEach { p ->
                        Column(Modifier.weight(1f).semantics(mergeDescendants = true) {}) {
                            Text(prayerName(p), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            Text(clock(schedule[p]), style = MaterialTheme.typography.titleMedium, modifier = Modifier.testTag("city_time_${p.name}"))
                        }
                    }
                }
            }
        } else {
            Prayer.entries.forEach { p ->
                val delta = Store.adjustment(p)
                FlowRow(Modifier.fillMaxWidth().padding(vertical = 3.dp).semantics(mergeDescendants = true) {},
                    horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(prayerName(p), style = MaterialTheme.typography.bodyMedium)
                    Text(timeEffect(schedule[p], date, delta), style = MaterialTheme.typography.titleSmall, modifier = Modifier.testTag("city_time_${p.name}"))
                }
            }
        }
        Spacer(Modifier.height(8.dp))
        if (corrected) TextButton(onClick = { Store.clearAdjustments(); applyChanges(fetch = false) },
            modifier = Modifier.testTag("prayer_reset_minutes")) { Text(stringResource(R.string.s_reset)) }
        if (cityTitle != null && (!preferred || local == null)) {
            TonalButton(cityTitle, onClick = { RegionalTimes.alternate = local?.alternate == true; RegionalTimes.preferred = true; applyChanges() },
                modifier = Modifier.testTag("prayer_use_city"))
        }
        FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            TextButton(onClick = { edit = true; advanced = local == null }, modifier = Modifier.testTag("prayer_change_source")) {
                Text(stringResource(R.string.s_change))
            }
            if (online) TextButton(onClick = { applyChanges(force = true) }, enabled = !refreshing,
                modifier = Modifier.testTag("prayer_refresh_source")) {
                Text(stringResource(if (refreshing) R.string.prayer_source_loading else R.string.s_refresh))
            }
            if (link != null) TextButton(onClick = {
                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(link))) }
                    .onFailure { Toast.makeText(context, R.string.s_try_again, Toast.LENGTH_SHORT).show() }
            }, modifier = Modifier.testTag("prayer_origin_url")) { Text(stringResource(R.string.s_link)) }
        }
        if (noChange) Text(stringResource(R.string.s_no_change), style = MaterialTheme.typography.bodySmall)
    }

    if (edit) HorizonSheet(stringResource(R.string.prayer_source), { edit = false }) {
        Text("$name · $shortDate", style = MaterialTheme.typography.titleMedium)
        if (cityTitle != null) {
            ZCard(padding = PaddingValues(8.dp)) {
                Column(Modifier.testTag("prayer_regional_mode")) {
                    RadioLine(stringResource(R.string.s_city_plan, main?.name ?: cityTitle), preferred && !alternative,
                        if (id == "london") madhabName(AsrMadhab.STANDARD) else stringResource(R.string.regional_prefer_hint)) {
                        RegionalTimes.alternate = false
                        RegionalTimes.preferred = true
                        applyChanges()
                    }
                }
                if (other != null) Column(Modifier.testTag("prayer_second_publisher")) {
                    RadioLine(stringResource(R.string.s_city_plan, other.name), preferred && alternative,
                        if (id == "london") madhabName(AsrMadhab.HANAFI) else Uri.parse(other.url).host) {
                        RegionalTimes.alternate = true
                        RegionalTimes.preferred = true
                        applyChanges()
                    }
                }
                Column(Modifier.testTag("prayer_calculation_mode")) {
                    RadioLine(topic, !preferred, methodName(method)) {
                        RegionalTimes.preferred = false
                        advanced = true
                        applyChanges()
                    }
                }
            }
        }
        Text(sourceLabel, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.primary)
        if (preferred && publisher == null && cityTitle != null) Text(stringResource(R.string.s_missing))
        if (corrected) {
            Prayer.entries.filter { Store.adjustment(it) != 0 }.forEach { p ->
                Text(prayerName(p) + " · " + timeEffect(schedule[p], date, Store.adjustment(p)))
            }
            TextButton(onClick = { Store.clearAdjustments(); applyChanges(fetch = false) }) { Text(stringResource(R.string.s_reset)) }
        }
        TonalButton(stringResource(R.string.s_advanced), onClick = { advanced = !advanced },
            modifier = Modifier.testTag("prayer_other_methods"))
        if (advanced) {
            if (preferred && cityTitle != null) Text(stringResource(R.string.s_backup), style = MaterialTheme.typography.bodyMedium)
            SectionLabel(stringResource(if (preferred && cityTitle != null) R.string.regional_fallback else R.string.prayer_method))
            ZCard(padding = PaddingValues(8.dp)) {
                CalcMethod.entries.forEach { candidate ->
                    RadioLine(methodName(candidate), method == candidate, methodDetails(candidate)) {
                        Store.method = candidate
                        applyChanges()
                    }
                }
            }
            SectionLabel(stringResource(R.string.prayer_asr_section))
            ZCard(padding = PaddingValues(8.dp)) {
                AsrMadhab.entries.forEach { school ->
                    RadioLine(madhabName(school), asr == school) {
                        Store.madhab = school
                        applyChanges()
                    }
                }
            }
            SectionLabel(stringResource(R.string.prayer_corrections))
            Text(stringResource(R.string.prayer_corrections_hint), style = MaterialTheme.typography.bodySmall)
            AdjustmentControls(schedule, date) { applyChanges(fetch = false) }
        }
        PrimaryButton(stringResource(R.string.action_done), onClick = { edit = false }, modifier = Modifier.testTag("prayer_source_done"))
    }
}

@Composable
private fun methodDetails(m: CalcMethod): String =
    m.ishaAngle?.let { stringResource(R.string.method_angles, fmtAngle(m.fajrAngle), fmtAngle(it)) }
        ?: stringResource(R.string.method_angles_minutes, fmtAngle(m.fajrAngle), m.ishaMinutes ?: 0)

@Composable
private fun timeEffect(time: ZonedDateTime, date: LocalDate, delta: Int): String {
    val actual = when {
        time.toLocalDate() < date -> stringResource(R.string.regional_previous_day, clock(time))
        time.toLocalDate() > date -> stringResource(R.string.regional_next_day, clock(time))
        else -> clock(time)
    }
    if (delta == 0) return actual
    val change = if (delta > 0) "+$delta" else delta.toString()
    return clock(time.minusMinutes(delta.toLong())) + " ($change) → $actual"
}

@Composable
private fun AdjustmentControls(times: PrayerTimes, date: LocalDate, onChange: () -> Unit) {
    ZCard(padding = PaddingValues(12.dp)) {
        Prayer.entries.forEach { p ->
            val minutes = Store.adjustment(p)
            FlowRow(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Column {
                    Text(prayerName(p), style = MaterialTheme.typography.titleSmall)
                    Text(timeEffect(times[p], date, minutes), style = MaterialTheme.typography.bodySmall)
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    for (step in listOf(-1, 1)) {
                        if (step > 0) Text(if (minutes > 0) "+$minutes" else minutes.toString())
                        val label = stringResource(R.string.s_adjust, prayerName(p), if (step < 0) "−1" else "+1")
                        IconButton(enabled = minutes + step in -30..30, onClick = {
                            Store.setAdjustment(p, Store.adjustment(p) + step)
                            onChange()
                        }, modifier = Modifier.semantics { contentDescription = label }.testTag("adjust_${p.name}_$step")) {
                            Text(if (step < 0) "−" else "+", style = MaterialTheme.typography.titleLarge)
                        }
                    }
                }
            }
        }
    }
}


/** Name and time-zone are separate decisions: a nearby town need not share a timetable. */
@Composable
private fun CoordinateZoneChoice(city: com.zikrtime.app.data.City, onChange: () -> Unit) {
    val context = LocalContext.current
    val manual = OnlineTimes.manualZone()
    val automatic = OnlineTimes.cachedZone()
    if (manual != null) {
        TextButton(onClick = { OnlineTimes.setManualZone(null); onChange() },
            modifier = Modifier.testTag("gps_zone_reset")) {
            Text(stringResource(R.string.action_reset) + " · " + manual.id)
        }
        return
    }
    val candidate = remember(city, context) {
        nearbyForConfirmation(city, Cities.load(context).second)
    }
    if (automatic == null) {
        Text(stringResource(R.string.gps_zone_review), style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.primary, modifier = Modifier.padding(top = 8.dp))
    }
    if (candidate == null) return
    val entry = candidate.entry
    val nearby = entry.toCity(Lang.content(context))
    if (candidate.canOfferCity) {
        OutlinedButton(onClick = { Store.setLocation(nearby); onChange() },
            modifier = Modifier.testTag("gps_use_catalog_city")) {
            Text(stringResource(R.string.gps_city_select, nearby.name))
        }
    }
    if (automatic == null) {
        val nearbyZone = CityZones.known(entry.id) ?: return
        val now = Instant.now()
        val actual = CityZones.civil(nearbyZone, now.atZone(nearbyZone).toLocalDate())
        val offset = actual.rules.getOffset(now).id.replace("Z", "+00:00")
        TextButton(onClick = { OnlineTimes.setManualZone(nearbyZone); onChange() },
            modifier = Modifier.testTag("gps_use_nearby_zone")) {
            Text(stringResource(R.string.gps_zone_select, nearby.name, "UTC$offset"))
        }
    }
}
