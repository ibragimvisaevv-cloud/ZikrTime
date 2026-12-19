package com.zikrtime.app.data

import android.content.Context
import android.content.SharedPreferences
import androidx.compose.runtime.mutableStateMapOf
import com.zikrtime.app.prayer.AsrMadhab
import com.zikrtime.app.prayer.CalcMethod
import com.zikrtime.app.prayer.Prayer
import java.time.DayOfWeek
import java.time.LocalDate
import org.json.JSONObject
import org.json.JSONArray

/**
 * Все настройки и прогресс пользователя. Хранятся в SharedPreferences на телефоне
 * и одновременно в наблюдаемой карте, чтобы экраны Compose обновлялись сами.
 * Вызывать только из главного потока.
 */
object Store {

    const val BONUS_MINUTES_PER_ROUND = 10
    const val MAX_BONUS_MINUTES_PER_DAY = 60
    const val CORRECT_ANSWERS_PER_ROUND = 3

    private lateinit var prefs: SharedPreferences
    private val cache = mutableStateMapOf<String, Any?>()

    fun init(context: Context) {
        if (::prefs.isInitialized) return
        prefs = context.applicationContext.getSharedPreferences("zikrtime", Context.MODE_PRIVATE)
        if (!prefs.contains(GuidePolicy.DISMISSED)) {
            prefs.edit().putBoolean(GuidePolicy.DISMISSED, GuidePolicy.initialDismissed(prefs.all)).apply()
        }
        com.zikrtime.app.prayer.RegionalTimes.init(context.applicationContext)
        if (!prefs.getBoolean("prayer_history_migrated_v1", false)) {
            val snapshot = prefs.all
            val editor = prefs.edit()
            PrayerJournal.legacy(snapshot, includeRecentChecks = snapshot["personal_progress_enabled"] != false)
                .forEach { (day, marks) -> editor.putStringSet(PrayerJournal.PREFIX + day, marks) }
            editor.putBoolean("reading_enabled_FRIDAY", snapshot[K_FRIDAY] == true)
            editor.putBoolean("prayer_history_migrated_v1", true).apply()
        }
        cleanupOldDailyKeys()
        cache.putAll(prefs.all)
        // Only migrate exact pairs originally saved by the old catalog. A manual pin,
        // a GPS result without an ID or a position edited by a backup must stay untouched.
        val previous = when (cache[K_CITY_ID]) {
            "magas" -> 43.22257f to 44.77261f
            "oktyabrsky_rb" -> 54.452f to 53.3381f
            else -> null
        }
        if (previous != null && cache[K_LAT] == previous.first && cache[K_LON] == previous.second) {
            Cities.load(context).second.singleOrNull { it.id == cache[K_CITY_ID] }?.let {
                setLocation(location.copy(latitude = it.lat, longitude = it.lon))
            }
        }
        if (tasbihTarget == 34) tasbihTarget = 33
        migratePrayerAdjustments()
        val additions = CityPrayerPreferences.migrate(cache, location)
        if (additions.isNotEmpty()) {
            val edit = prefs.edit()
            additions.forEach { (key, value) -> edit.putString(key, value) }
            edit.apply()
            cache.putAll(additions)
        }
        ProgressMigration.additions(prefs.all).forEach { (key, value) -> put(key, value) }
    }

    // ---------------- Общие ----------------

    /** Additive setting: older installs retain system appearance and all existing data. */
    var appearance: String
        get() = str("appearance", "system").takeIf { it in setOf("system", "light", "dark") } ?: "system"
        set(v) = put("appearance", v.takeIf { it in setOf("system", "light", "dark") } ?: "system")

    var onboarded: Boolean
        get() = bool(K_ONBOARDED, false)
        set(v) = put(K_ONBOARDED, v)

    /** Skipping the guide and finishing it both leave it available in Settings. */
    var guideDismissed: Boolean
        get() = bool(GuidePolicy.DISMISSED, false)
        set(v) = put(GuidePolicy.DISMISSED, v)

    val location: City
        get() = City(
            id = (cache[K_CITY_ID] as? String)?.takeIf { it.isNotEmpty() }
                ?: if (cache[K_LAT] == null) Cities.DEFAULT.id else null,
            name = str(K_CITY, Cities.DEFAULT.name),
            latitude = float(K_LAT, Cities.DEFAULT.latitude.toFloat()).toDouble(),
            longitude = float(K_LON, Cities.DEFAULT.longitude.toFloat()).toDouble(),
        )

