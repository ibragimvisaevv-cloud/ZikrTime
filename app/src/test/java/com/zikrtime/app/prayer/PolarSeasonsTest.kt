package com.zikrtime.app.prayer

import java.time.LocalDate
import java.time.ZoneId
import org.junit.Assert.*
import org.junit.Test

class PolarSeasonsTest {
    @Test fun projectedTimesRemainOnTheCorrectSideOfMidnight() {
        // NOAA/Meeus independent check for a half-degree nearest-latitude policy.
        // These are estimates, not an observed sunrise at the actual location.
        fun check(date: String, lat: Double, lon: Double, zone: String, sunrise: String, maghrib: String) {
            val day = LocalDate.parse(date)
            val tz = ZoneId.of(zone)
            fun schedule(d: LocalDate) = PrayerCalculator.calculate(d, lat, lon, CalcMethod.RUSSIA, AsrMadhab.STANDARD, tz)
            val times = schedule(day)
            assertTrue(times.polarEstimate)
            assertEquals(sunrise, times[Prayer.SUNRISE].toLocalTime().toString())
            assertEquals(maghrib, times[Prayer.MAGHRIB].toLocalTime().toString())
            assertTrue(times[Prayer.ISHA].isBefore(schedule(day.plusDays(1))[Prayer.FAJR]))
            assertTrue(schedule(day.minusDays(1))[Prayer.ISHA].isBefore(times[Prayer.FAJR]))
        }
        check("2027-06-07", 68.96778, 33.09922, "Europe/Moscow", "01:36", "00:02")
        check("2027-06-30", 68.96778, 33.09922, "Europe/Moscow", "01:40", "23:59")
        check("2027-05-29", 67.63869, 53.00371, "Europe/Moscow", "00:16", "22:43")
        check("2027-06-12", 66.53373, 66.60955, "Asia/Yekaterinburg", "01:23", "23:46")
    }
}
