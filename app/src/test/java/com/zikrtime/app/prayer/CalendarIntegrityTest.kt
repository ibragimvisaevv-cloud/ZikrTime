package com.zikrtime.app.prayer

import com.zikrtime.app.data.City
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.time.LocalDate
import java.time.LocalTime
import java.time.YearMonth
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

class CalendarIntegrityTest {
    private val city = City("grozny", "Грозный", 43.3178, 45.6949)
    private val moscow = ZoneId.of("Europe/Moscow")
    private val leap = YearMonth.of(2028, 2)
    private val clock = "06:03,07:23,12:30,14:23,16:26,17:55"

    @Test fun chechenEditionIsScopedByTerritoryAndYear() {
        val date = LocalDate.of(2026, 5, 1)
        for (cityId in listOf("grozny", "gudermes")) {
            assertTrue(RegionalFeeds.republicCalendar(cityId, date))
            assertTrue(RegionalFeeds.source(cityId, date)!!.url.endsWith("#page=4"))
            assertFalse(RegionalFeeds.republicCalendar(cityId, date.plusYears(1)))
        }
        assertFalse(RegionalFeeds.republicCalendar("magas", date))
        assertNull(RegionalFeeds.source("gudermes", date.plusYears(1)))
        assertFalse(RegionalFeeds.allowRemote("gudermes", YearMonth.from(date)))
        val file = java.io.File("src/main/assets/prayer/regional.tsv")
        val times = file.useLines { it.filter { line -> line.startsWith("grozny\t") }.toList() }
        assertEquals(365, times.size)
        assertTrue(times.contains("grozny\t2026-05-01\t03:23\t04:46\t12:30\t16:02\t19:02\t20:35"))
        val gudermes = java.io.File("src/main/assets/prayer/published-2026.tsv")
        assertEquals(times.map { it.replaceFirst("grozny", "gudermes") }, gudermes.readLines().filter { it.startsWith("gudermes\t") })
    }

    @Test fun brokenOrIncompleteMonthsCannotReplaceVerifiedCalendar() {
        val raw = (1..29).joinToString("\n") { "${leap.atDay(it)},$clock" }
        val good = RegionalTimes.decodeMonth(raw, leap)
        assertTrue(RegionalTimes.complete(leap, good))
        for (invalid in listOf(
            "", raw.substringBefore("\n"), raw.substringBeforeLast("\n"),
            raw.replace("02-29", "02-28"), raw.replace("02-29", "03-01"), raw.replace("02-29", "02-30"),
            raw.replaceFirst("12:30", "15:31"), raw.replaceFirst("12:30", "12:30:55"), "malformed\n$raw",
        )) {
            assertFalse(RegionalTimes.complete(leap, RegionalTimes.decodeMonth(invalid, leap)))
        }
        val collision = "01:40,04:20,12:30,17:45,23:10,01:40".split(",").map(LocalTime::parse)
        assertTrue(RegionalTimes.valid(collision))
        assertFalse(RegionalTimes.complete(leap, good.mapValues { collision }))
        assertTrue(OnlineTimes.fresh(1_000L, 86_400_999L))
        assertFalse(OnlineTimes.fresh(1_000L, 86_401_000L))
        assertFalse(OnlineTimes.fresh(1_001L, 1_000L))
        assertFalse(OnlineTimes.fresh(0L, 1_000L))
    }

    @Test fun mismatchedFilesCitiesInvalidLinesAndConflictsDoNotShadowTheValidRow() {
        val rows = mutableMapOf<LocalDate, List<LocalTime>>()
        val conflicts = mutableSetOf<LocalDate>()
        val valid = "grozny\t2028-02-29\t" + clock.replace(',', '\t')
        RegionalTimes.readRows("grozny", "published-2027.tsv", sequenceOf(valid), rows, conflicts)
        assertTrue(rows.isEmpty())
        RegionalTimes.readRows("grozny", "regional-2028.tsv", sequenceOf(
            valid.replace("grozny", "gudermes"), valid.replace("02-29", "02-30"),
            valid.replace("06:03", "bad"), valid.replace("2028", "2024"), valid
        ), rows, conflicts)
        assertEquals(setOf(leap.atEndOfMonth()), rows.keys)
        assertEquals(LocalTime.of(12, 30), rows.getValue(leap.atEndOfMonth())[2])
        RegionalTimes.readRows("grozny", "regional.tsv", sequenceOf(valid.replace("12:30", "12:29"), valid), rows, conflicts)
        assertTrue(rows.isEmpty())
        assertEquals(setOf(leap.atEndOfMonth()), conflicts)
    }