    fun setLocation(city: City) {
        // A crash or background read must never combine one city's ID with another city's coordinates.
        val latitude = city.latitude.toFloat()
        val longitude = city.longitude.toFloat()
        prefs.edit().putString(K_CITY_ID, city.id.orEmpty()).putString(K_CITY, city.name)
            .putFloat(K_LAT, latitude).putFloat(K_LON, longitude).apply()
        androidx.compose.runtime.snapshots.Snapshot.withMutableSnapshot {
            cache[K_CITY_ID] = city.id.orEmpty()
            cache[K_CITY] = city.name
            cache[K_LAT] = latitude
            cache[K_LON] = longitude
        }
    }

    private fun placeKey(key: String) = CityPrayerPreferences.key(location, key)

    var regionalPreferred: Boolean
        get() = cache[placeKey(CityPrayerPreferences.REGIONAL)] != "false"
        set(v) = put(placeKey(CityPrayerPreferences.REGIONAL), v.toString())

    var method: CalcMethod
        get() = (cache[placeKey(K_METHOD)] as? String)?.let { value -> CalcMethod.entries.find { it.name == value } }
            ?: com.zikrtime.app.prayer.RegionalTimes.defaultMethod()
        set(v) = put(placeKey(K_METHOD), v.name)

    var madhab: AsrMadhab
        get() = AsrMadhab.entries.find { it.name == cache[placeKey(K_MADHAB)] } ?: com.zikrtime.app.prayer.RegionalTimes.defaultAsr()
        set(v) = put(placeKey(K_MADHAB), v.name)

        /** Разрешить сетевые обновления расписаний и определение часового пояса GPS-точки. */
    var onlineTimes: Boolean
        get() = bool(K_ONLINE, true)
        set(v) = put(K_ONLINE, v)

    /** Когда в последний раз удалось загрузить время из интернета (мс), 0 — ни разу. */
    var onlineUpdatedAt: Long
        get() = long(K_ONLINE_AT, 0L)
        set(v) = put(K_ONLINE_AT, v)

    /** Ручная поправка в минутах для каждого времени (−30…+30), чтобы совпасть с расписанием мечети. */
    fun adjustment(prayer: Prayer): Int = int(PrayerAdjustments.key(location, prayer), 0)

    fun setAdjustment(prayer: Prayer, minutes: Int) = put(PrayerAdjustments.key(location, prayer), minutes.coerceIn(-30, 30))

    fun clearAdjustments() {
        val keys = Prayer.entries.map { PrayerAdjustments.key(location, it) }
        val editor = prefs.edit()
        keys.forEach { editor.remove(it) }
        editor.apply()
        androidx.compose.runtime.snapshots.Snapshot.withMutableSnapshot {
            keys.forEach { cache.remove(it) }
        }
    }

    private fun migratePrayerAdjustments() {
        if (prefs.getBoolean(PrayerAdjustments.migrated, false)) return
        val migrated = PrayerAdjustments.migrate(prefs.all, location)
        val editor = prefs.edit().putBoolean(PrayerAdjustments.migrated, true)
        migrated.forEach { (key, minutes) -> editor.putInt(key, minutes) }
        editor.apply()
        cache.putAll(migrated)
        cache[PrayerAdjustments.migrated] = true
    }

    // ---------------- Уведомления о намазе ----------------

    var prayerNotifications: Boolean
        get() = bool(K_NOTIFY, true)
        set(v) = put(K_NOTIFY, v)

    /** Проигрывать азан вместе с уведомлением о намазе. */
    var notificationAdhan: Boolean
        get() = bool(K_NOTIFY_ADHAN, false)
        set(v) = put(K_NOTIFY_ADHAN, v)

    /** Какая запись азана звучит в уведомлениях (id из AdhanSound.voices). */
    var notificationVoice: String
        get() = str(K_NOTIFY_VOICE, "adhan")
        set(v) = put(K_NOTIFY_VOICE, v)

    /** Пятничные напоминания (сура «Аль-Кахф», салават, час принятия дуа). */
    var fridayReminders: Boolean
        get() = bool(K_FRIDAY, false)
        set(v) = put(K_FRIDAY, v)

    // ---------------- Будильник на фаджр ----------------

    var alarmEnabled: Boolean
        get() = bool(K_ALARM_ON, false)
        set(v) = put(K_ALARM_ON, v)

