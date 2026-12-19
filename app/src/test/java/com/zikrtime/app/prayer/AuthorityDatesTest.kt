package com.zikrtime.app.prayer

import java.time.LocalDate
import java.time.YearMonth
import org.junit.Assert.*
import org.junit.Test

class AuthorityDatesTest {
    @Test fun noSilentExtensionOfDatedFiles() {
        val today = LocalDate.of(2026, 12, 19)
        for (city in listOf("london", "moscow", "kazan")) {
            val main = requireNotNull(RegionalFeeds.source(city, today))
            val second = requireNotNull(RegionalFeeds.alternative(city, today))
            assertFalse(main.alternate)
            assertTrue(second.alternate)
            assertNotEquals(main.name, second.name)
            assertEquals(main.zone, second.zone)
        }
        assertNull(RegionalFeeds.alternative("moscow", today.plusYears(1)))
        assertNull(RegionalFeeds.alternative("kazan", today.plusYears(1)))
        assertNotNull(RegionalFeeds.alternative("london", today.plusYears(1)))
        assertNull(RegionalFeeds.source("london", today.plusYears(2)))
        assertNotNull(RegionalFeeds.source("saratov", today))
        assertNull(RegionalFeeds.source("saratov", today.plusMonths(1)))
        assertNotNull(RegionalFeeds.source("ankara", LocalDate.of(2027, 1, 18)))
        assertNull(RegionalFeeds.source("ankara", LocalDate.of(2027, 1, 19)))
    }

    @Test fun ummAlQuraTableExpiresAtYearEnd() {
        for (city in listOf("mecca", "medina")) {
            val end = LocalDate.of(2026, 12, 31)
            val source = requireNotNull(RegionalFeeds.source(city, end))
            assertEquals("Asia/Riyadh", source.zone.id)
            assertFalse(RegionalFeeds.allowRemote(city, YearMonth.from(end)))
            assertNull(RegionalFeeds.source(city, end.plusDays(1)))
        }
    }

    @Test fun kazanUsesDatedWorkbookIn2027NotTheOldCsvField() {
        val day = LocalDate.of(2027, 1, 1)
        assertTrue(RegionalFeeds.allowRemote("kazan", YearMonth.of(2026, 12)))
        assertFalse(RegionalFeeds.allowRemote("kazan", YearMonth.from(day)))
        val source = requireNotNull(RegionalFeeds.source("kazan", day))
        assertTrue(source.url.endsWith(".xlsx"))
        assertTrue(RegionalFeeds.download(source, YearMonth.from(day)).isEmpty())
    }

    @Test fun onlyConfirmedRegionsGetNewDefaults() {
        assertTrue(RegionalFeeds.hanafiDefault("ufa", "russia"))
        assertTrue(RegionalFeeds.hanafiDefault("almaty", "kazakhstan"))
        assertTrue(RegionalFeeds.hanafiDefault("tashkent", "uzbekistan"))
        assertFalse(RegionalFeeds.hanafiDefault("grozny", "russia"))
        assertFalse(RegionalFeeds.hanafiDefault(null, null))
    }
}
