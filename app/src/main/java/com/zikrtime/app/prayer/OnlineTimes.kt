package com.zikrtime.app.prayer

import android.content.Context
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.setValue
import com.zikrtime.app.data.City
import com.zikrtime.app.data.Store
import com.zikrtime.app.ui.CityZones
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.time.Clock
import java.time.LocalDate
import java.time.LocalTime
import java.time.YearMonth
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.ResolverStyle
import java.util.Locale
import java.util.concurrent.atomic.AtomicLong

/**
 * Время намаза из интернета (бесплатный сервис aladhan.com).
 * Загружаем месяц целиком и храним на телефоне, поэтому без интернета последние данные остаются.
 * Если данных нет — используется расчёт на телефоне ([PrayerCalculator]).
 */
object OnlineTimes {

    /** Время на один день в часовом поясе города. */
    class Day(
        val zone: ZoneId,
        val times: Map<Prayer, LocalTime>,
        val updatedAt: Long? = null,
        val bundled: Boolean = false,
    )

    /** Меняется после каждой успешной загрузки — экраны перерисовываются. */
    var version by mutableIntStateOf(0)
        private set

    private val requestSerial = AtomicLong()
    private val scheduleScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    /** Survives closing the city/settings screen. Receivers also use the same resolver. */
    fun refreshSchedule(context: Context, force: Boolean = false): kotlinx.coroutines.Job {
        val app = context.applicationContext
        return scheduleScope.launch {
            refresh(force)
            PrayerAlarms.scheduleNext(app)
            com.zikrtime.app.alarm.FajrAlarm.schedule(app)
            com.zikrtime.app.prayer.FridayReminders.schedule(app)
            com.zikrtime.app.widget.Widgets.updateAll(app)
        }
    }

    private const val PREFIX = "otimes2_"
    private val order = listOf(Prayer.FAJR, Prayer.SUNRISE, Prayer.DHUHR, Prayer.ASR, Prayer.MAGHRIB, Prayer.ISHA)
    private data class MonthCache(val raw: String, val days: Map<LocalDate, Day>)
    private val memory = java.util.concurrent.ConcurrentHashMap<String, MonthCache>()

    internal fun fresh(last: Long, now: Long) = last > 0 && now - last in 0L until 86_400_000L

    /** Данные зависят от координат, метода и мазхаба. */
    private fun signature(city: City = Store.location): String =
        String.format(
            Locale.US, "%.4f_%.4f_%d_%d",
            city.latitude, city.longitude, Store.method.aladhanId, Store.madhab.ordinal,
        )

    private fun zoneKey(city: City = Store.location) =
        String.format(Locale.US, "ot_zone_%.4f_%.4f", city.latitude, city.longitude)

    fun cachedZone(): ZoneId? = Store.getRaw(zoneKey())?.let { runCatching { ZoneId.of(it) }.getOrNull() }

    fun manualZone(): ZoneId? = Store.getRaw("manual_" + zoneKey())?.let { runCatching { ZoneId.of(it) }.getOrNull() }

    fun setManualZone(zone: ZoneId?) = Store.putRaw("manual_" + zoneKey(), zone?.id.orEmpty())

    private fun key(month: YearMonth, source: String = signature()) = PREFIX + source + "_" + month

    /** Время на дату из сохранённых данных или null, если их нет. */
    fun day(date: LocalDate): Day? {
        if (!Store.onlineTimes || Store.method.aladhanId == null) return null
        val month = YearMonth.from(date)
        val key = key(month)
        val raw = Store.getRaw(key) ?: return null
        val cached = memory[key]?.takeIf { it.raw == raw } ?: MonthCache(raw,
            runCatching { decode(raw, month) }.getOrDefault(emptyMap())
        ).also { memory[key] = it }
        val row = cached.days[date] ?: return null
        val expected = CityZones.known(RegionalTimes.cityId()) ?: manualZone()
        if (expected != null && expected.rules != row.zone.rules) return null
        return row
    }

    /** Updates are scoped to this request, selected place, preferred source and calculation. */
    suspend fun refresh(force: Boolean = false): Boolean = refreshAt(force, Clock.systemUTC())

