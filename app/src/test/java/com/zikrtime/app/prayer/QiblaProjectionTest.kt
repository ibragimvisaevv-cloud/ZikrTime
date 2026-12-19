package com.zikrtime.app.prayer

import org.junit.Assert.*
import org.junit.Test

class QiblaProjectionTest {
    @Test fun horizontalPhoneHasNoForwardBearing() {
        assertNull(forwardDirection(floatArrayOf(1f,0f,0f, 0f,1f,0f, 0f,0f,1f), 0f).bearing)
    }

    @Test fun uprightPhoneFacesNorth() {
        val value = forwardDirection(floatArrayOf(1f,0f,0f, 0f,0f,-1f, 0f,1f,0f), 7f)
        assertEquals(7f, value.bearing!!, 0.001f)
        assertEquals(0f, value.elevation, 0.001f)
    }

    @Test fun turnCanCrossNorthAndMultipleFullRotations() {
        assertEquals(2f, qiblaAngleDifference(1f, 359f), 0.001f)
        assertEquals(2f, qiblaAngleDifference(1f, 1079f), 0.001f)
        assertEquals(-2f, qiblaAngleDifference(359f, -719f), 0.001f)
    }

    @Test fun forwardBearingSurvivesPortraitToLandscapeRoll() {
        val portrait = floatArrayOf(1f,0f,0f, 0f,0f,-1f, 0f,1f,0f)
        val landscape = floatArrayOf(0f,-1f,0f, 0f,0f,-1f, 1f,0f,0f)
        assertEquals(forwardDirection(portrait, 7f), forwardDirection(landscape, 7f))
        val east = floatArrayOf(0f,0f,-1f, -1f,0f,0f, 0f,1f,0f)
        assertEquals(90f, forwardDirection(east, 0f).bearing!!, 0.001f)
    }
    @Test fun verticalTopOrFaceDownDoesNotPresentAFalseNorth() {
        assertNull(screenTopBearing(floatArrayOf(1f,0f,0f, 0f,0f,-1f, 0f,1f,0f), 5f))
        assertNull(screenTopBearing(floatArrayOf(1f,0f,0f, 0f,-1f,0f, 0f,0f,-1f), 5f))
        assertNull(screenTopBearing(floatArrayOf(1f,Float.NaN,0f, 0f,1f,0f, 0f,0f,1f), 5f))
        assertEquals(355f, screenTopBearing(floatArrayOf(1f,0f,0f, 0f,1f,0f, 0f,0f,1f), -5f)!!, 0.001f)
        assertEquals(95f, screenTopBearing(floatArrayOf(0f,1f,0f, -1f,0f,0f, 0f,0f,1f), 5f)!!, 0.001f)
    }

    @Test fun lowConfidenceEstimateOverridesHighSensorStatus() {
        for (status in -1..1) assertTrue(uncertainHeading(status, 0.01f))
        assertTrue(uncertainHeading(3, 0.25f))
        assertTrue(uncertainHeading(3, Float.NaN))
        assertFalse(uncertainHeading(3, null))
        assertFalse(uncertainHeading(2, -1f))
        assertFalse(uncertainHeading(3, 0.05f))
    }

    @Test fun northTransitionUsesShortestArcEvenAfterRestart() {
        assertEquals(-1f, smoothHeading(null, 359f)!!, 0.001f)
        assertEquals(359.5f, smoothHeading(359f, 1f)!!, 0.001f)
        assertEquals(0.5f, smoothHeading(1f, 359f)!!, 0.001f)
        assertNull(smoothHeading(123f, null))
        var previous = 0f
        for (i in 1..36_000) {
            val current = smoothHeading(previous, i % 360f)!!
            assertTrue(current - previous in 0f..1.001f)
            previous = current
        }
    }
}
