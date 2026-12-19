package com.zikrtime.app.prayer

import android.content.Context
import com.zikrtime.app.data.Cities
import com.zikrtime.app.data.City
import com.zikrtime.app.data.Store
import com.zikrtime.app.ui.CityZones
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.time.Clock
import java.time.LocalDate
import java.time.LocalTime
import java.time.YearMonth

/** One published row belongs to one locality and civil date. No extrapolation across either. */
object RegionalTimes {
    @Volatile private lateinit var context: Context
    private var lastCity: City? = null
    private var lastId: String? = null
    private var lastGroup: String? = null
    private data class CachedMonth(val raw: String?, val rows: Map<LocalDate, List<LocalTime>>)
    private val downloaded = mutableMapOf<String, CachedMonth>()

    @Synchronized fun init(app: Context) {
        context = app
        Cities.load(app)
    }

    var preferred: Boolean
        get() = Store.regionalPreferred
        set(value) { Store.regionalPreferred = value }

    /** Legacy GPS locations carry a display name and coordinates but no catalog id. */
    @Synchronized fun cityId(city: City = Store.location): String? {
        if (!::context.isInitialized) return city.id
        if (city == lastCity) return lastId
        val entries = Cities.load(context).second
        val match = entries.singleOrNull { entry ->
            (if (city.id != null) entry.id == city.id else entry.names.values.any { name ->
                val reported = city.name.trim()
                name.equals(reported, ignoreCase = true) ||
                    name.substringBefore(" (").substringBefore(",").equals(reported, ignoreCase = true) ||
                    (entry.id == "jalal_abad" && name.substringAfter(" (", "").removeSuffix(")").equals(reported, ignoreCase = true))
            }) &&
                sameLocality(city.latitude, city.longitude, entry.lat, entry.lon)
        }
        lastCity = city
        lastId = match?.id
        lastGroup = match?.group
        return lastId
    }

    /** Region defaults affect only installations without an explicitly selected method. */
    @Synchronized fun defaultMethod(): CalcMethod {
        val id = cityId()
        return when {
            id == "cairo" -> CalcMethod.EGYPT
            id == "mecca" || id == "medina" -> CalcMethod.MAKKAH
            id == "new_york" -> CalcMethod.ISNA
            lastGroup == "turkey" -> CalcMethod.TURKEY
            lastGroup == "russia" || id == "moscow" -> CalcMethod.RUSSIA
            else -> CalcMethod.MWL
        }
    }

    @Synchronized fun defaultAsr(): AsrMadhab {
        val id = cityId()
        return if (RegionalFeeds.hanafiDefault(id, lastGroup)) AsrMadhab.HANAFI else AsrMadhab.STANDARD
    }

    /** A matching name or explicit selection is required as well as nearby coordinates. */
    internal fun sameLocality(lat: Double, lon: Double, centerLat: Double, centerLon: Double): Boolean {
        val dy = Math.toRadians(lat - centerLat)
        val dx = Math.toRadians(lon - centerLon)
        val a = kotlin.math.sin(dy / 2).let { it * it } + kotlin.math.cos(Math.toRadians(lat)) *
            kotlin.math.cos(Math.toRadians(centerLat)) * kotlin.math.sin(dx / 2).let { it * it }
        return 12742 * kotlin.math.asin(kotlin.math.sqrt(a.coerceIn(0.0, 1.0))) <= 20.0
    }

    var alternate: Boolean
        get() = cityId()?.let { Store.getRaw("publisher2_$it") == "true" && RegionalFeeds.alternative(it) != null } == true
        set(value) { cityId()?.let { Store.putRaw("publisher2_$it", value.toString()) } }

    fun source(): RegionalFeeds.Source? {
        if (!preferred) return null
        val id = cityId() ?: return null
        return if (alternate) RegionalFeeds.alternative(id) else RegionalFeeds.source(id)
    }

    private fun key(source: RegionalFeeds.Source, month: YearMonth) = "rt2_${source.cityId}_$month"

    internal fun valid(values: List<LocalTime>): Boolean {
        if (values.size != 6 || values.any { it.second != 0 || it.nano != 0 }) return false
        val (fajr, sunrise, _, _, maghrib) = values
        val isha = values[5]
        val beforeSunrise = fajr < sunrise || (fajr.hour >= 20 && sunrise < LocalTime.NOON)
        val afterSunset = isha > maghrib || (isha.hour < 6 && maghrib > LocalTime.NOON)
        return beforeSunrise && afterSunset && values.subList(1, 5).zipWithNext().all { (a, b) -> b > a }
    }

    /** Only complete, internally coherent uploads replace previously verified data. */
    internal fun complete(month: YearMonth, rows: Map<LocalDate, List<LocalTime>>): Boolean {
        if (rows.size != month.lengthOfMonth()) return false
        var previousIsha = -1
        for (i in 1..month.lengthOfMonth()) {
            val row = rows[month.atDay(i)] ?: return false
            if (!valid(row)) return false
            val dawn = row.first().toSecondOfDay() + if (row.first() > row[1]) 0 else 86_400
            if (previousIsha >= dawn) return false
            previousIsha = row.last().toSecondOfDay() + if (row.last() < row[4]) 86_400 else 0
        }
        return true
    }