    internal suspend fun refreshAt(force: Boolean, clock: Clock): Boolean {
        val serial = requestSerial.incrementAndGet()
        if (!Store.onlineTimes) return false
        val city = Store.location
        val source = signature(city)
        val preferLocal = RegionalTimes.preferred
        val alternate = RegionalTimes.alternate
        val manual = manualZone()
        fun active() = requestSerial.get() == serial && Store.onlineTimes && Store.location == city &&
            RegionalTimes.preferred == preferLocal && RegionalTimes.alternate == alternate && manualZone() == manual && signature() == source
        val id = RegionalTimes.cityId(city)
        val regional = RegionalTimes.source()
        if (regional != null) {
            val available = if (id == "moscow" && !alternate) DumrfLive.refresh(force, clock, ::active)
                else RegionalTimes.refresh(regional, force, clock, ::active)
            if (!active()) return false
            if (available) {
                version++
                return true
            }
        }
        val expectedZone = CityZones.known(id) ?: manual
        var changed = false
        if (expectedZone == null && cachedZone() == null) {
            val detected = withContext(Dispatchers.IO) { runCatching { lookupZone(city, clock) }.getOrNull() }
            if (!active()) return false
            if (detected != null) {
                Store.putRaw(zoneKey(city), detected.id)
                version++
                changed = true
            }
        }
        val local = expectedZone ?: cachedZone() ?: ZoneId.systemDefault()
        val zone = CityZones.civil(local, LocalDate.now(clock.withZone(local)))
        val today = LocalDate.now(clock.withZone(zone))
        val current = YearMonth.from(today)
        val months = buildList {
            add(current)
            if (today.lengthOfMonth() - today.dayOfMonth < 10) add(current.plusMonths(1))
            if (today.dayOfMonth == 1) add(current.minusMonths(1))
        }
        val method = Store.method.aladhanId ?: return changed
        val school = if (Store.madhab == AsrMadhab.HANAFI) 1 else 0
        for (month in months) {
            val key = key(month, source)
            if (!force) {
                val cached = day(month.atDay(1))
                if (cached != null && fresh(cached.updatedAt ?: 0L, clock.millis())) {
                    if (cachedZone() == null) Store.putRaw(zoneKey(city), cached.zone.id)
                    continue
                }
            }
            val requestedZone = expectedZone ?: cachedZone()
            val encoded = withContext(Dispatchers.IO) {
                runCatching { download(city, month, method, school, requestedZone, clock) }.getOrNull()
            }
            if (!active() || LocalDate.now(clock.withZone(zone)) != today) return false
            if (encoded == null) continue
            Store.putRaw(key, encoded)
            Store.putRaw(zoneKey(city), JSONObject(encoded).getString("tz"))
            memory.remove(key)
            Store.onlineUpdatedAt = clock.millis()
            changed = true
        }
        if (!active()) return false
        // Keep yesterday's month and any already downloaded next month for this location only.
        val keep = (-1L..1L).map { key(current.plusMonths(it), source) }.toSet()
        val prefix = PREFIX + source + "_"
        Store.removeRawExcept(prefix, keep)
        memory.keys.removeAll { it.startsWith(prefix) && it !in keep }
        if (changed) version++
        return changed || day(today) != null
    }

    /** Resolve an arbitrary GPS point independently from the selected calculation method. */
    private fun lookupZone(city: City, clock: Clock): ZoneId {
        val url = URL(String.format(Locale.US,
            "https://api.aladhan.com/v1/timings/%s?latitude=%.4f&longitude=%.4f",
            LocalDate.now(clock.withZone(java.time.ZoneOffset.UTC)).format(DateTimeFormatter.ofPattern("dd-MM-yyyy", Locale.ROOT)),
            city.latitude, city.longitude))
        val conn = url.openConnection() as HttpURLConnection
        conn.instanceFollowRedirects = false
        conn.connectTimeout = 5_000
        conn.readTimeout = 7_000
        try {
            require(conn.responseCode == 200)
            val meta = conn.inputStream.bufferedReader().use { JSONObject(it.readText()) }.getJSONObject("data").getJSONObject("meta")
            require(kotlin.math.abs(meta.getDouble("latitude") - city.latitude) < 0.03 &&
                kotlin.math.abs(meta.getDouble("longitude") - city.longitude) < 0.03)
            return ZoneId.of(meta.getString("timezone"))
        } finally {
            conn.disconnect()
        }
    }

