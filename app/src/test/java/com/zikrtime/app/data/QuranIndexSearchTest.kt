package com.zikrtime.app.data

import java.io.File
import org.junit.Assert.*
import org.junit.Test

class QuranIndexSearchTest {
    private val book by lazy {
        QuranContent.read { name ->
            listOf(File("src/main/assets/quran/$name"), File("app/src/main/assets/quran/$name"))
                .first { it.isFile }.readBytes()
        }
    }

    @Test fun allChaptersAndEdgeReferencesOpenExactRecords() {
        for (s in book.surahs) {
            for (query in listOf(s.nameRu, s.nameArabic, s.nameLatin, s.id.toString())) {
                assertTrue("$query -> ${s.id}", s in QuranIndexSearch.filter(book.surahs, query))
            }
            for (n in listOf(1, s.ayahCount)) {
                val query = "${s.id}:$n"
                assertEquals(listOf(s), QuranIndexSearch.filter(book.surahs, query))
                assertEquals(n, QuranIndexSearch.verse(query))
            }
            assertTrue(QuranIndexSearch.filter(book.surahs, "${s.id}:${s.ayahCount + 1}").isEmpty())
        }
    }

    @Test fun flexibleNavigationDoesNotChangeTheSourceText() {
        val frozen = book.surahs.map { it.copy() }
        fun match(query: String, id: Int) = assertEquals(listOf(id), QuranIndexSearch.filter(book.surahs, query).map { it.id })
        match("Ясин", 36)
        match("я-син", 36)
        match("АЛЬ ФАТИХА", 1)
        match("ٱلْفَاتِحَة", 1)
        match("００２", 2)
        match(" ٢ : ٢٥٥ ", 2)
        assertEquals(255, QuranIndexSearch.verse("۲/۲۵۵"))
        for (q in listOf("0","2:","2:0","2:2550","-3","1.5","9:000","115","115:1","  /  ")) {
            assertTrue(q, QuranIndexSearch.filter(book.surahs, q).isEmpty())
        }
        assertEquals(frozen,book.surahs)
    }

    @Test fun invalidInputNeverOpensATruncatedReferenceOrStartsATimer() {
        for (bad in listOf("", " ", "-1", "0", "181", "2550", "1200", "12.5", "1:2", "+2", "0".repeat(1000))) {
            assertNull(bad, QuranIndexSearch.positive(bad, 180))
        }
        assertEquals(180, QuranIndexSearch.positive(" ١٨٠ ", 180))
        assertEquals(286, QuranIndexSearch.positive("286", 286))
    }

    @Test fun noteCounterNeverSplitsTheFinalEmoji() {
        val prefix = "A".repeat(1999)
        assertEquals(prefix, QuranProgress.limitNote(prefix+"📖"))
        assertEquals(2000, QuranProgress.limitNote(prefix.drop(1)+"📖").length)
    }
}
