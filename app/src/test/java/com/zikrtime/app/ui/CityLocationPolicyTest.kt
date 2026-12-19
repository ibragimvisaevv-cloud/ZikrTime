package com.zikrtime.app.ui

import org.junit.Assert.*
import org.junit.Test

class CityLocationPolicyTest {
    @Test fun noGuessForSurroundingVillagesAmbiguousCenterOrCoarseFix() {
        val city = listOf("grozny", "gudermes")
        for (accuracy in listOf(null, 1_001f, -1f, Float.NaN)) {
            assertNull(uniqueCityCenter(city, accuracy) { 0.0 })
        }
        assertNull(uniqueCityCenter(city, 25f) { 50.0 })
        assertNull(uniqueCityCenter(city, 25f) { 10_400.0 })
        assertNull(uniqueCityCenter(city, 25f) { Double.NaN })
    }

    @Test fun includesHorizontalUncertaintyAndRequiresOneCenter() {
        val centers = listOf(980.0, 33000.0)
        assertEquals(980.0, uniqueCityCenter(centers, 20f) { it }!!, 0.0)
        assertNull(uniqueCityCenter(centers, 21f) { it })
        assertNull(uniqueCityCenter(emptyList<Double>(), 0f) { it })
    }

    @Test fun onlyRecentPlausibleFixesPass() {
        val now = 900_000_000_000L
        assertTrue(usableCityFix(now, now, 10_000f, 90.0, -180.0))
        assertTrue(usableCityFix(now, now - 120_000_000_000L, null, -90.0, 180.0))
        for (stamp in listOf(0L, -1L, now + 1, now - 120_000_000_001L)) {
            assertFalse(usableCityFix(now, stamp, 10f, 40.0, 40.0))
        }
        assertFalse(usableCityFix(now, now, 10_001f, 40.0, 40.0))
        assertFalse(usableCityFix(now, now, Float.NaN, 40.0, 40.0))
        assertFalse(usableCityFix(now, now, 10f, 40.0, Double.NaN))
        assertFalse(usableCityFix(now, now, 10f, -91.0, 40.0))
    }
}