    /** За сколько минут до фаджра будить (0 — ровно во время фаджра). */
    var alarmOffsetMinutes: Int
        get() = int(K_ALARM_OFFSET, 30)
        set(v) = put(K_ALARM_OFFSET, v.coerceIn(0, 120))

    var alarmDays: Set<DayOfWeek>
        get() = (cache[K_ALARM_DAYS] as? Set<*>)?.mapNotNull { (it as? String)?.toIntOrNull()?.let(DayOfWeek::of) }?.toSet()
            ?: DayOfWeek.values().toSet()
        set(v) = put(K_ALARM_DAYS, v.map { it.value.toString() }.toSet())

    /** "adhan", "adhan_2", "adhan_3" — записи азана, "system" — мелодия будильника телефона. */
    var alarmSound: String
        get() = str(K_ALARM_SOUND, "adhan")
        set(v) = put(K_ALARM_SOUND, v)

    var alarmMaxVolume: Boolean
        get() = bool(K_ALARM_MAXVOL, true)
        set(v) = put(K_ALARM_MAXVOL, v)

    var alarmVibrate: Boolean
        get() = bool(K_ALARM_VIBRATE, true)
        set(v) = put(K_ALARM_VIBRATE, v)

    /** Выключать будильник только правильным ответом на вопрос — чтобы точно проснуться. */
    var alarmWakeCheck: Boolean
        get() = bool(K_ALARM_WAKECHECK, false)
        set(v) = put(K_ALARM_WAKECHECK, v)

    var alarmSnoozeAllowed: Boolean
        get() = bool(K_ALARM_SNOOZE, false)
        set(v) = put(K_ALARM_SNOOZE, v)

    /** Время отложенного сигнала (мс) или 0. */
    var alarmSnoozeAt: Long
        get() = long(K_ALARM_SNOOZE_AT, 0L)
        set(v) = put(K_ALARM_SNOOZE_AT, v)

    // ---------------- Контроль соцсетей ----------------

    var blockingEnabled: Boolean
        get() = bool(K_BLOCKING, false)
        set(v) = put(K_BLOCKING, v)

    var dailyLimitMinutes: Int
        get() = int(K_LIMIT, 30)
        set(v) = put(K_LIMIT, v)

    var blockedPackages: Set<String>
        get() = strSet(K_PACKAGES)
        set(v) = put(K_PACKAGES, v)

    var appsInitialized: Boolean
        get() = bool(K_APPS_INIT, false)
        set(v) = put(K_APPS_INIT, v)

    var prayerLockEnabled: Boolean
        get() = bool(K_PRAYER_LOCK, true)
        set(v) = put(K_PRAYER_LOCK, v)

    /** Проверка блокировки: до этого момента (мс) соцсети закрываются, как во время намаза. */
    var testLockUntil: Long
        get() = long(K_TEST_LOCK, 0L)
        set(v) = put(K_TEST_LOCK, v)

    var prayerLockMinutes: Int
        get() = int(K_PRAYER_LOCK_MIN, 15)
        set(v) = put(K_PRAYER_LOCK_MIN, v)

    fun bonusMinutes(date: LocalDate = LocalDate.now()): Int = int(K_BONUS + date, 0)

    fun allowedMinutes(date: LocalDate = LocalDate.now()): Int = dailyLimitMinutes + bonusMinutes(date)

    // ---------------- Намазы ----------------

    fun prayedOn(date: LocalDate): Set<Prayer> =
        strSet(K_PRAYED + date).mapNotNull { runCatching { Prayer.valueOf(it) }.getOrNull() }.toSet()

    fun prayerMarks(date: LocalDate) = PrayerJournal.decode(strSet(PrayerJournal.PREFIX + date))

    fun pendingPrayerDates(): List<LocalDate> = cache.keys.asSequence()
        .filter { it.startsWith(PrayerJournal.PREFIX) }
        .mapNotNull { runCatching { LocalDate.parse(it.removePrefix(PrayerJournal.PREFIX)) }.getOrNull() }
        .filter { PrayerMark.MISSED in prayerMarks(it).values }
        .sortedDescending().toList()

    fun setPrayed(date: LocalDate, prayer: Prayer, done: Boolean) {
        val old = prayerMarks(date)[prayer]
        val mark = if (done) {
            if (old == PrayerMark.MISSED || old == PrayerMark.MADE_UP) PrayerMark.MADE_UP else PrayerMark.DONE
        } else if (old == PrayerMark.MADE_UP) PrayerMark.MISSED else PrayerMark.UNMARKED
        setPrayerMark(date, prayer, mark)
    }

