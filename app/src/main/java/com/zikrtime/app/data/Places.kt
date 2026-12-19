package com.zikrtime.app.data

import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlin.math.roundToLong
import org.json.JSONObject
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/**
 * Места для намаза (мечети, молельные комнаты, намазханы в ТЦ). Люди предлагают места через Telegram-бота,
 * владелец проверяет их на месте и публикует. Список — places.json в Yandex Object Storage.
 */
object Places {
    private const val REMOTE = Shop.CONTENT_BASE + "places.json"
    private const val KEY = "places_json"
    private const val KEY_AT = "places_at"
    private const val KEY_TAG = "places_etag"
    private const val REFRESH_MS = 60 * 1000L

    class Place(
        val id: String,
        val kind: String,
        val name: String,
        val lat: Double,
        val lon: Double,
        val address: String,
        val hours: String,
        val who: String,
        val wudu: Boolean?,
        val photo: String,
        val note: String,
        /** Источник записи; отсутствие источника не означает подтверждённую проверку. */
        val source: String = "",
        val women: Boolean? = null,
        val accessConditions: String = "",
        val entrance: String = "",
        val sourceDetails: String = "",
        /** Explicit field only: never infer from created/updated/import time. */
        val confirmedAt: String = "",
        val sourceUrl: String = "",
        val wikidataUrl: String = "",
        /** Separate on-device source. Never a server review or moderation target. */
        val referenceOnly: Boolean = false,
    ) {
        internal val searchable = PlaceSearch.searchable(this)
        // Source precision in the public catalogue is 6 decimals, around 11 cm.
        internal val mapPosition = (lat * 1_000_000).roundToLong().shl(32) or
            ((lon * 1_000_000).roundToLong() and 0xFFFF_FFFFL)
    }

    class Data(val places: List<Place>, val sellerBot: String, val donateUrl: String, val correctionsEnabled: Boolean = false)

    var data by mutableStateOf<Data?>(null)
        private set
    var loading by mutableStateOf(false)
        private set
    var refreshFailed by mutableStateOf(false)
        private set
    var usingSavedCopy by mutableStateOf(false)
        private set

    private val cacheLock = Mutex()
    private var validCache = false
    private val osmSource = Regex("https://www\\.openstreetmap\\.org/(node|way|relation)/[1-9][0-9]*")
    private val wikidataSource = Regex("https://www\\.wikidata\\.org/wiki/Q[1-9][0-9]*")
    private val yandexSource = Regex("https://yandex\\.(ru|com)/maps/org/[a-zA-Z0-9_-]+/[1-9][0-9]*/?")
    private val isoDay = Regex("\\d{4}-\\d{2}-\\d{2}")

    /** Shared by the feedback button and map. Do not parse the >1 MB map cache on the UI thread. */
    suspend fun load(): Data = cacheLock.withLock {
        data?.let { return@withLock it }
        val raw = Store.getRaw(KEY)
        val parsed = raw?.let { withContext(Dispatchers.Default) { decodeResponse(it) } }
        validCache = parsed != null
        usingSavedCopy = validCache
        (parsed ?: Data(emptyList(), "", "")).also { data = it }
    }

    internal fun fresh(last: Long, now: Long, usable: Boolean): Boolean =
        usable && last > 0L && now >= last && now - last < REFRESH_MS

    suspend fun refresh(context: Context, force: Boolean = false) {
        load()
        val last = Store.getRaw(KEY_AT)?.toLongOrNull() ?: 0L
        if (!force && fresh(last, System.currentTimeMillis(), validCache)) return
        if (loading) return
        loading = true
        // A 304 must never pin a corrupted cached payload indefinitely.
        val etag = if (validCache) Store.getRaw(KEY_TAG) else null
        try {
            val result = withContext(Dispatchers.IO) {
                runCatching {
                    val response = Net.getIfChanged(REMOTE, etag)
                    response to response?.let { checkNotNull(decodeResponse(it.text)) }
                }
            }
            if (result.isFailure) {
                refreshFailed = true
                usingSavedCopy = validCache
                return
            }
            val (response, parsed) = result.getOrThrow()
            val now = System.currentTimeMillis().toString()
            if (response == null) {
                Store.putRaw(KEY_AT, now)
            } else {
                Store.putRawBatch(mapOf(KEY to response.text, KEY_TAG to response.etag.orEmpty(), KEY_AT to now))
                data = checkNotNull(parsed)
                validCache = true
            }
            refreshFailed = false
            usingSavedCopy = false
        } finally {
            loading = false
        }
    }

