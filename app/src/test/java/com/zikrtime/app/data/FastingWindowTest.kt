package com.zikrtime.app.data

import java.time.ZoneId
import java.time.ZonedDateTime
import org.junit.Assert.*
import org.junit.Test

class FastingWindowTest {
    private val dawn = ZonedDateTime.parse("2027-02-08T06:00:00+03:00")
    private val row = FastingWindow(dawn.toLocalDate(), dawn, dawn.withHour(18))

    @Test fun noOffByOneMinuteOrPhantomNextFast() {
        assertEquals(60L, FastingWindow.minutes(dawn.minusHours(1), dawn))
        assertEquals(1L, FastingWindow.minutes(dawn.minusNanos(1), dawn))
        assertEquals(0L, FastingWindow.minutes(dawn.plusSeconds(1), dawn))
        assertEquals(dawn, row.next(dawn.minusSeconds(1)))
        assertEquals(row.sunset, row.next(dawn))
        assertEquals(row.sunset, row.next(row.sunset.minusSeconds(1)))
        assertNull(row.next(row.sunset))
        assertNull(row.next(row.sunset.plusSeconds(1)))
    }

    @Test fun afterMidnightStillBelongsToThePreviousFast() {
        val yesterday = FastingWindow(row.date.minusDays(1), dawn.minusDays(1), dawn.withHour(0).withMinute(12))
        val now = dawn.withHour(0).withMinute(3).withZoneSameInstant(ZoneId.of("Asia/Tokyo"))
        assertEquals(yesterday, FastingWindow.select(now, listOf(yesterday, row)))
        assertEquals(row, FastingWindow.select(yesterday.sunset, listOf(yesterday, row)))
        assertEquals(9L, FastingWindow.minutes(now, yesterday.sunset))
    }

    @Test fun leapDayAndActualElapsedTimeOnClockChange() {
        val first = ZonedDateTime.parse("2028-03-26T00:30:00Z[Europe/London]")
        assertEquals(60L, FastingWindow.minutes(first, first.withHour(2)))
        assertEquals(29, first.minusDays(26).dayOfMonth)
    }
}
