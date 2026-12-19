package com.zikrtime.app.data

import java.text.Normalizer
import java.util.Locale

/** Normalize navigation labels only. The Arabic Quran, translation and notes stay untouched. */
object QuranIndexSearch {
    private val reference = Regex("""([0-9]{1,3})\s*[:/]\s*([0-9]{1,3})""")
    private val number = Regex("[0-9]{1,3}")

    private fun digits(raw: String) = buildString {
        for (c in raw.trim()) append(c.digitToIntOrNull()?.let { '0' + it } ?: c)
    }

    private fun label(raw: String): String {
        val folded = Normalizer.normalize(raw.lowercase(Locale.ROOT), Normalizer.Form.NFD)
        return folded.filter { it.isLetterOrDigit() && it != 'ـ' }
            .replace('ٱ', 'ا').replace('ı', 'i')
    }

    fun verse(query: String): Int? =
        reference.matchEntire(digits(query))?.groupValues?.get(2)?.toInt()

    fun filter(surahs: List<QuranSurah>, query: String): List<QuranSurah> {
        val raw = digits(query)
        if (raw.isEmpty()) return surahs
        val match = reference.matchEntire(raw)
        if (match != null) {
            val surah = match.groupValues[1].toInt()
            val ayah = match.groupValues[2].toInt()
            return surahs.filter { it.id == surah && ayah in 1..it.ayahCount }
        }
        if (number.matches(raw)) return surahs.filter { it.id == raw.toInt() }
        val value = label(raw)
        if (value.isEmpty() || value.any(Char::isDigit)) return emptyList()
        return surahs.filter {
            label(it.nameRu).contains(value) || label(it.nameLatin).contains(value) || label(it.nameArabic).contains(value)
        }
    }

    /** Reject overlong input rather than silently redirecting e.g. 2550 to 255. */
    fun positive(raw: String, ceiling: Int): Int? = digits(raw).takeIf(number::matches)
        ?.toInt()?.takeIf { it in 1..ceiling }
}
