package com.zikrtime.app.data

import com.zikrtime.app.prayer.AsrMadhab
import com.zikrtime.app.prayer.CalcMethod
import org.junit.Assert.*
import org.junit.Test

class CityPrayerPreferencesTest {
    private val first = City("grozny", "Грозный", 43.317, 45.694)
    private val second = City("moscow", "Москва", 55.7558, 37.6173)
    private val p = CityPrayerPreferences

    @Test fun noCrossCityCarryOverOrReimport() {
        for (method in CalcMethod.entries) for (school in AsrMadhab.entries) {
            val legacy = mapOf("method" to method.name, "madhab" to school.name)
            val added = p.migrate(legacy, first)
            assertEquals(method.name, added[p.key(first, "method")])
            assertEquals(school.name, added[p.key(first.copy(name = "Grozny"), "madhab")])
            assertEquals("false", added[p.key(first, p.REGIONAL)])
            assertNull(added[p.key(second, p.REGIONAL)])
            assertTrue(p.migrate(legacy + added, second).isEmpty())
        }
    }

    @Test fun localDefaultExplicitPriorityAndRecovery() {
        for (old in listOf(emptyMap(), mapOf("method" to "removed", "madhab" to "bad"))) {
            assertEquals(setOf(p.MIGRATED), p.migrate(old, first).keys)
        }
        for (flag in listOf(true, false)) {
            val old = mapOf("method" to "MWL", p.REGIONAL to flag.toString())
            assertEquals(flag.toString(), p.migrate(old, first)[p.key(first, p.REGIONAL)])
        }
        val target = p.key(first, "method")
        assertFalse(p.migrate(mapOf("method" to "MWL", target to "ISNA"), first).containsKey(target))
    }

    @Test fun unnamedCoordinatesHaveDistinctKeys() {
        val a = first.copy(id = null, name = "GPS")
        val b = a.copy(longitude = 44.12)
        assertNotEquals(p.key(a, "method"), p.key(b, "method"))
        assertNotEquals(p.key(a, "method"), p.key(first, "method"))
    }
}
