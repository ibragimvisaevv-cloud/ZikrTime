package com.zikrtime.app.prayer

import java.time.LocalDate
import java.time.ZoneId
import org.junit.Assert.*
import org.junit.Test

class PublishedClockTest {
    @Test fun flagUnexpectedSolarEventsWithoutOverwritingPublishedTimes() {
        val day = LocalDate.of(2026, 12, 31)
        val zone = ZoneId.of("Asia/Yekaterinburg")
        val base = PrayerCalculator.calculate(day, 54.22, 55.03, CalcMethod.RUSSIA, AsrMadhab.STANDARD, zone)
        fun check(p: Prayer, minutes: Long) = PrayerSchedule.requiresLocalCheck(
            base.copy(times = base.times + (p to base[p].plusMinutes(minutes))), base)
        assertFalse(check(Prayer.DHUHR, 60))
        assertFalse(check(Prayer.ASR, 90))
        assertFalse(check(Prayer.SUNRISE, -3))
        assertTrue(check(Prayer.SUNRISE, 16))
        assertTrue(check(Prayer.MAGHRIB, -20))
        val old = base[Prayer.FAJR]
        val close = base.copy(times = base.times + (Prayer.FAJR to base[Prayer.SUNRISE].minusMinutes(2)))
        assertTrue(PrayerSchedule.requiresLocalCheck(close, base))
        assertEquals(old, base[Prayer.FAJR])
    }
}
