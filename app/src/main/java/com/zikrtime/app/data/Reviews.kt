package com.zikrtime.app.data

import com.zikrtime.app.BuildConfig
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.DataOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

/**
 * Отзывы о компаниях магазина и местах для намаза.
 * Одобренные лежат в reviews.json; новый отзыв приложение кладёт в закрытое хранилище по подписанной форме,
 * владелец проверяет его в Telegram-боте.
 */
object Reviews {
    private const val REMOTE = Shop.CONTENT_BASE + "reviews.json"
    private const val KEY = "reviews_json"
    private const val KEY_TAG = "reviews_etag"
    private const val KEY_AT = "reviews_at"
    private const val KEY_SENT = "reviews_sent"
    private const val KEY_DEVICE = "reviews_device"
    private const val KEY_PENDING = "reviews_pending_receipts"
    private val refreshLock = Mutex()
    private val sendLock = Mutex()
    private var cached = false
    private const val REFRESH_MS = 60 * 1000L

    class Item(val rating: Int, val text: String, val name: String, val date: Long)
    class Summary(val avg: Double, val count: Int, val items: List<Item>)
    class Upload(val url: String, val prefix: String, val max: Int, val expires: Long, val fields: Map<String, String>)
    class Data(val reviews: Map<String, Summary>, val upload: Upload?)

    var data by mutableStateOf<Data?>(null)
        private set

    fun load(): Data {
        data?.let { return it }
        val stored = Store.getRaw(KEY)?.let { runCatching { parse(it) }.getOrNull() }
        cached = stored != null
        return (stored ?: Data(emptyMap(), null)).also { data = it }
    }

    fun summary(target: String): Summary? = (data ?: load()).reviews[target]

    suspend fun refresh(force: Boolean = false) = refreshLock.withLock {
        load()
        val last = Store.getRaw(KEY_AT)?.toLongOrNull() ?: 0L
        if (!force && cached && System.currentTimeMillis() - last in 0 until REFRESH_MS) return@withLock
        val etag = if (cached) Store.getRaw(KEY_TAG) else null
        val result = withContext(Dispatchers.IO) { runCatching { Net.getIfChanged(REMOTE, etag) } }
        if (result.isFailure) return@withLock
        if (result.getOrNull() == null) {
            Store.putRaw(KEY_AT, System.currentTimeMillis().toString())
            return@withLock
        }
        val text = result.getOrNull()?.text ?: return@withLock
        val parsed = withContext(Dispatchers.Default) { runCatching { parse(text) }.getOrNull() } ?: return@withLock
        Store.putRawBatch(mapOf(KEY to text, KEY_TAG to result.getOrNull()?.etag.orEmpty(),
            KEY_AT to System.currentTimeMillis().toString()))
        cached = true
        data = parsed
    }

    fun parse(json: String): Data {
        val root = JSONObject(json)
        val map = HashMap<String, Summary>()
        root.getJSONObject("reviews").let { r ->
            r.keys().forEach { target ->
                val o = r.getJSONObject(target)
                val arr = o.optJSONArray("items")
                val items = (0 until (arr?.length() ?: 0)).map { i ->
                    val it = arr!!.getJSONObject(i)
                    val rating = it.getInt("r")
                    val timestamp = it.getLong("d")
                    require(rating in 1..5 && timestamp in 0..253402300799L)
                    Item(rating, it.optString("t"), it.optString("n"), timestamp)
                }
                val avg = o.getDouble("avg")
                val count = o.getInt("n")
                require(avg in 1.0..5.0 && count > 0 && count >= items.size)
                map[target] = Summary(avg, count, items)
            }
        }
        val upload = root.optJSONObject("upload")?.let { u ->
            val f = u.optJSONObject("fields") ?: return@let null
            Upload(
                url = u.optString("url"), prefix = u.optString("prefix"), max = u.optInt("max", 4096),
                expires = u.optLong("expires"),
                fields = f.keys().asSequence().associateWith { f.getString(it) },
            )
        }
        return Data(map, upload)
    }

    /** Уже оставляли отзыв об этом месте/компании с этого телефона. */
    fun alreadySent(target: String): Boolean = target in (Store.getRaw(KEY_SENT)?.split('\n') ?: emptyList())

    private fun device(): String =
        Store.getRaw(KEY_DEVICE) ?: UUID.randomUUID().toString().replace("-", "").take(20).also { Store.putRaw(KEY_DEVICE, it) }

