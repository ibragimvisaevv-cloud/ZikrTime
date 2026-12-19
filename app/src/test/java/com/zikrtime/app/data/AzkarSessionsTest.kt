package com.zikrtime.app.data

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.time.LocalDate

class AzkarSessionsTest {
    private var data: String? = null
    private var today = LocalDate.of(2026, 12, 19)
    private val credits = mutableListOf<String>()
    private fun sessions() = AzkarSessions({ data }, { data = it }, { credits += it }, { today })
    private val morning = "morning"
    private val evening = "evening"

    @Test fun skippedCardsDoNotRecordAReading() {
        for (period in listOf(morning, evening)) {
            val store = sessions()
            store.start(period)
            store.move(period, store.reading(period), Int.MAX_VALUE)
            val last = store.reading(period)
            assertEquals(8, last.index)
            assertEquals(0, last.marked)
            assertEquals(0, last.missing)
            assertFalse(store.finish(period, last))
            assertTrue(credits.isEmpty())
            store.move(period, last, last.missing!!)
            assertEquals(0, sessions().reading(period).index)
        }
    }

    @Test fun allCardsWithRapidTapsAndProcessRestartOnlyCreditOneCompleteReading() {
        for (period in listOf(morning, evening)) {
            val store = sessions()
            store.start(period)
            val first = store.reading(period)
            val items = AzkarContent.items(period)
            var accepted = 0
            items.forEachIndexed { index, item ->
                val current = sessions().reading(period)
                assertEquals(index, current.index)
                assertEquals(index, current.marked)
                assertEquals(index, current.missing)
                assertFalse(store.finish(period, current))
                repeat(item.repetitions) { n ->
                    assertEquals(n + 1, store.increment(period, current))
                    accepted++
                    val restored = sessions().reading(period)
                    assertEquals(n + 1, restored.count)
                    if (index < items.lastIndex || n + 1 < item.repetitions)
                        assertFalse(store.finish(period, restored))
                }
                repeat(5) { assertNull(store.increment(period, current)) }
                assertEquals(index + 1, sessions().reading(period).marked)
                store.move(period, current, index + 1)
            }
            assertEquals(118, accepted)
            val last = store.reading(period)
            assertNull(last.missing)
            assertTrue(store.finish(period, last))
            assertFalse(store.finish(period, last))
            assertNull(store.increment(period, last))
            assertNull(store.pendingPeriod)
            store.start(period)
            val fresh = store.reading(period)
            assertNotEquals(first.id, fresh.id)
            assertEquals(0, fresh.marked)
            assertNull(store.increment(period, first))
            assertFalse(store.finish(period, last))
            // Do not leave a pending period for the next iteration.
            data = null
        }
        assertEquals(2, credits.distinct().size)
        assertEquals(2, credits.size)
    }

    @Test fun lateActionsMustNotApplyToAnotherCardOrAnotherPeriod() {
        val store = sessions()
        store.start(morning)
        val first = store.reading(morning)
        store.move(morning, first, 2)
        assertNull(store.increment(morning, first))
        store.move(morning, first, 4)
        val third = store.reading(morning)
        assertEquals(2, third.index)
        store.increment(morning, third)
        store.start(evening)
        assertNull(store.increment(morning, third))
        assertEquals(evening, store.pendingPeriod)
        store.move(evening, store.reading(evening), 2)
        assertEquals(0, store.reading(evening).count)
        store.start(morning)
        assertEquals(1, store.reading(morning).count)
        assertEquals(morning, sessions().pendingPeriod)
        store.move(morning, third, -1)
        assertEquals(0, store.reading(morning).index)
    }

    @Test fun dateChangeRequiresChoiceAndResetOnlyTouchesSelectedPeriod() {
        val store = sessions()
        store.start(evening)
        val before = store.reading(evening)
        store.increment(evening, before)
        store.start(morning)
        val first = store.reading(morning)
        store.increment(morning, first)
        today = today.plusDays(1)
        store.move(morning, first, 4)
        assertNull(store.increment(morning, first))
        assertEquals(0, store.reading(morning).index)
        assertTrue(store.reading(morning).fromAnotherDay)
        store.start(morning)
        store.chooseDay(morning, store.reading(morning), restart = false)
        val resumed = store.reading(morning)
        assertFalse(resumed.fromAnotherDay)
        assertEquals(1, resumed.count)
        assertEquals(first.id, resumed.id)
        today = today.minusDays(2)
        store.chooseDay(morning, store.reading(morning), restart = true)
        val restart = store.reading(morning)
        assertNotEquals(first.id, restart.id)
        assertEquals(0, restart.count)
        assertEquals(before.id, store.reading(evening).id)
        assertEquals(1, store.reading(evening).count)
        assertTrue(credits.isEmpty())
    }

    @Test fun migrateUndatedV2WithoutLosingCountsAndClampCorruption() {
        val store = sessions()
        data = """{"unknown":17,"last":"morning","morning":{"complete":false,"index":-7,"counts":{"morning_kingdom":-1,"subhanallah_100":2147483647,"other":2}}}"""
        store.start(morning)
        val current = store.reading(morning)
        assertTrue(current.id.isNotBlank())
        assertFalse(current.fromAnotherDay)
        assertEquals(0, current.index)
        assertEquals(0, current.count)
        assertEquals(1, store.increment(morning, current))
        store.move(morning, current, 7)
        assertEquals(100, store.reading(morning).count)
        assertNull(store.increment(morning, store.reading(morning)))
        val root = JSONObject(data!!)
        assertEquals(17, root.getInt("unknown"))
        assertEquals(2, root.getJSONObject(morning).getJSONObject("counts").getInt("other"))
        data = "{"
        store.start(morning)
        assertEquals(0, store.reading(morning).marked)
        assertTrue(credits.isEmpty())
    }

    @Test fun allEightLanguagesHaveLocalTitlesAndExplanationsForAllTwelveIds() {
        val entries = (AzkarContent.items(morning) + AzkarContent.items(evening)).distinctBy { it.id }
        assertEquals(12, entries.size)
        for (language in listOf("ru", "en", "tg", "uz", "kk", "ky", "tr", "az")) {
            for (entry in entries) {
                val text = entry.wording(language)
                assertTrue(text.title.isNotBlank() && text.meaning.length > 30)
                if (language != "en") {
                    assertNotEquals(entry.titleEn, text.title)
                    assertNotEquals(entry.meaningEn, text.meaning)
                }
                if (entry.id in listOf("ikhlas", "falaq", "nas")) assertEquals(2, text.meaning.lines().size)
                assertEquals(entry.wording("en"), entry.wording("invalid"))
            }
        }
    }
}