    @Test fun expiredSourceLinkIsNotPresentedAsAnAvailableTable() {
        val end = LocalDate.of(2026, 12, 31)
        for (id in listOf("nizhny_novgorod", "makhachkala", "saint_petersburg")) {
            assertNotNull(RegionalFeeds.source(id, end))
            assertNull(RegionalFeeds.source(id, end.plusDays(1)))
        }
        assertNotNull(RegionalFeeds.source("saratov", LocalDate.of(2026, 11, 30)))
        assertNotNull(RegionalFeeds.source("saratov", end))
        assertNull(RegionalFeeds.source("saratov", end.plusDays(1)))
        assertNotNull(RegionalFeeds.source("grozny", end.plusDays(1)))
    }

    @Test fun moscowSourceHandlesNonBreakingSpacesButRejectsWrongCityAndBrokenMarkup() {
        val sample = "Время намазов на сегодня 10\u00A0Раджаб (Москва): Фаджр\u00A006:35 | Шурук&#160;08:51 " +
            "| Зухр\u202F12:32 | Аср&nbsp;13:44 | Магриб 16:02 | Иша 17:56"
        assertEquals(LocalTime.of(12, 32), DumrfLive.parse(sample)?.get(Prayer.DHUHR))
        assertNull(DumrfLive.parse(sample.replace("Москва", "Казань")))
        assertNull(DumrfLive.parse(sample.replace("сегодня", "вчера")))
        assertNull(DumrfLive.parse(sample.replace("13:44", "13:444")))
        assertNull(DumrfLive.parse(sample + " Иша 17:57"))
    }

    private fun response(): String {
        val data = JSONArray()
        val dateFormat = DateTimeFormatter.ofPattern("dd-MM-uuuu", Locale.ROOT)
        for (i in 1..leap.lengthOfMonth()) {
            val timings = JSONObject()
            listOf("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha")
                .zip(clock.split(',')).forEach { (key, value) -> timings.put(key, "$value (MSK)") }
            val meta = JSONObject().put("latitude", city.latitude).put("longitude", city.longitude)
                .put("method", JSONObject().put("id", 14)).put("school", "STANDARD").put("timezone", moscow.id)
            val date = JSONObject().put("gregorian", JSONObject().put("date", leap.atDay(i).format(dateFormat)))
            data.put(JSONObject().put("date", date).put("meta", meta).put("timings", timings))
        }
        return JSONObject().put("data", data).toString()
    }

    @Test fun aladhanRejectsPartialCorruptOrMismatchedDataAndRetainsScopedTimestamp() {
        val body = response()
        val stamp = 1_765_432_100_000L
        fun encode(raw: String) = OnlineTimes.encode(raw, city, leap, 14, 0, moscow, stamp)
        val good = encode(body)
        val decoded = OnlineTimes.decode(good, leap)
        assertEquals(29, decoded.size)
        assertEquals(stamp, decoded.getValue(leap.atEndOfMonth()).updatedAt)
        for (bad in listOf(
            "{}", body.replace("29-02-2028", "30-02-2028"), body.replace("29-02-2028", "28-02-2028"),
            body.replace("29-02-2028", "01-03-2028"), body.replaceFirst("06:03", "06:030"),
            body.replaceFirst("43.3178", "55.7558"), body.replaceFirst("STANDARD", "HANAFI"),
            body.replaceFirst("Europe/Moscow", "Asia/Tokyo"), body.replaceFirst("14:23", "10:00"),
        )) {
            assertTrue(runCatching { encode(bad) }.isFailure)
        }
        assertTrue(runCatching { OnlineTimes.decode(good, leap.plusMonths(1)) }.isFailure)
        assertTrue(runCatching { OnlineTimes.decode(good.replaceFirst("14:23", "10:00"), leap) }.isFailure)
    }
}
