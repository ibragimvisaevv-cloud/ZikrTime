package com.zikrtime.app.data

import android.content.Context
import com.zikrtime.app.BuildConfig
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.URI
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeParseException

/**
 * Магазин: продавцы и их товары.
 * Каталог собирает Telegram-бот продавцов (shop-bot) в Yandex Object Storage — обновляется без выпуска приложения;
 * копия встроена в приложение (assets/shop/catalog.json) и сохраняется после каждой загрузки —
 * магазин открывается и без интернета.
 */
object Shop {
    /** Каталог и фото собирает бот продавцов в Yandex Object Storage (быстро в России и Средней Азии). */
    const val CONTENT_BASE = "https://storage.yandexcloud.net/zikrtime-shop/"
    private const val SELLER_PORTAL = CONTENT_BASE + "seller.html"
    private const val REMOTE = CONTENT_BASE + "catalog.json"
    private const val KEY = "shop_catalog"
    private const val KEY_TAG = "shop_catalog_etag"
    private const val KEY_AT = "shop_catalog_at"
    private const val REFRESH_MS = 60 * 1000L // при каждом открытии магазина, не чаще раза в минуту

    private val refreshLock = Mutex()
    private var validCache = false
    internal fun isFresh(hasCopy: Boolean, last: Long, now: Long): Boolean =
        hasCopy && last > 0L && last <= now && now - last < REFRESH_MS

    /** Текст на нескольких языках: {"ru": "...", "en": "..."}. */
    class Text(private val values: Map<String, String>) {
        fun get(lang: String): String = values[lang]?.takeIf(String::isNotBlank)
            ?: values["ru"]?.takeIf(String::isNotBlank)
            ?: values["en"]?.takeIf(String::isNotBlank)
            ?: values.values.firstOrNull(String::isNotBlank).orEmpty()
        val isEmpty get() = values.values.all { it.isBlank() }
    }

    class Category(val id: String, val name: Text, val icon: String)

    val offerZone: ZoneId = ZoneId.of("Europe/Moscow")

    data class Offer(val id: String, val title: String, val conditions: String, val validUntil: LocalDate)

    class Seller(
        val id: String,
        val name: String,
        val partner: Boolean,
        val city: Text,
        val description: Text,
        val address: String,
        val phone: String,
        val telegram: String,
        val whatsapp: String,
        val instagram: String,
        val website: String,
        val lat: Double?,
        val lon: Double?,
        val logo: String,
        val cover: String,
        val categories: List<String>,
        val accent: Long?,
        /** До какого момента (секунды) компания продвигается; 0 — не продвигается. */
        val promoUntil: Long = 0,
        val offers: List<Offer> = emptyList(),
    ) {
        val websiteHost: String? = runCatching {
            val url = URI(website)
            url.host?.takeIf { url.scheme.equals("https", ignoreCase = true) && url.userInfo == null }
        }.getOrNull()

        fun activeOffers(on: LocalDate): List<Offer> = offers.filter { !it.validUntil.isBefore(on) }

        val promoted: Boolean get() = promoUntil > System.currentTimeMillis() / 1000L
    }

    class Product(
        val id: String,
        val seller: String,
        val category: String,
        val title: Text,
        val description: Text,
        val price: Long?,
        val oldPrice: Long?,
        val unit: Text,
        val currency: String,
        val images: List<String>,
    ) {
        /** A price reduction set by the seller, independent of paid listing promotion. */
        val discountPercent: Int?
            get() {
                val before = oldPrice ?: return null
                val now = price ?: return null
                if (now < 0 || now >= before) return null
                return ((before - now) * 100.0 / before).toInt()
            }
    }

    class Catalog(
        val demo: Boolean,
        val contactTelegram: String,
        /** Telegram-бот, через который продавцы добавляют свои компании. */
        val sellerBot: String,
        /** Ссылка «Поддержать проект» (CloudTips). */
        val donateUrl: String = "",
        val categories: List<Category>,
        val sellers: List<Seller>,
        val products: List<Product>,
        val sellerPortal: String? = null,
    ) {
        private val sellersById = sellers.asReversed().associateBy { it.id }

        fun seller(id: String?) = sellersById[id]
        fun product(id: String?) = products.firstOrNull { it.id == id }
        fun category(id: String) = categories.firstOrNull { it.id == id }
    }

    /** Текущий каталог (меняется после загрузки свежей версии). */
    var catalog by mutableStateOf<Catalog?>(null)
        private set
    var offline by mutableStateOf(false)
        private set

    var refreshFailed by mutableStateOf(false)
        private set