    private val assetPattern = Regex("""(?:regional|published)-(\d{4})\.tsv""")

    /** Skip corrupt lines and reject conflicting entries without losing the rest of the city. */
    internal fun readRows(
        cityId: String,
        file: String,
        lines: Sequence<String>,
        target: MutableMap<LocalDate, List<LocalTime>>,
        conflicts: MutableSet<LocalDate>,
    ) {
        val year = assetPattern.matchEntire(file)?.groupValues?.get(1)?.toInt()
        if (year == null && file != "regional.tsv") return
        lines.filter { it.startsWith("$cityId\t") }.forEach { line ->
            val cells = line.split('\t')
            if (cells.size != 8) return@forEach
            val date = runCatching { LocalDate.parse(cells[1]) }.getOrNull() ?: return@forEach
            if ((year != null && date.year != year) || date in conflicts) return@forEach
            val times = runCatching { cells.drop(2).map(LocalTime::parse) }.getOrNull() ?: return@forEach
            if (!valid(times)) return@forEach
            if (target[date]?.let { it != times } == true) {
                target.remove(date)
                conflicts += date
            } else {
                target[date] = times
            }
        }
    }

    /** Values are offsets in the original UTF-8 bytes, including any carriage returns. */
    internal data class ByteRange(val from: Int, val end: Int, val size: Int) {
        fun read(input: java.io.InputStream): ByteArray {
            if (input.available() != size) throw java.io.IOException("Stale prayer asset index")
            var skip = from.toLong()
            while (skip > 0) {
                val n = input.skip(skip)
                if (n <= 0L) throw java.io.EOFException()
                skip -= n
            }
            return ByteArray(end - from).also { java.io.DataInputStream(input).readFully(it) }
        }
    }

    internal fun rangeIndex(lines: Sequence<String>): Map<String, Map<String, ByteRange>> {
        val result = mutableMapOf<String, MutableMap<String, ByteRange>>()
        for (line in lines) {
            val c = line.split('\t')
            require(c.size == 5 && c[0].endsWith(".tsv") && c[1].isNotBlank())
            val range = ByteRange(c[2].toInt(), c[3].toInt(), c[4].toInt())
            require(range.from in 0 until range.end && range.end <= range.size && range.size <= 16_000_000)
            val cities = result.getOrPut(c[0]) { mutableMapOf() }
            require(cities.put(c[1], range) == null)
        }
        // Every source byte must be accounted for. A malformed index is never authoritative.
        for (cities in result.values) {
            val offsets = cities.values.sortedBy { it.from }
            require(offsets.first().from == 0 && offsets.last().end == offsets.first().size)
            require(offsets.zipWithNext().all { (a, b) -> a.end == b.from && a.size == b.size })
        }
        return result
    }

    private val ranges by lazy {
        runCatching {
            context.assets.open("prayer-ranges-v1.txt").bufferedReader().useLines(::rangeIndex)
        }.getOrDefault(emptyMap())
    }

    private val recent = LinkedHashMap<String, Map<LocalDate, List<LocalTime>>>(4, .75f, true)
    @Synchronized private fun readBundled(cityId: String, second: Boolean = false): Map<LocalDate, List<LocalTime>> {
        if (!::context.isInitialized) return emptyMap()
        val identity = "$cityId:$second"
        recent[identity]?.let { return it }
        val values = mutableMapOf<LocalDate, List<LocalTime>>()
        val conflicts = mutableSetOf<LocalDate>()
        val dir = if (second) "prayer/alternatives" else "prayer"
        val names = runCatching { context.assets.list(dir).orEmpty() }.getOrNull() ?: return emptyMap()
        var completeRead = true
        for (file in names) {
            val schema = if (second) file.replaceFirst("second-", "regional-") else file
            if (schema != "regional.tsv" && !assetPattern.matches(schema)) continue
            val index = ranges[file]
            if (index != null && cityId !in index) continue
            val span = index?.get(cityId)
            val block = if (span == null) null else runCatching {
                val bytes = context.assets.open("$dir/$file").use(span::read)
                String(bytes, Charsets.UTF_8).takeIf { it.startsWith("$cityId\t") }
            }.getOrNull()
            if (block != null) {
                readRows(cityId, schema, block.lineSequence(), values, conflicts)
            } else try {
                context.assets.open("$dir/$file").bufferedReader().useLines {
                    readRows(cityId, schema, it, values, conflicts)
                }
            } catch (_: java.io.IOException) {
                completeRead = false // A transient read failure must not permanently hide an offline day.
            }
        }
        if (completeRead) {
            recent[identity] = values
            if (recent.size > 3) recent.remove(recent.keys.first())
        }
        return values
    }