    // Keep an explicit empty catalogue, but never replace a good one with wholly malformed rows.
    internal fun decodeResponse(json: String): Data? = runCatching {
        val root = JSONObject(json)
        val parsed = parse(root)
        parsed.takeIf { it.places.isNotEmpty() || root.getJSONArray("places").length() == 0 }
    }.getOrNull()

    fun parse(json: String): Data = parse(JSONObject(json))

    private fun parse(root: JSONObject): Data {
        val arr = root.getJSONArray("places")
        val list = (0 until arr.length()).mapNotNull { i ->
            val o = arr.optJSONObject(i) ?: return@mapNotNull null
            if (o.text("id").isBlank() || o.text("name").isBlank()) return@mapNotNull null
            val lat = o.optDouble("lat")
            val lon = o.optDouble("lon")
            if (!lat.isFinite() || !lon.isFinite() || lat !in -90.0..90.0 || lon !in -180.0..180.0) return@mapNotNull null
            val details = o.text("source_details")
            val explicitUrl = sourceUrl(o.text("source_url"))
            val embedded = if ("https://" in details) details.split(' ').firstOrNull { yandexSource.matches(it) }.orEmpty() else ""
            val link = explicitUrl.ifBlank { embedded }
            val detailLabel = if (embedded.isNotEmpty() && embedded == link) {
                details.split('·').map { it.trim() }.filter { it.isNotEmpty() && it != link }.joinToString(" · ")
            } else details
            Place(
                id = o.text("id"), kind = o.text("kind", "other"), name = o.text("name"),
                lat = lat, lon = lon, address = o.text("address"), hours = o.text("hours"),
                who = o.text("who"), wudu = nullableBoolean(o.opt("wudu")),
                photo = o.text("photo"), note = o.text("note"), source = o.text("src"),
                women = if (o.has("women")) nullableBoolean(o.opt("women")) else when (o.text("who")) {
                    "both", "women" -> true
                    "men" -> false
                    else -> null
                },
                accessConditions = o.text("access_conditions", ""), entrance = o.text("entrance", ""),
                sourceDetails = detailLabel, confirmedAt = confirmedDate(o.text("confirmed_at", "")),
                sourceUrl = link,
                wikidataUrl = sourceUrl(o.text("wikidata_url")).takeIf { it.startsWith("https://www.wikidata.org/") }.orEmpty(),
            )
        }
        return Data(list.distinctBy { it.id }, root.text("seller_bot").removePrefix("@"), root.text("donate_url"), root.opt("corrections_enabled") == true)
    }

    private fun JSONObject.text(key: String, fallback: String = ""): String = (opt(key) as? String)?.trim() ?: fallback

    /** Source URLs open only known public data pages, including when a cached feed is malformed. */
    internal fun sourceUrl(value: String): String = value.takeIf {
        osmSource.matches(it) || wikidataSource.matches(it) || yandexSource.matches(it)
    }.orEmpty()

    /** Strict tri-state: malformed strings/numbers must not become "нет". */
    internal fun nullableBoolean(value: Any?): Boolean? = value as? Boolean

    internal fun confirmedDate(value: String): String = if (isoDay.matches(value)) {
        runCatching { java.time.LocalDate.parse(value).toString() }.getOrDefault("")
    } else ""

    fun correctionUrl(placeId: String): String? = if (data?.correctionsEnabled == true) correctionUrl(bot(), placeId) else null

    internal fun correctionUrl(bot: String, placeId: String): String? {
        if (!Regex("[A-Za-z0-9_]{5,32}").matches(bot) || !Regex("[A-Za-z0-9_-]{1,48}").matches(placeId)) return null
        return "https://t.me/$bot?start=fix_$placeId"
    }

    /** Расстояние в километрах. */
    fun distanceKm(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val r = 6371.0
        val dLat = Math.toRadians(lat2 - lat1)
        val dLon = Math.toRadians(lon2 - lon1)
        val a = sin(dLat / 2) * sin(dLat / 2) + cos(Math.toRadians(lat1)) * cos(Math.toRadians(lat2)) * sin(dLon / 2) * sin(dLon / 2)
        val unit = a.coerceIn(0.0, 1.0)
        return 2 * r * atan2(sqrt(unit), sqrt(1 - unit))
    }

    /** Ссылка на кнопку «Поддержать проект» (из списка мест или каталога магазина). */
    fun donateUrl(): String = data?.donateUrl?.takeIf { it.isNotBlank() } ?: Shop.catalog?.donateUrl.orEmpty()

    /** Telegram-бот (он же кабинет продавцов) — туда отправляем предложения мест. */
    fun bot(): String = data?.sellerBot?.takeIf { it.isNotBlank() } ?: Shop.catalog?.sellerBot.orEmpty()
}
