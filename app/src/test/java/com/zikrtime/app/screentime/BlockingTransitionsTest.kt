package com.zikrtime.app.screentime

import com.zikrtime.app.prayer.Prayer
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import org.junit.Assert.*
import org.junit.Test

class BlockingTransitionsTest {
    private val t = Instant.parse("2026-12-19T23:59:30Z")
    private val day = LocalDate.of(2026, 12, 19)
    private val prayer = PrayerStart(day, Prayer.ISHA, t)
    private val limit = BlockReason.LimitReached(30, 30)
    private fun decide(now: Instant = t, starts: List<PrayerStart> = emptyList(),
                       allowed: Int = 30, test: Instant? = null, used: Long? = 1_800_000L) =
        BlockPolicy.decide(now, starts, true, 5, used, allowed, test?.toEpochMilli() ?: 0L)

    @Test fun testPauseCannotBecomePrayerOrContinueAfterClockRollback() {
        val deadline = t.plusSeconds(60)
        val demo = BlockReason.TestPause(deadline)
        assertEquals(limit, decide(t.minusMillis(1), test = deadline))
        assertEquals(demo, decide(test = deadline))
        assertEquals(demo, decide(deadline.minusMillis(1), test = deadline))
        assertEquals(limit, decide(deadline, test = deadline))
        assertEquals(limit, decide(test = null))
        assertEquals(BlockReason.None, decide(deadline, allowed = 40, test = deadline))
    }

    @Test fun actualPrayerOutranksTestAndBonusAndRestoresUnderlyingLimit() {
        val deadline = t.plusSeconds(60)
        val actual = BlockReason.PrayerTime(Prayer.ISHA, day, t.plusSeconds(300))
        assertEquals(limit, decide(t.minusSeconds(1), listOf(prayer)))
        assertEquals(actual, decide(t, listOf(prayer), test = deadline))
        assertEquals(actual, decide(t.plusSeconds(1), listOf(prayer), allowed = 40))
        assertEquals(actual, decide(t.plusSeconds(299), listOf(prayer)))
        assertEquals(limit, decide(t.plusSeconds(300), listOf(prayer)))
        assertEquals(BlockReason.None, decide(t.plusSeconds(300), listOf(prayer), allowed = 40))
        assertEquals(limit, decide(t.plusSeconds(1), emptyList()))
        assertEquals(BlockReason.None, decide(t.plusSeconds(1), emptyList(), allowed = 40))
        assertEquals(BlockReason.None, decide(starts = listOf(prayer.copy(prayer = Prayer.SUNRISE)), used = 0))
    }

    @Test fun shiftedMidnightDoesNotLoseALongOpenVisit() {
        for (zone in listOf("Europe/Moscow", "America/New_York", "Asia/Almaty", "Pacific/Kiritimati")) {
            for (day in listOf(LocalDate.of(2026,3,8), LocalDate.of(2026,11,1), LocalDate.of(2027,1,1))) {
                val midnight = day.atStartOfDay(ZoneId.of(zone)).toInstant().toEpochMilli()
                val start = UsageMath.dayStart(midnight+61_000L, ZoneId.of(zone))
                val opened = midnight - 225*60_000L
                val event = UsageEventLite("fixture", "A", true, opened)
                assertEquals(midnight, start)
                assertTrue(event.timestamp >= UsageMath.queryStart(start))
                val usage = UsageMath.measure(listOf(event), start, midnight+61_000L)
                assertEquals(61_000L, usage.used)
                assertEquals(opened, usage.open["fixture"])
            }
        }
    }

    @Test fun multiWindowScreenLockAndUnselectedTimeAreNotCountedTwice() {
        val events = listOf(
            UsageEventLite("a","A",true,1_000),
            UsageEventLite("b","B",true,2_000),
            UsageEventLite("a","A",false,2_500),
            UsageEventLite("","",false,3_000,screenOn=false),
            UsageEventLite("","",false,3_500,unlocked=false),
            UsageEventLite("","",false,6_000,screenOn=true),
            UsageEventLite("","",false,7_000,unlocked=true),
            UsageEventLite("","",false,9_000,reset=true),
            UsageEventLite("a","C",true,12_000),
            UsageEventLite("b","D",true,14_000),
        )
        val result = UsageMath.measure(events.reversed(),0,13_000)
        assertEquals(5_000L, result.used)
        assertEquals(mapOf("a" to 12_000L), result.open)
    }

    @Test fun sharedThresholdAndAllowanceExactlyAtBoundaries() {
        for (base in 10..180 step 5) for (bonus in 0..60 step 10) {
            val allowance = base + bonus
            val threshold = allowance * 60_000L
            val expected = BlockReason.LimitReached(allowance, allowance)
            assertEquals(BlockReason.None, decide(allowed = allowance, used = threshold - 1))
            assertEquals(expected, decide(allowed = allowance, used = threshold))
            assertEquals(expected, decide(allowed = allowance, used = threshold + 1))
            assertEquals(BlockReason.None, decide(allowed = allowance, used = null))
        }
    }
}
