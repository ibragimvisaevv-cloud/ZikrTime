package com.zikrtime.app.ui

import com.zikrtime.app.data.City
import com.zikrtime.app.data.Cities
import org.junit.Assert.*
import org.junit.Test

class CoordinateZoneChoiceTest {
    private val catalog = listOf(
        Cities.Entry("grozny", "russia", 43.3178, 45.6949, mapOf("ru" to "Грозный")),
        Cities.Entry("gudermes", "russia", 43.35, 46.10, mapOf("ru" to "Гудермес"))
    )
    @Test fun coarseFixMayOfferButNeverSelectTheNearbyCity() {
        val fix = City(null, "GPS", 43.315315, 45.689564)
        val candidate = nearbyForConfirmation(fix, catalog)!!
        assertEquals("grozny", candidate.entry.id)
        assertTrue(candidate.canOfferCity)
        assertNull(fix.id)
        assertNull(nearbyForConfirmation(fix.copy(id = "grozny"), catalog))
    }
    @Test fun villageOnlyGetsAnOptionalZoneAndFarAwayFixesGetNoGuess() {
        val village = City(null, "GPS", 43.31, 45.84)
        assertFalse(nearbyForConfirmation(village, catalog)!!.canOfferCity)
        assertNull(nearbyForConfirmation(village.copy(latitude = 65.0), catalog))
        assertNull(nearbyForConfirmation(village.copy(latitude = Double.NaN), catalog))
        assertNull(nearbyForConfirmation(village, emptyList()))
        assertNull(nearbyForConfirmation(village, catalog + catalog))
    }
}