    internal fun decodeMonth(raw: String?, month: YearMonth): Map<LocalDate, List<LocalTime>> {
        if (raw.isNullOrBlank()) return emptyMap()
        return runCatching {
            val rows = mutableMapOf<LocalDate, List<LocalTime>>()
            raw.lineSequence().filter(String::isNotBlank).forEach { line ->
                val parts = line.split(',')
                val date = LocalDate.parse(parts.first())
                val times = parts.drop(1).map(LocalTime::parse)
                require(YearMonth.from(date) == month && valid(times) && date !in rows)
                rows[date] = times
            }
            rows
        }.getOrDefault(emptyMap())
    }

    @Synchronized private fun cached(source: RegionalFeeds.Source, month: YearMonth): Map<LocalDate, List<LocalTime>> {
        val k = key(source, month)
        val raw = Store.getRaw(k)
        downloaded[k]?.takeIf { it.raw == raw }?.let { return it.rows }
        val rows = decodeMonth(raw, month)
        // Disk records can be truncated or edited independently of the in-memory cache.
        if (!complete(month, rows)) {
            downloaded[k] = CachedMonth(raw, emptyMap())
            return emptyMap()
        }
        downloaded[k] = CachedMonth(raw, rows)
        return rows
    }

    fun day(date: LocalDate): OnlineTimes.Day? {
        val source = source() ?: return null
        if (source.alternate) {
            if (RegionalFeeds.alternative(source.cityId, date) != source) return null
            val row = readBundled(source.cityId, second = true)[date] ?: return null
            return OnlineTimes.Day(source.zone, Prayer.entries.zip(row).toMap(), bundled = true)
        }
        if (source.cityId == "moscow" || RegionalFeeds.source(source.cityId, date) == null) return null
        val month = YearMonth.from(date)
        val candidate = if (RegionalFeeds.allowRemote(source.cityId, month)) cached(source, month)[date] else null
        // A well-formed mirror may still publish an unrelated day's schedule. Prefer the
        // dated print when they disagree, including on an upgrade with a complete old cache.
        val saved = if (candidate == null) null else if (RegionalFeeds.republicCalendar(source.cityId, date)) {
            candidate.takeIf { it == readBundled(source.cityId)[date] }
        } else candidate
        val times = saved ?: readBundled(source.cityId)[date] ?: return null
        val updated = saved?.let { Store.getRaw(key(source, month) + "_updated")?.toLongOrNull() }
        return OnlineTimes.Day(source.zone, Prayer.entries.zip(times).toMap(), updated, bundled = saved == null)
    }

    suspend fun refresh(
        source: RegionalFeeds.Source,
        force: Boolean,
        clock: Clock = Clock.systemUTC(),
        currentRequest: () -> Boolean,
    ): Boolean {
        val local = CityZones.civil(source.zone, LocalDate.now(clock.withZone(source.zone)))
        val today = LocalDate.now(clock.withZone(local))
        fun active() = currentRequest() && Store.onlineTimes && this.source() == source &&
            LocalDate.now(clock.withZone(local)) == today
        if (!active()) return false
        if (source.alternate || source.cityId !in RegionalFeeds.apiCityIds) return day(today) != null
        val current = YearMonth.from(today)
        val months = buildList {
            add(current)
            add(current.plusMonths(1))
            // A new installation on day one may still need yesterday's Isha.
            if (today.dayOfMonth == 1) add(current.minusMonths(1))
        }
        for (month in months) {
            if (!RegionalFeeds.allowRemote(source.cityId, month) || RegionalFeeds.source(source.cityId, month.atDay(1)) == null) continue
            val k = key(source, month)
            val last = Store.getRaw(k + "_updated")?.toLongOrNull() ?: 0L
            if (!force && OnlineTimes.fresh(last, clock.millis()) && cached(source, month).isNotEmpty()) continue
            val days = withContext(Dispatchers.IO) { runCatching { RegionalFeeds.download(source, month) }.getOrNull() }
            if (!active()) return false
            if (days == null || !complete(month, days)) continue
            val encoded = days.entries.sortedBy { it.key }.joinToString("\n") { (date, row) ->
                date.toString() + "," + row.joinToString(",")
            }
            Store.putRawBatch(mapOf(k to encoded, k + "_updated" to clock.millis().toString()))
            synchronized(this) { downloaded[k] = CachedMonth(encoded, days) }
        }
        if (!active()) return false
        val keep = (-1L..1L).flatMap { offset ->
            val key = key(source, current.plusMonths(offset))
            listOf(key, key + "_updated")
        }.toSet()
        val prefix = "rt2_${source.cityId}_"
        Store.removeRawExcept(prefix, keep)
        synchronized(this) { downloaded.keys.removeAll { it.startsWith(prefix) && it !in keep } }
        return day(today) != null
    }
}