    fun setPrayerMark(date: LocalDate, prayer: Prayer, mark: PrayerMark) {
        if (!prayer.isPrayer) return
        val done = mark == PrayerMark.DONE || mark == PrayerMark.MADE_UP
        val dayKey = K_PRAYED + date
        val recorded = prayerMarks(date)
        val previousChecks = if (cache.containsKey(dayKey) || !personalProgressEnabled) strSet(dayKey)
            else recorded.filterValues { it == PrayerMark.DONE || it == PrayerMark.MADE_UP }.keys.map { it.name }.toSet()
        val checks = previousChecks.toMutableSet().apply { if (done) add(prayer.name) else remove(prayer.name) }
        val changes = mutableMapOf(dayKey to checks.toSet())
        if (personalProgressEnabled) {
            val marks = recorded.toMutableMap().apply {
                if (mark == PrayerMark.UNMARKED) remove(prayer) else put(prayer, mark)
            }
            changes[PrayerJournal.PREFIX + date] = PrayerJournal.encode(marks)
            val days = prayerDays.toMutableSet()
            if (Prayer.obligatory.all { marks[it] == PrayerMark.DONE || marks[it] == PrayerMark.MADE_UP }) {
                days.add(date)
            } else days.remove(date)
            changes[K_PRAYER_DAYS] = Streaks.trim(days).map { it.toString() }.toSet()
        }
        val editor = prefs.edit()
        for ((key, values) in changes) {
            if (values.isEmpty()) { editor.remove(key); cache.remove(key) }
            else { editor.putStringSet(key, values); cache[key] = values }
        }
        editor.apply()
    }

    fun readingEnabled(kind: com.zikrtime.app.prayer.ReadingKind) = bool("reading_enabled_" + kind.name, false)
    fun setReadingEnabled(kind: com.zikrtime.app.prayer.ReadingKind, enabled: Boolean) =
        put("reading_enabled_" + kind.name, enabled)
    fun readingMinute(kind: com.zikrtime.app.prayer.ReadingKind) =
        int("reading_time_" + kind.name, kind.defaultMinute).coerceIn(0, 1439)
    fun setReadingMinute(kind: com.zikrtime.app.prayer.ReadingKind, minute: Int) =
        put("reading_time_" + kind.name, minute.coerceIn(0, 1439))

    /** Намазы, после которых пользователь нажал «Я совершил намаз» — блокировка для них снята. */
    fun lockDismissed(date: LocalDate): Set<Prayer> =
        strSet(K_LOCK_OFF + date).mapNotNull { runCatching { Prayer.valueOf(it) }.getOrNull() }.toSet()

    fun dismissLock(date: LocalDate, prayer: Prayer) {
        put(K_LOCK_OFF + date, (lockDismissed(date) + prayer).map { it.name }.toSet())
    }

    val prayerDays: Set<LocalDate>
        get() = dates(K_PRAYER_DAYS)

    // ---------------- Викторина ----------------

    val quizDays: Set<LocalDate>
        get() = dates(K_QUIZ_DAYS)

    val totalCorrect: Int get() = int(K_TOTAL_CORRECT, 0)
    val totalAnswered: Int get() = int(K_TOTAL_ANSWERED, 0)

    fun categoryCorrect(category: String): Int = int(K_CAT_CORRECT + category, 0)

    /** Недавно заданные вопросы — чтобы не повторяться. */
    val recentQuestions: List<String>
        get() = str(K_RECENT_Q, "").split(',').filter { it.isNotEmpty() }

    fun recordAnswer(questionId: String, category: String, correct: Boolean) {
        if (personalProgressEnabled) {
            put(K_TOTAL_ANSWERED, totalAnswered + 1)
            if (correct) {
                put(K_TOTAL_CORRECT, totalCorrect + 1)
                put(K_CAT_CORRECT + category, categoryCorrect(category) + 1)
            }
        }
        put(K_RECENT_Q, (listOf(questionId) + recentQuestions.filter { it != questionId }).take(60).joinToString(","))
    }

    fun recordRoundCompleted(date: LocalDate = LocalDate.now()) {
        if (personalProgressEnabled) put(K_QUIZ_DAYS, Streaks.trim(quizDays + date).map { it.toString() }.toSet())
    }