    enum class SendResult { OK, OFFLINE, ERROR, DEBUG_DISABLED }

    // Only IDs, never the draft text or the reviewer's name. An interrupted
    // acknowledgement reuses the upload key and the moderator's delivery ID.
    private fun pending(): LinkedHashMap<String, String> {
        val saved = runCatching { JSONObject(Store.getRaw(KEY_PENDING) ?: "{}") }.getOrNull() ?: return linkedMapOf()
        return saved.keys().asSequence().associateWithTo(linkedMapOf()) { saved.optString(it) }
    }

    private fun receiptFor(target: String): String {
        val ids = pending()
        ids[target]?.takeIf { runCatching { UUID.fromString(it) }.isSuccess }?.let { return it }
        while (ids.size >= 24) ids.remove(ids.keys.first())
        val receipt = UUID.randomUUID().toString()
        ids[target] = receipt
        Store.putRaw(KEY_PENDING, JSONObject(ids as Map<*, *>).toString())
        return receipt
    }

    /** Отправить отзыв на проверку. target — «seller:<id>» или «place:<id>». */
    suspend fun send(target: String, rating: Int, text: String, name: String): SendResult {
        // Do not load or renew an upload form for a debug submission.
        if (BuildConfig.DEBUG) return SendResult.DEBUG_DISABLED
        return sendLock.withLock {
            if (alreadySent(target)) SendResult.OK else deliver(target, rating, text, name)
        }
    }

    private suspend fun deliver(target: String, rating: Int, text: String, name: String): SendResult {
        var form = (data ?: load()).upload
        if (form == null || form.expires * 1000 < System.currentTimeMillis() + 60_000) {
            refresh(force = true)
            form = data?.upload
        }
        if (form == null || form.expires * 1000 <= System.currentTimeMillis()) return SendResult.ERROR
        val receipt = receiptFor(target)
        val body = JSONObject()
            .put("request_id", receipt)
            .put("target", target).put("rating", rating.coerceIn(1, 5))
            .put("text", text.trim().take(600)).put("name", name.trim().take(40))
            .put("device", device()).put("ts", System.currentTimeMillis() / 1000)
            .toString().toByteArray(Charsets.UTF_8)
        if (body.size > form.max) return SendResult.ERROR
        val result = withContext(Dispatchers.IO) { runCatching { post(form, body, receipt) } }
        val code = result.getOrNull()
        return when {
            code != null && code in 200..299 -> {
                val sent = ((Store.getRaw(KEY_SENT)?.split('\n') ?: emptyList()) + target).takeLast(500)
                val remaining = pending().apply { remove(target) }
                Store.putRawBatch(mapOf(KEY_SENT to sent.joinToString("\n"),
                    KEY_PENDING to JSONObject(remaining as Map<*, *>).toString()))
                SendResult.OK
            }
            result.exceptionOrNull() is java.io.IOException -> SendResult.OFFLINE
            else -> SendResult.ERROR
        }
    }

    /** S3 POST Object: поля формы, затем файл (multipart/form-data). Возвращает HTTP-код. */
    private fun post(form: Upload, file: ByteArray, receipt: String): Int {
        val boundary = "----zikr" + UUID.randomUUID().toString().replace("-", "")
        check(!BuildConfig.DEBUG) { "Review uploads are disabled on debug builds" }
        val conn = URL(form.url).openConnection() as HttpURLConnection
        conn.connectTimeout = 10_000
        conn.readTimeout = 15_000
        conn.requestMethod = "POST"
        conn.doOutput = true
        conn.setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
        try {
            DataOutputStream(conn.outputStream).use { out ->
                fun field(name: String, value: String) {
                    out.write("--$boundary\r\nContent-Disposition: form-data; name=\"$name\"\r\n\r\n$value\r\n".toByteArray(Charsets.UTF_8))
                }
                field("key", form.prefix + receipt + ".json")
                form.fields.forEach { (k, v) -> field(k, v) }
                out.write("--$boundary\r\nContent-Disposition: form-data; name=\"file\"; filename=\"review.json\"\r\nContent-Type: application/json\r\n\r\n".toByteArray(Charsets.UTF_8))
                out.write(file)
                out.write("\r\n--$boundary--\r\n".toByteArray(Charsets.UTF_8))
            }
            return conn.responseCode
        } finally {
            conn.disconnect()
        }
    }
}
