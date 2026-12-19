package com.zikrtime.app.prayer

import com.zikrtime.app.data.Store
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL
import java.time.Clock
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId

/** Moscow Cathedral Mosque publishes today's row in Moscow time. */
object DumrfLive {
    private const val URL_HOME = "https://dumrf.ru/"
    private const val KEY = "dumrf_dated_day_v2" // "2026-10-24|05:15,07:14,12:19,14:34,17:12,18:50"
    val MOSCOW_ZONE: ZoneId = ZoneId.of("Europe/Moscow")
    private val order = Prayer.entries

    private fun isMoscow() = RegionalTimes.cityId() == "moscow"

    /** Сохранённое официальное время: дата и шесть времён. */
    private fun stored(): Pair<LocalDate, Map<Prayer, LocalTime>>? {
        val raw = Store.getRaw(KEY) ?: return null
        return runCatching {
            val (date, list) = raw.split("|").also { require(it.size == 2) }
            val times = list.split(",").map { LocalTime.parse(it) }
            require(RegionalTimes.valid(times) && times.zipWithNext().all { (a, b) -> a < b })
            LocalDate.parse(date) to order.indices.associate { order[it] to times[it] }
        }.getOrNull()
    }

    /** Время ровно как на сайте — только для того дня, который был на сайте. */
    fun official(date: LocalDate): Map<Prayer, LocalTime>? {
        if (!isMoscow()) return null
        val (day, times) = stored() ?: return null
        return if (day == date) times else null
    }

    internal fun updatedAt(date: LocalDate): Long? {
        val mark = Store.getRaw(KEY + "_updated")?.toLongOrNull() ?: return null
        return mark.takeIf { java.time.Instant.ofEpochMilli(it).atZone(MOSCOW_ZONE).toLocalDate() == date }
    }

    /** Загружает сегодняшнее расписание (не чаще раза в день, если не force). */
    suspend fun refresh(
        force: Boolean = false,
        clock: Clock = Clock.systemUTC(),
        currentRequest: () -> Boolean = { true },
    ): Boolean {
        val localClock = clock.withZone(MOSCOW_ZONE)
        val today = LocalDate.now(localClock)
        fun active() = currentRequest() && RegionalTimes.preferred && Store.onlineTimes &&
            isMoscow() && LocalDate.now(localClock) == today
        if (!active()) return false
        if (!force && stored()?.first == today) return true
        val html = withContext(Dispatchers.IO) { runCatching { download(today) }.getOrNull() }
        if (!active()) return false
        val times = html?.let(::parse) ?: return official(today) != null
        val stamp = clock.millis()
        if (!active() || java.time.Instant.ofEpochMilli(stamp).atZone(MOSCOW_ZONE).toLocalDate() != today) return false
        // Persist the row and its own timestamp in a single editor transaction.
        Store.putRawBatch(mapOf(
            KEY to (today.toString() + "|" + order.joinToString(",") { times.getValue(it).toString() }),
            KEY + "_updated" to stamp.toString(),
        ))
        Store.onlineUpdatedAt = stamp
        return true
    }

    private fun download(today: LocalDate): String {
        val conn = URL(URL_HOME).openConnection() as HttpURLConnection
        conn.instanceFollowRedirects = false
        conn.connectTimeout = 10_000
        conn.readTimeout = 15_000
        conn.setRequestProperty("User-Agent", "ZikrTime (Android)")
        try {
            if (conn.responseCode != 200) error("HTTP ${conn.responseCode}")
            require(conn.date > 0 && java.time.Instant.ofEpochMilli(conn.date).atZone(MOSCOW_ZONE).toLocalDate() == today)
            return conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } finally {
            conn.disconnect()
        }
    }

    private val names = listOf(
        Prayer.FAJR to "Фаджр",
        Prayer.SUNRISE to "(?:Шурук|Восход)",
        Prayer.DHUHR to "Зухр",
        Prayer.ASR to "Аср",
        Prayer.MAGHRIB to "Магриб",
        Prayer.ISHA to "Иша",
    )

    /** Разбор страницы: ищем блок «Время намазов на сегодня» и шесть времён после названий. */
    fun parse(html: String): Map<Prayer, LocalTime>? {
        val text = html
            .replace(Regex("(?is)<(script|style)[^>]*>.*?</\\1>"), " ")
            .replace(Regex("<[^>]+>"), " ")
            .replace(Regex("(?i)&(?:nbsp|#160|#xa0);|[\u00A0\u202F]"), " ")
            .replace(Regex("\\s+"), " ")
        val header = Regex("Время намазов на сегодня[^()]{0,120}\\(Москва\\)", RegexOption.IGNORE_CASE)
            .find(text) ?: return null
        val start = header.range.last + 1
        val block = text.substring(start, minOf(text.length, start + 600)).substringBefore("Время намаз")
        val result = LinkedHashMap<Prayer, LocalTime>()
        var previous = -1
        for ((prayer, name) in names) {
            val m = Regex("$name\\s*:?\\s*(\\d{1,2}):(\\d{2})(?![\\d:])")
                .findAll(block).singleOrNull() ?: return null
            if (m.range.first <= previous) return null
            previous = m.range.last
            val h = m.groupValues[1].toInt()
            val min = m.groupValues[2].toInt()
            if (h > 23 || min > 59) return null
            result[prayer] = LocalTime.of(h, min)
        }
        // Проверка здравого смысла: время идёт по порядку
        val list = order.map { result.getValue(it) }
        if (list.zipWithNext().any { (a, b) -> !a.isBefore(b) }) return null
        return result
    }
}
