package com.zikrtime.app.prayer

import com.zikrtime.app.data.Store
import com.zikrtime.app.screentime.PrayerStart
import com.zikrtime.app.ui.CityZones
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime

object PrayerSchedule {
    private fun locationZone(): ZoneId = CityZones.known(RegionalTimes.cityId()) ?: OnlineTimes.manualZone() ?: OnlineTimes.cachedZone() ?: ZoneId.systemDefault()

    fun zone(): ZoneId = zoneAt(Instant.now())

    private fun zoneAt(instant: Instant): ZoneId {
        val zone = locationZone()
        return CityZones.civil(zone, instant.atZone(zone).toLocalDate())
    }

    /** Priority applies to the exact city and date; a calculation is always labelled as such. */
    private fun published(date: LocalDate): OnlineTimes.Day? {
        RegionalTimes.day(date)?.let { return it }
        if (RegionalTimes.preferred && !RegionalTimes.alternate && RegionalTimes.cityId() == "moscow") {
            DumrfLive.official(date)?.let { return OnlineTimes.Day(DumrfLive.MOSCOW_ZONE, it, DumrfLive.updatedAt(date)) }
        }
        return null
    }

    fun publisher(date: LocalDate): String? {
        if (published(date) == null) return null
        val selected = RegionalTimes.source() ?: return null
        return if (selected.alternate) selected.name else RegionalFeeds.source(selected.cityId, date)?.name
    }

    /** Exact source of this date. Never reuse the timestamp of another city, method or month. */
    fun updatedAt(date: LocalDate): Long? =
        (published(date) ?: OnlineTimes.day(date))?.updatedAt?.takeIf { it in 1..System.currentTimeMillis() }

    fun isBundled(date: LocalDate): Boolean = published(date)?.bundled == true

    fun forDate(date: LocalDate, zone: ZoneId = CityZones.civil(locationZone(), date)): PrayerTimes {
        val loc = Store.location
        val day = published(date) ?: OnlineTimes.day(date)
        val base = if (day == null) {
            PrayerCalculator.calculate(date, loc.latitude, loc.longitude, Store.method, Store.madhab, CityZones.civil(locationZone(), date))
        } else fromOnline(date, day, zone)
        val adjusted = base.times.mapValues { (prayer, time) -> time.plusMinutes(Store.adjustment(prayer).toLong()).withZoneSameInstant(zone) }
        return base.copy(times = adjusted)
    }

    internal fun fromOnline(date: LocalDate, day: OnlineTimes.Day, zone: ZoneId): PrayerTimes {
        val times = Prayer.entries.associateWith { prayer ->
            val clock = day.times.getValue(prayer)
            val localDate = when {
                prayer == Prayer.FAJR && clock > day.times.getValue(Prayer.SUNRISE) -> date.minusDays(1)
                prayer == Prayer.ISHA && clock < day.times.getValue(Prayer.MAGHRIB) -> date.plusDays(1)
                else -> date
            }
            localDate.atTime(clock).atZone(CityZones.civil(day.zone, localDate)).withZoneSameInstant(zone)
        }
        return PrayerTimes(date, times)
    }

    /** Do not rewrite an authority's clock to fit a model. A conspicuous solar
     * discrepancy deserves a visible warning instead. Exclude polar estimates and
     * user offsets. Dhuhr and Asr can be fixed congregation times. */
    fun checkLocalTable(date: LocalDate): Boolean {
        val raw = published(date) ?: return false
        val city = Store.location
        if (kotlin.math.abs(city.latitude) >= 60.0) return false
        val tz = CityZones.civil(raw.zone, date)
        val solar = PrayerCalculator.calculate(date, city.latitude, city.longitude, CalcMethod.RUSSIA, AsrMadhab.STANDARD, tz)
        return requiresLocalCheck(fromOnline(date, raw, tz), solar)
    }

    internal fun requiresLocalCheck(row: PrayerTimes, solar: PrayerTimes): Boolean {
        if (solar.polarEstimate || row.date != solar.date) return false
        fun gap(p: Prayer) = java.time.Duration.between(row[p], solar[p]).abs().toMinutes()
        return gap(Prayer.SUNRISE) >= 15L || gap(Prayer.MAGHRIB) >= 15L ||
            java.time.Duration.between(row[Prayer.FAJR], row[Prayer.SUNRISE]).toMinutes() < 30L
    }

    fun today(): PrayerTimes = forDate(LocalDate.now(zone()))

    fun next(after: ZonedDateTime = ZonedDateTime.now()): Pair<Prayer, ZonedDateTime> {
        val local = after.withZoneSameInstant(zoneAt(after.toInstant()))
        return nextFrom(local) { date -> forDate(date, local.zone) }
    }

    /** Same selection for UI/alarms; provider keeps the midnight boundary independently testable. */
    internal fun nextFrom(after: ZonedDateTime, timesForDate: (LocalDate) -> PrayerTimes): Pair<Prayer, ZonedDateTime> {
        val date = after.toLocalDate()
        // Summer Isha and manual corrections may carry a prayer past midnight.
        // Compare instants across day boundaries instead of assuming date/enum order.
        val next = (-1L..2L).asSequence().flatMap { offset ->
            val times = timesForDate(date.plusDays(offset))
            Prayer.obligatory.asSequence().map { it to times[it] }
        }.filter { it.second.isAfter(after) }.minByOrNull { it.second.toInstant() }
        if (next != null) return next
        // Сюда не попадаем при нормальных координатах; на всякий случай — фаджр завтра.
        return Prayer.FAJR to timesForDate(date.plusDays(1))[Prayer.FAJR]
    }

    /** Prayer dates follow the selected city even if the OS clock displays another zone. */
    fun recentStarts(now: ZonedDateTime = ZonedDateTime.now()): List<PrayerStart> {
        val local = now.withZoneSameInstant(zoneAt(now.toInstant()))
        return startsAround(local.toLocalDate()) { date -> forDate(date, local.zone) }
    }

    /** Keep the original row's date even when midnight or a manual adjustment moves a prayer. */
    internal fun startsAround(date: LocalDate, timesForDate: (LocalDate) -> PrayerTimes): List<PrayerStart> =
        (-1L..1L).flatMap { offset ->
            val day = timesForDate(date.plusDays(offset))
            Prayer.obligatory.map { PrayerStart(day.date, it, day[it].toInstant()) }
        }.sortedByDescending { it.time }
}