    // ---------------- Тасбих ----------------

    var tasbihCount: Int
        get() = int(K_TASBIH_COUNT, 0)
        set(v) = put(K_TASBIH_COUNT, v)

    var tasbihTarget: Int
        get() = int(K_TASBIH_TARGET, 33)
        set(v) = put(K_TASBIH_TARGET, v)

    var tasbihSoundEnabled: Boolean
        get() = bool("tasbih_bead_sound", true)
        set(v) = put("tasbih_bead_sound", v)

    /** Отмеченные дни поста (ISO-даты). */
    var ramadanFasts: Set<String>
        get() = strSet("ramadan_fasts")
        set(v) = put("ramadan_fasts", v)

    /** Сдвиг начала Рамадана относительно календаря Умм аль-Кура (−1, 0, +1 день) — как объявит муфтият. */
    var ramadanShift: Int
        get() = int("ramadan_shift", 0)
        set(v) = put("ramadan_shift", v)

    var tasbihPhrase: Int
        get() = int(K_TASBIH_PHRASE, 0)
        set(v) = put(K_TASBIH_PHRASE, v)

    fun tasbihToday(date: LocalDate = LocalDate.now()): Int = int(K_TASBIH_DAY + date, 0)

    fun addTasbih(date: LocalDate = LocalDate.now()) {
        // One accepted release must update both counters in a single preference transaction.
        val total = tasbihCount.coerceIn(0, Int.MAX_VALUE - 1) + 1
        val day = if (personalProgressEnabled) tasbihToday(date).coerceIn(0, Int.MAX_VALUE - 1) + 1 else null
        val editor = prefs.edit().putInt(K_TASBIH_COUNT, total)
        if (day != null) editor.putInt(K_TASBIH_DAY + date, day)
        editor.apply()
        androidx.compose.runtime.snapshots.Snapshot.withMutableSnapshot {
            cache[K_TASBIH_COUNT] = total
            if (day != null) cache[K_TASBIH_DAY + date] = day
        }
    }

    /** The chooser writes only on confirmation. Changing just the goal keeps all repetitions. */
    fun selectTasbihPhrase(index: Int, goal: Int) {
        val reset = index != tasbihPhrase
        if (!reset && goal == tasbihTarget) return
        val editor = prefs.edit().putInt(K_TASBIH_PHRASE, index).putInt(K_TASBIH_TARGET, goal)
        if (reset) editor.putInt(K_TASBIH_COUNT, 0)
        editor.apply()
        androidx.compose.runtime.snapshots.Snapshot.withMutableSnapshot {
            cache[K_TASBIH_PHRASE] = index
            cache[K_TASBIH_TARGET] = goal
            if (reset) cache[K_TASBIH_COUNT] = 0
        }
    }

    // ---------------- Личный прогресс (отдельно от обучения и рабочих счётчиков) ----------------

    var personalProgressEnabled: Boolean
        get() = bool("personal_progress_enabled", true)
        set(value) = put("personal_progress_enabled", value)

    private fun progressLedger(): ProgressLedger = runCatching {
        val data = JSONObject(getRaw("personal_progress_ledger") ?: "{}")
        val events = data.optJSONArray("events") ?: JSONArray()
        val seen = data.optJSONArray("seen") ?: JSONArray()
        ProgressLedger((0 until events.length()).mapNotNull { i -> runCatching {
            val e = events.getJSONObject(i)
            ProgressEvent(e.getString("id"), LocalDate.parse(e.getString("day")), e.getString("kind"), e.optString("detail"))
        }.getOrNull() }, (0 until seen.length()).map { seen.getString(it) }.toSet())
    }.getOrDefault(ProgressLedger())

    private fun saveProgress(ledger: ProgressLedger) {
        val events = JSONArray()
        ledger.events.forEach { e -> events.put(JSONObject().put("id", e.id).put("day", e.day.toString()).put("kind", e.kind).put("detail", e.detail)) }
        putRaw("personal_progress_ledger", JSONObject().put("events", events).put("seen", JSONArray(ledger.seenIds.toList())).toString())
    }

    private fun recordProgress(event: ProgressEvent) {
        if (!personalProgressEnabled) return
        val old = progressLedger()
        val updated = old.record(true, event)
        if (updated != old) saveProgress(updated)
    }

