package com.zikrtime.app.prayer

import org.junit.Assert.*
import org.junit.Test
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZoneOffset

class CalendarBoundaryTest {
    private val zone = ZoneId.of("Europe/Moscow")

    @Test fun yesterdayMaghribAndIshaCanBothStartTodayAndKeepTheirScheduleDate() {
        val today = LocalDate.of(2026, 5, 20)
        fun times(date: LocalDate) = PrayerCalculator.calculate(date, 68.96778, 33.09922,
            CalcMethod.RUSSIA, AsrMadhab.STANDARD, zone)
        val previous = times(today.minusDays(1))
        val starts = PrayerSchedule.startsAround(today, ::times)
        assertFalse(starts.any { it.prayer == Prayer.SUNRISE })
        assertEquals(starts.size, starts.distinctBy { it.date to it.prayer }.size)
        for (prayer in listOf(Prayer.MAGHRIB, Prayer.ISHA)) {
            val instant = previous[prayer]
            assertEquals(today, instant.toLocalDate())
            val start = starts.single { it.prayer == prayer && it.time == instant.toInstant() }
            assertEquals(previous.date, start.date)
            assertEquals(prayer to instant, PrayerSchedule.nextFrom(instant.minusSeconds(1), ::times))
            assertTrue(PrayerSchedule.nextFrom(instant, ::times).second.isAfter(instant))
            assertTrue(PrayerSchedule.nextFrom(instant.plusSeconds(1), ::times).second.isAfter(instant.plusSeconds(1)))
        }
    }

    @Test fun adjacentPolarNightsNeverOverlapForTheTwoRegressionCities() {
        for ((lat, lon) in listOf(68.96778 to 33.09922, 67.63869 to 53.00371)) {
            for (method in CalcMethod.entries) for (madhab in AsrMadhab.entries) {
                val start = LocalDate.of(2027, 5, 1)
                fun times(date: LocalDate) = PrayerCalculator.calculate(date, lat, lon, method, madhab, zone)
                var previous = times(start.minusDays(1))
                for (offset in 0L..100L) {
                    val day = times(start.plusDays(offset))
                    val why = "$lat $method $madhab ${day.date}"
                    assertTrue(why, Prayer.entries.zipWithNext().all { (a,b) -> day[a].isBefore(day[b]) })
                    assertTrue("$why ${previous[Prayer.ISHA]} >= ${day[Prayer.FAJR]}",
                        previous[Prayer.ISHA].isBefore(day[Prayer.FAJR]))
                    previous = day
                }
            }
        }
    }

    @Test fun yearEndLeapDayAndDstUseCityInstantsIncludingThePreviousNight() {
        val europe = ZoneId.of("Europe/Berlin")
        val wall = listOf("04:00", "06:00", "12:00", "16:00", "21:45", "00:20").map(LocalTime::parse)
        val row = OnlineTimes.Day(europe, Prayer.entries.zip(wall).toMap())
        fun times(date: LocalDate) = PrayerSchedule.fromOnline(date, row, europe)
        val dates = listOf(
            LocalDate.of(2027, 1, 1), LocalDate.of(2028, 2, 28), LocalDate.of(2028, 2, 29),
            LocalDate.of(2028, 3, 1), LocalDate.of(2026, 3, 29), LocalDate.of(2026, 10, 25),
        )
        for (date in dates) {
            val yesterday = times(date.minusDays(1))
            val today = times(date)
            assertEquals(date, yesterday[Prayer.ISHA].toLocalDate())
            assertEquals(date, today[Prayer.FAJR].toLocalDate())
            assertEquals(date.minusDays(1), yesterday[Prayer.ISHA].withZoneSameInstant(ZoneOffset.UTC).toLocalDate())
            val isha = yesterday[Prayer.ISHA]
            assertEquals(Prayer.ISHA to isha, PrayerSchedule.nextFrom(isha.minusSeconds(1), ::times))
            for (second in 0L..1L) {
                assertEquals(Prayer.FAJR to today[Prayer.FAJR], PrayerSchedule.nextFrom(isha.plusSeconds(second), ::times))
            }
            if (date.year == 2026) assertNotEquals(isha.offset, today[Prayer.FAJR].offset)
        }
    }
}