    private fun download(city: City, month: YearMonth, method: Int, school: Int, expectedZone: ZoneId?, clock: Clock): String {
        val url = URL(
            String.format(
                Locale.US,
                "https://api.aladhan.com/v1/calendar/%d/%d?latitude=%.4f&longitude=%.4f&method=%d&school=%d&latitudeAdjustmentMethod=3",
                month.year, month.monthValue, city.latitude, city.longitude, method, school,
            ),
        )
        val conn = url.openConnection() as HttpURLConnection
        conn.instanceFollowRedirects = false
        conn.connectTimeout = 10_000
        conn.readTimeout = 15_000
        try {
            if (conn.responseCode != 200) error("HTTP ${conn.responseCode}")
            val body = conn.inputStream.bufferedReader().use { it.readText() }
            return encode(body, city, month, method, school, expectedZone, clock.millis())
        } finally {
            conn.disconnect()
        }
    }

    /** Ответ aladhan.com → компактный JSON: {"tz": "...", "days": {"2026-10-24": ["05:29", ...]}}. */
    internal fun encode(body: String, city: City, month: YearMonth, method: Int, school: Int, expectedZone: ZoneId?, updated: Long): String {
        val data = JSONObject(body).getJSONArray("data")
        val days = JSONObject()
        var tz = ""
        val dateFormat = DateTimeFormatter.ofPattern("dd-MM-uuuu", Locale.ROOT).withResolverStyle(ResolverStyle.STRICT)
        val valuePattern = Regex("""(\d{2}:\d{2})(?:\s*\([^()]+\))?""")
        for (i in 0 until data.length()) {
            val item = data.getJSONObject(i)
            val timings = item.getJSONObject("timings")
            val meta = item.getJSONObject("meta")
            require(kotlin.math.abs(meta.getDouble("latitude") - city.latitude) < 0.03 &&
                kotlin.math.abs(meta.getDouble("longitude") - city.longitude) < 0.03)
            require(meta.getJSONObject("method").getInt("id") == method)
            require(meta.getString("school").equals(if (school == 1) "HANAFI" else "STANDARD", true))
            val zone = ZoneId.of(meta.getString("timezone"))
            if (expectedZone != null) require(zone.rules == expectedZone.rules)
            require(tz.isEmpty() || tz == zone.id)
            tz = zone.id
            val date = LocalDate.parse(item.getJSONObject("date").getJSONObject("gregorian").getString("date"), dateFormat)
            require(YearMonth.from(date) == month && !days.has(date.toString()))
            val list = JSONArray()
            for (name in listOf("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha")) {
                // Значения вида "05:29 (MSK)" — берём только часы и минуты.
                val hhmm = requireNotNull(valuePattern.matchEntire(timings.getString(name).trim())).groupValues[1]
                LocalTime.parse(hhmm) // проверка формата
                list.put(hhmm)
            }
            require(RegionalTimes.valid((0 until list.length()).map { LocalTime.parse(list.getString(it)) }))
            days.put(date.toString(), list)
        }
        ZoneId.of(tz) // проверка часового пояса
        require(days.length() == month.lengthOfMonth())
        val encoded = JSONObject().put("tz", tz).put("days", days).put("updated", updated).toString()
        decode(encoded, month) // also verify consistency across adjacent nights before committing
        return encoded
    }

    internal fun decode(stored: String, month: YearMonth): Map<LocalDate, Day> {
        val root = JSONObject(stored)
        val zone = ZoneId.of(root.getString("tz"))
        val days = root.getJSONObject("days")
        val updated = if (root.has("updated")) root.getLong("updated") else null
        val rows = mutableMapOf<LocalDate, List<LocalTime>>()
        require(days.length() == month.lengthOfMonth())
        for (dateKey in days.keys()) {
            val date = LocalDate.parse(dateKey)
            val list = days.getJSONArray(dateKey)
            require(list.length() == order.size && date !in rows)
            rows[date] = order.indices.map { LocalTime.parse(list.getString(it)) }
        }
        require(RegionalTimes.complete(month, rows))
        return rows.mapValues { (_, clock) -> Day(zone, order.zip(clock).toMap(), updated) }
    }
}