    fun recordLearningCompleted(sessionId: String, category: String?, review: Boolean) {
        recordProgress(ProgressEvent("complete:$sessionId", LocalDate.now(), if (review) "review_complete" else "complete", category.orEmpty()))
    }

    fun recordReviewedQuestion(eventId: String, questionId: String) {
        recordProgress(ProgressEvent("review:$eventId", LocalDate.now(), "review", questionId))
    }

    fun recordMaterialCompleted(sessionId: String) {
        recordProgress(ProgressEvent("material:$sessionId", LocalDate.now(), "material_complete"))
    }

    fun personalProgressSummary(today: LocalDate = LocalDate.now(), days: Int = 30): ProgressSummary = progressLedger().summary(today, days)

    fun clearPersonalProgress() {
        val ledger = progressLedger().clear()
        val editor = prefs.edit()
        cache.keys.toList().filter(ProgressMigration::isHistoricalKey).forEach { key -> editor.remove(key); cache.remove(key) }
        editor.apply()
        saveProgress(ledger)
        QuranStatistics.clear()
    }

    /** Recover the receipt if the process stopped after awarding minutes but before saving RESULT. */
    fun quizBonusForSession(sessionId: String): Int = runCatching {
        JSONObject(getRaw("quiz_reward_guard_v1") ?: "{}").optJSONObject("awards")?.optInt(sessionId) ?: 0
    }.getOrDefault(0)

    /** Reward state is operational: never cleared or disabled by the personal-progress switch. */
    fun awardQuizBonusOnce(sessionId: String, questionIds: Set<String>, date: LocalDate = LocalDate.now()): Int {
        if (date != LocalDate.now()) return 0 // A session carried across midnight does not backdate another reward.
        val data = runCatching { JSONObject(getRaw("quiz_reward_guard_v1") ?: "{}") }.getOrDefault(JSONObject())
        val sessions = data.optJSONArray("sessions") ?: JSONArray()
        val times = data.optJSONObject("questions") ?: JSONObject()
        val ledger = QuizRewardLedger(
            (0 until sessions.length()).map { sessions.getString(it) }.toSet(),
            times.keys().asSequence().associateWith { times.optLong(it) },
            data.optString("day").takeIf { it.isNotBlank() }?.let { runCatching { LocalDate.parse(it) }.getOrNull() },
            data.optLong("time"),
        )
        val now = System.currentTimeMillis()
        if (!ledger.eligible(sessionId, questionIds, date, now, CORRECT_ANSWERS_PER_ROUND)) return 0
        val current = bonusMinutes(date)
        val added = (MAX_BONUS_MINUTES_PER_DAY - current).coerceIn(0, BONUS_MINUTES_PER_ROUND)
        if (added <= 0) return 0
        val updated = ledger.awarded(sessionId, questionIds, date, now)
        val receipts = data.optJSONObject("awards") ?: JSONObject()
        receipts.put(sessionId, added)
        val encoded = JSONObject().put("sessions", JSONArray(updated.sessions.toList())).put("questions", JSONObject(updated.questionTimes))
            .put("day", updated.highWaterDay.toString()).put("time", updated.highWaterTime).put("awards", receipts).toString()
        // One editor commits both reward and duplicate guard to the same preferences transaction.
        prefs.edit().putInt(K_BONUS + date, current + added).putString("quiz_reward_guard_v1", encoded).apply()
        cache[K_BONUS + date] = current + added
        cache["quiz_reward_guard_v1"] = encoded
        return added
    }

    // ---------------- Служебное ----------------

    fun getRaw(key: String): String? = cache[key] as? String

    fun putRaw(key: String, value: String) = put(key, value)

    /** Commit a downloaded payload and its timestamp as one SharedPreferences edit.
     * Like putRaw, this must be called on the main thread. */
    fun putRawBatch(items: Map<String, String>) {
        if (items.isEmpty() || items.all { (key, value) -> cache[key] == value }) return
        val editor = prefs.edit()
        items.forEach { (key, value) -> editor.putString(key, value) }
        editor.apply()
        cache.putAll(items)
    }

    /** Удаляет сохранённые ключи с этим префиксом, кроме перечисленных. */
    fun removeRawExcept(prefix: String, keep: Set<String>) {
        val editor = prefs.edit()
        for (key in cache.keys.toList()) {
            if (key.startsWith(prefix) && key !in keep) {
                editor.remove(key)
                cache.remove(key)
            }
        }
        editor.apply()
    }