    fun load(context: Context): Catalog {
        catalog?.let { return it }
        val stored = Store.getRaw(KEY)?.let { runCatching { parseDelivery(it) }.getOrNull() }
        validCache = stored != null
        val result = stored ?: parse(context.assets.open("shop/catalog.json").bufferedReader().use { it.readText() })
        catalog = result
        return result
    }

    /** Свежий каталог из сети (не чаще раза в минуту, если не force). */
    suspend fun refresh(context: Context, force: Boolean = false) = refreshLock.withLock {
        load(context)
        val last = Store.getRaw(KEY_AT)?.toLongOrNull() ?: 0L
        if (!force && isFresh(validCache, last, System.currentTimeMillis())) return@withLock
        val etag = if (validCache) Store.getRaw(KEY_TAG) else null
        val result = withContext(Dispatchers.IO) { runCatching { Net.getIfChanged(REMOTE, etag) } }
        if (result.isSuccess && result.getOrNull() == null) {
            // Каталог не изменился — ничего не скачивали
            refreshFailed = false
            offline = false
            Store.putRaw(KEY_AT, System.currentTimeMillis().toString())
            return@withLock
        }
        val text = result.getOrNull()?.text
        val parsed = text?.let { withContext(Dispatchers.Default) { runCatching { parseDelivery(it) }.getOrNull() } }
        if (parsed == null) {
            // «Нет интернета» — только если не было связи (а не, например, ответ 404).
            refreshFailed = true
            offline = result.exceptionOrNull() is java.io.IOException
            return@withLock
        }
        refreshFailed = false
        offline = false
        Store.putRawBatch(mapOf(KEY to text, KEY_TAG to result.getOrNull()?.etag.orEmpty(),
            KEY_AT to System.currentTimeMillis().toString()))
        validCache = true
        catalog = parsed
    }

    /**
     * Порядок в магазине: сначала продвигаемые (за плату), потом остальные — в случайном порядке.
     * Порядок свой у каждого телефона и меняется раз в день, чтобы все продавцы были на виду по очереди.
     */
    private fun daySeed(): Long {
        val device = Store.getRaw("shop_seed")?.toLongOrNull()
            ?: kotlin.random.Random.nextLong(1, Long.MAX_VALUE / 2).also { Store.putRaw("shop_seed", it.toString()) }
        return device + java.time.LocalDate.now().toEpochDay()
    }

    fun rankSellers(sellers: List<Seller>): List<Seller> {
        val seed = daySeed()
        val (promo, rest) = sellers.partition { it.promoted }
        return promo.shuffled(kotlin.random.Random(seed)) + rest.shuffled(kotlin.random.Random(seed + 1))
    }

    fun rankProducts(products: List<Product>, catalog: Catalog): List<Product> {
        val order = rankSellers(catalog.sellers).withIndex().associate { (i, s) -> s.id to i }
        val seed = daySeed()
        val (promo, rest) = products.partition { catalog.seller(it.seller)?.promoted == true }
        return promo.sortedBy { order[it.seller] ?: Int.MAX_VALUE } + rest.shuffled(kotlin.random.Random(seed + 2))
    }

    /** Адрес картинки: полный URL или путь внутри репозитория каталога. */
    fun imageUrl(path: String): String? = when {
        path.isBlank() -> null
        path.startsWith("http://") || path.startsWith("https://") -> path
        path.startsWith("asset:") -> "file:///android_asset/" + path.removePrefix("asset:")
        else -> CONTENT_BASE + path
    }

    private fun parseOffers(rows: JSONArray?): List<Offer> {
        if (rows == null) return emptyList()
        return (0 until rows.length()).mapNotNull { index ->
            val row = rows.optJSONObject(index) ?: return@mapNotNull null
            val id = (row.opt("id") as? String)?.trim().orEmpty()
            val title = (row.opt("title") as? String)?.trim().orEmpty()
            val conditions = (row.opt("conditions") as? String)?.trim().orEmpty()
            if (id.isEmpty() || title.isEmpty() || conditions.isEmpty()) return@mapNotNull null
            val end = try {
                LocalDate.parse(row.optString("valid_until"))
            } catch (_: DateTimeParseException) {
                return@mapNotNull null
            }
            Offer(id, title, conditions, end)
        }.distinctBy { it.id }
    }

