package com.zikrtime.app.quiz

import android.content.Context
import com.zikrtime.app.i18n.Lang
import com.zikrtime.app.data.SourceInfo
import org.json.JSONObject
import kotlin.random.Random

data class Question(
    val id: String,
    val category: String,
    val text: String,
    val arabic: String?,
    val options: List<String>,
    val answerIndex: Int,
    /** Короткая справка по теме — показывается после ответа. */
    val info: String,
    val contentVersion: Int = 1,
    val source: SourceInfo = SourceInfo(),
    val difficulty: Int = 1,
    val excluded: Boolean = false,
) {
    val correctOption: String get() = options[answerIndex]

    /** Тот же вопрос с перемешанными вариантами ответа. */
    fun shuffled(random: Random = Random.Default): Question {
        val order = options.indices.shuffled(random)
        return copy(options = order.map { options[it] }, answerIndex = order.indexOf(answerIndex))
    }
}

class QuizBank(val categories: List<Pair<String, String>>, questions: List<Question>) {
    // Keep retired entries available to integrity tests. They never enter a playable round.
    internal val sourceQuestions = questions
    val questions = questions.filterNot { it.excluded || it.id in QuizExclusions.reasons }

    fun categoryName(id: String): String = categories.firstOrNull { it.first == id }?.second ?: id
    fun questionsFor(category: String?, level: Int): List<Question> = questions.filter {
        it.difficulty == level && (category == null || it.category == category)
    }
}

/**
 * Вопросы лежат в assets/quiz/<язык>.json (общие с приложением для iPhone).
 * Их можно дополнять без изменения кода — см. tools/quiz.
 */
object QuestionBank {

    private val cache = HashMap<String, QuizBank>()

    @Synchronized
    fun load(context: Context): QuizBank {
        val lang = Lang.content(context)
        cache[lang]?.let { return it }
        val assets = context.assets
        val name = listOf(lang, "en", "ru").first { runCatching { assets.open("quiz/$it.json").close() }.isSuccess }
        val json = assets.open("quiz/$name.json").bufferedReader(Charsets.UTF_8).use { it.readText() }
        return parse(json).also { cache[lang] = it }
    }

    fun parse(json: String): QuizBank {
        val root = JSONObject(json)
        val cats = root.getJSONArray("categories").let { a ->
            (0 until a.length()).map { a.getJSONObject(it).let { c -> c.getString("id") to c.getString("name") } }
        }
        val qs = root.getJSONArray("questions")
        // Never silently grade a missing answer as the first choice. Ambiguous IDs
        // are all withdrawn so history and rewards cannot be attributed by position.
        val entries = (0 until qs.length()).mapNotNull { qs.optJSONObject(it) }
        val occurrences = entries.groupingBy { it.optString("id") }.eachCount()
        val questions = entries.mapNotNull { o ->
            val id = (o.opt("id") as? String)?.takeIf { it.isNotBlank() && it == it.trim() } ?: return@mapNotNull null
            if (occurrences[id] != 1) return@mapNotNull null
            val category = (o.opt("cat") as? String)?.takeIf { it.isNotBlank() } ?: return@mapNotNull null
            val question = (o.opt("q") as? String)?.takeIf { it.isNotBlank() } ?: return@mapNotNull null
            val opts = o.optJSONArray("options") ?: return@mapNotNull null
            if (opts.length() != 4) return@mapNotNull null
            val options = (0 until opts.length()).map { index ->
                (opts.opt(index) as? String)?.takeIf { it.isNotBlank() } ?: return@mapNotNull null
            }
            if (options.distinctBy { it.trim().lowercase() }.size != options.size) return@mapNotNull null
            val answer = o.opt("answer") as? Number ?: return@mapNotNull null
            if (answer.toInt() !in options.indices || answer.toInt().toDouble() != answer.toDouble()) return@mapNotNull null
            val difficulty = if (o.has("difficulty")) o.getInt("difficulty") else 1
            require(KnowledgeLevel.fromId(difficulty) != null) { "Invalid difficulty for ${o.getString("id")}" }
            Question(
                id = id,
                category = category,
                text = question,
                arabic = o.optString("arabic").takeIf { it.isNotBlank() },
                options = options,
                answerIndex = answer.toInt(),
                info = o.optString("info"),
                contentVersion = o.optInt("contentVersion",1),
                source = SourceInfo.fromJson(o.optJSONObject("source"), o.optInt("contentVersion",1)),
                difficulty = difficulty,
                excluded = o.optBoolean("excluded", false),
            )
        }
        return QuizBank(cats, questions)
    }

    /** Порядок вопросов для раунда: сначала те, что давно не встречались. */
    fun roundOrder(bank: QuizBank, category: String?, recent: List<String>, random: Random = Random.Default,
        level: Int = KnowledgeLevel.BEGINNER.id): List<Question> {
        val pool = bank.questionsFor(category, level)
        val recentSet = recent.toSet()
        val fresh = pool.filter { it.id !in recentSet }.shuffled(random)
        val seen = pool.filter { it.id in recentSet }.shuffled(random)
        return fresh + seen
    }
}

fun String.hasArabic(): Boolean = any { it in '؀'..'ۿ' || it in 'ݐ'..'ݿ' || it in 'ﭐ'..'\uFEFF' }