    private fun cleanupOldDailyKeys() {
        val cutoff = LocalDate.now().minusDays(7)
        val editor = prefs.edit()
        for (key in prefs.all.keys) {
            // Personal history is only removed by the explicit statistics reset.
            val prefix = listOf(K_BONUS, K_PRAYED, K_LOCK_OFF).firstOrNull { key.startsWith(it) } ?: continue
            val date = runCatching { LocalDate.parse(key.removePrefix(prefix)) }.getOrNull() ?: continue
            if (date.isBefore(cutoff)) editor.remove(key)
        }
        editor.apply()
    }

    private fun dates(key: String): Set<LocalDate> =
        strSet(key).mapNotNull { runCatching { LocalDate.parse(it) }.getOrNull() }.toSet()

    private fun bool(key: String, def: Boolean) = cache[key] as? Boolean ?: def
    private fun int(key: String, def: Int) = cache[key] as? Int ?: def
    private fun float(key: String, def: Float) = cache[key] as? Float ?: def
    private fun long(key: String, def: Long) = cache[key] as? Long ?: def
    private fun str(key: String, def: String) = cache[key] as? String ?: def

    @Suppress("UNCHECKED_CAST")
    private fun strSet(key: String): Set<String> = (cache[key] as? Set<String>) ?: emptySet()

    private fun put(key: String, value: Any) {
        val editor = prefs.edit()
        @Suppress("UNCHECKED_CAST")
        when (value) {
            is Boolean -> editor.putBoolean(key, value)
            is Int -> editor.putInt(key, value)
            is Float -> editor.putFloat(key, value)
            is Long -> editor.putLong(key, value)
            is String -> editor.putString(key, value)
            is Set<*> -> editor.putStringSet(key, HashSet(value as Set<String>))
            else -> error("Неподдерживаемый тип для $key")
        }
        editor.apply()
        cache[key] = if (value is Set<*>) HashSet(value) else value
    }

    private const val K_ONBOARDED = "onboarded"
    private const val K_CITY_ID = "city_id"
    private const val K_CITY = "city"
    private const val K_LAT = "lat"
    private const val K_LON = "lon"
    private const val K_METHOD = "method"
    private const val K_MADHAB = "madhab"
    private const val K_NOTIFY = "notify"
    private const val K_NOTIFY_ADHAN = "notify_adhan"
    private const val K_NOTIFY_VOICE = "notify_voice"
    private const val K_FRIDAY = "friday_reminders"
    private const val K_ONLINE = "online_times"
    private const val K_ONLINE_AT = "online_updated_at"
    private const val K_ALARM_ON = "alarm_on"
    private const val K_ALARM_OFFSET = "alarm_offset"
    private const val K_ALARM_DAYS = "alarm_days"
    private const val K_ALARM_SOUND = "alarm_sound"
    private const val K_ALARM_MAXVOL = "alarm_max_volume"
    private const val K_ALARM_VIBRATE = "alarm_vibrate"
    private const val K_ALARM_WAKECHECK = "alarm_wake_check"
    private const val K_ALARM_SNOOZE = "alarm_snooze"
    private const val K_ALARM_SNOOZE_AT = "alarm_snooze_at"
    private const val K_BLOCKING = "blocking"
    private const val K_LIMIT = "limit"
    private const val K_PACKAGES = "packages"
    private const val K_APPS_INIT = "apps_init"
    private const val K_PRAYER_LOCK = "prayer_lock"
    private const val K_PRAYER_LOCK_MIN = "prayer_lock_min"
    private const val K_TEST_LOCK = "test_lock_until"
    private const val K_BONUS = "bonus_"
    private const val K_PRAYED = "prayed_"
    private const val K_LOCK_OFF = "lockoff_"
    private const val K_PRAYER_DAYS = "prayer_days"
    private const val K_QUIZ_DAYS = "quiz_days"
    private const val K_TOTAL_CORRECT = "total_correct"
    private const val K_TOTAL_ANSWERED = "total_answered"
    private const val K_CAT_CORRECT = "cat_correct_"
    private const val K_RECENT_Q = "recent_questions"
    private const val K_TASBIH_COUNT = "tasbih_count"
    private const val K_TASBIH_TARGET = "tasbih_target"
    private const val K_TASBIH_PHRASE = "tasbih_phrase"
    private const val K_TASBIH_DAY = "tasbih_day_"
}