    /** A valid empty directory has all three lists. A partial response must not
     * replace a good cache or supply duplicate IDs to the keyed Compose list. */
    internal fun parseDelivery(json: String): Catalog {
        val root = JSONObject(json)
        require(root.optInt("version", 1) == 1)
        require(!root.optBoolean("demo") || BuildConfig.DEBUG)
        listOf("categories", "sellers", "products").forEach { name ->
            val rows = root.getJSONArray(name)
            val ids = HashSet<String>()
            for (i in 0 until rows.length()) {
                val row = rows.getJSONObject(i)
                val id = row.get("id") as? String
                require(!id.isNullOrBlank() && ids.add(id))
                if (name == "sellers") require(!(row.opt("name") as? String).isNullOrBlank())
            }
        }
        val catalog = parseObject(root)
        require(catalog.products.size == root.getJSONArray("products").length())
        require(catalog.products.none { it.title.isEmpty })
        return catalog
    }

    fun parse(json: String): Catalog = parseObject(JSONObject(json))

    private fun parseObject(root: JSONObject): Catalog {
        fun text(o: JSONObject, key: String): Text {
            val v = o.opt(key)
            return when (v) {
                is JSONObject -> Text(v.keys().asSequence().associateWith { (v.opt(it) as? String).orEmpty() })
                is String -> Text(mapOf("ru" to v))
                else -> Text(emptyMap())
            }
        }
        fun strings(a: JSONArray?): List<String> = if (a == null) emptyList() else (0 until a.length()).mapNotNull { (a.opt(it) as? String)?.trim()?.takeIf(String::isNotEmpty) }.distinct()
        fun objects(name: String): List<JSONObject> = root.optJSONArray(name)?.let { a -> (0 until a.length()).map { a.getJSONObject(it) } } ?: emptyList()

        val categories = objects("categories").map { Category(it.getString("id"), text(it, "names"), it.optString("icon", "store")) }
        val sellers = objects("sellers").map {
            Seller(
                id = it.getString("id"),
                name = it.getString("name"),
                partner = it.optBoolean("partner"),
                city = text(it, "city"),
                description = text(it, "description"),
                address = (it.opt("address") as? String).orEmpty().trim(),
                phone = (it.opt("phone") as? String).orEmpty().trim(),
                telegram = (it.opt("telegram") as? String).orEmpty().trim().removePrefix("@"),
                whatsapp = (it.opt("whatsapp") as? String).orEmpty().trim(),
                instagram = (it.opt("instagram") as? String).orEmpty().trim().removePrefix("@"),
                website = (it.opt("website") as? String).orEmpty().trim(),
                lat = it.optDouble("lat").takeIf { d -> d in -90.0..90.0 },
                lon = it.optDouble("lon").takeIf { d -> d in -180.0..180.0 },
                logo = (it.opt("logo") as? String).orEmpty().trim(),
                cover = (it.opt("cover") as? String).orEmpty().trim(),
                categories = strings(it.optJSONArray("categories")),
                accent = it.optString("accent").removePrefix("#").takeIf { s -> s.length == 6 }?.toLongOrNull(16),
                promoUntil = it.optLong("promo_until"),
                offers = parseOffers(it.optJSONArray("offers")),
            )
        }
        val sellerIds = sellers.mapTo(HashSet()) { it.id }
        val products = objects("products").map {
            Product(
                id = it.getString("id"),
                seller = it.getString("seller"),
                category = it.optString("category"),
                title = text(it, "title"),
                description = text(it, "description"),
                price = it.optLong("price", -1).takeIf { p -> p >= 0 },
                oldPrice = it.optLong("old_price", -1).takeIf { p -> p >= 0 },
                unit = text(it, "unit"),
                currency = it.optString("currency", "RUB"),
                images = strings(it.optJSONArray("images")),
            )
        }.filter { p -> p.seller in sellerIds }
        // Old releases cached an example directory. Only debug builds may render its fictitious shops.
        val demo = root.optBoolean("demo")
        val visible = !demo || BuildConfig.DEBUG
        return Catalog(
            demo && visible, root.optString("contact_telegram").removePrefix("@"),
            root.optString("seller_bot").removePrefix("@"), root.optString("donate_url"), categories,
            if (visible) sellers else emptyList(), if (visible) products else emptyList(),
            root.optString("seller_portal").takeIf { it == SELLER_PORTAL },
        )
    }

    /** «2 500 ₽» */
    fun price(value: Long, currency: String): String {
        val digits = value.toString().reversed().chunked(3).joinToString(" ").reversed()
        val sign = when (currency) {
            "RUB" -> "₽"
            "USD" -> "$"
            "EUR" -> "€"
            "KZT" -> "₸"
            "UZS" -> "сўм"
            "TJS" -> "сом."
            "KGS" -> "сом"
            "AZN" -> "₼"
            "TRY" -> "₺"
            else -> currency
        }
        return "$digits $sign"
    }
}
