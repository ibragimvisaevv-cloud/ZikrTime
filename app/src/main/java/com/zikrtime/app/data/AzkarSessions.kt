package com.zikrtime.app.data

import org.json.JSONObject
import java.time.LocalDate
import java.util.UUID

/** Separate progress for each period. A change of local date requires an explicit choice.
 * Keep the v2 schema extensible; older undated sessions are adopted on first use.
 * UI and Store access are confined to the main thread.
 */
internal class AzkarSessions(
    private val load: () -> String?,
    private val save: (String) -> Unit,
    private val onComplete: (String) -> Unit,
    private val today: () -> LocalDate = { LocalDate.now() },
) {
    private val periods = setOf("morning", "evening")
    private fun read() = runCatching { JSONObject(load() ?: "{}") }.getOrElse { JSONObject() }

    val pendingPeriod: String? get() = read().let { root ->
        (listOf(root.optString("last")) + periods).firstOrNull { p ->
            p in periods && root.optJSONObject(p)?.optBoolean("complete", true) == false
        }
    }

    private fun readCount(data: JSONObject?, item: AzkarEntry) =
        data?.optJSONObject("counts")?.optLong(item.id, 0L)
            ?.coerceIn(0L, item.repetitions.toLong())?.toInt() ?: 0

    data class Reading(
        val id: String,
        val index: Int,
        val count: Int,
        val marked: Int,
        val missing: Int?,
        val fromAnotherDay: Boolean,
    )

    fun reading(period: String): Reading {
        val items = AzkarContent.items(period)
        val data = read().optJSONObject(period)
        val index = data?.optInt("index", 0)?.coerceIn(items.indices) ?: 0
        val missing = items.indices.filter { readCount(data, items[it]) < items[it].repetitions }
        val day = data?.optString("day").orEmpty()
        return Reading(data?.optString("sessionId").orEmpty(), index, readCount(data, items[index]),
            items.size - missing.size, missing.firstOrNull(), day.isNotBlank() && day != today().toString())
    }

    private fun fresh() = JSONObject().put("index", 0).put("counts", JSONObject())
        .put("complete", false).put("sessionId", UUID.randomUUID().toString()).put("day", today().toString())

    fun start(period: String) {
        require(period in periods)
        val root = read()
        val previous = root.optJSONObject(period)
        if (previous == null || previous.optBoolean("complete", true)) {
            root.put(period, fresh())
        } else {
            if (previous.optString("sessionId").isBlank()) previous.put("sessionId", UUID.randomUUID().toString())
            if (previous.optString("day").isBlank()) previous.put("day", today().toString())
            previous.put("index", previous.optInt("index", 0).coerceIn(AzkarContent.items(period).indices))
        }
        root.put("last", period)
        save(root.toString())
    }

    /** Reject taps captured on a different card, period, day or session. Counter taps on
     * the same card always add to the latest persisted count, even before a recompose. */
    private fun active(root: JSONObject, period: String, current: Reading): JSONObject? {
        if (period !in periods || root.optString("last") != period || current.id.isBlank()) return null
        return root.optJSONObject(period)?.takeIf {
            !it.optBoolean("complete", true) && it.optString("sessionId") == current.id &&
                it.optInt("index", -1) == current.index
        }
    }

    fun chooseDay(period: String, current: Reading, restart: Boolean) {
        val root = read()
        val data = active(root, period, current) ?: return
        if (!current.fromAnotherDay || data.optString("day") == today().toString()) return
        if (restart) root.put(period, fresh()) else data.put("day", today().toString())
        save(root.toString())
    }

    fun move(period: String, current: Reading, index: Int) {
        val root = read()
        val data = active(root, period, current) ?: return
        if (data.optString("day") != today().toString()) return
        data.put("index", index.coerceIn(AzkarContent.items(period).indices))
        save(root.toString())
    }

    fun increment(period: String, current: Reading): Int? {
        val root = read()
        val data = active(root, period, current) ?: return null
        if (data.optString("day") != today().toString()) return null
        val item = AzkarContent.items(period)[current.index]
        val before = readCount(data, item)
        if (before == item.repetitions) return null
        val counts = data.optJSONObject("counts") ?: JSONObject().also { data.put("counts", it) }
        counts.put(item.id, before + 1)
        save(root.toString())
        return before + 1
    }

    fun finish(period: String, current: Reading): Boolean {
        val root = read()
        val data = active(root, period, current) ?: return false
        if (data.optString("day") != today().toString() ||
            AzkarContent.items(period).any { readCount(data, it) < it.repetitions }) return false
        data.put("complete", true)
        save(root.toString())
        onComplete("azkar:" + current.id)
        return true
    }
}
