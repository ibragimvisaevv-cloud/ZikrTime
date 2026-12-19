package com.zikrtime.app.ui

import org.junit.Assert.*
import org.junit.Test

class MapLocationResultTest {
    private val now = 900_000_000_000L

    @Test fun expiredNonNullLocationAndTimeoutAlwaysTerminateOnce() {
        for (old in listOf(null, 1L, now + 1L, now - 121_000_000_000L)) {
            val out = mutableListOf<Long?>()
            val request = MapLocationResult(old, { usableMapLocation(now, it, 15f, 43.3, 45.7) }) { out += it }
            request.finish(null)
            request.finish(now)
            assertTrue(request.completed)
            assertEquals(listOf<Long?>(null), out)
        }
    }

    @Test fun invalidateOldFixOnPermissionRevocationOrExpiryDuringWait() {
        for (revoke in listOf(false, true)) {
            val out = mutableListOf<Long?>()
            var allowed = true
            var time = now
            val request = MapLocationResult(now - 110_000_000_000L, { allowed && usableMapLocation(time, it, 35f, 43.3, 45.7) }) { out += it }
            if (revoke) allowed = false else time += 25_000_000_000L
            request.finish(null)
            assertEquals(listOf<Long?>(null), out)
        }
    }

    @Test fun latestGoodFixWinsAndLateCallbacksCannotMoveMapAgain() {
        for (current in listOf(now, null, now + 1)) {
            val out = mutableListOf<Long?>()
            val request = MapLocationResult(now - 1, { usableMapLocation(now, it, 50f, 43.3, 45.7) }) { out += it }
            request.finish(current)
            request.finish(null)
            assertEquals(listOf(if (current == now) now else now - 1L), out)
        }
    }

    @Test fun acceptsFreshBoundariesOnlyAndRejectsBadCoordinates() {
        assertTrue(usableMapLocation(now, now - 120_000_000_000L, 1_000f, -90.0, 180.0))
        assertTrue(usableMapLocation(now, now, null, 0.0, 0.0))
        assertFalse(usableMapLocation(now, now, 1_001f, 0.0, 0.0))
        assertFalse(usableMapLocation(now, now, Float.NaN, 0.0, 0.0))
        assertFalse(usableMapLocation(now, now, 20f, Double.NaN, 0.0))
        assertFalse(usableMapLocation(now, now, 20f, 0.0, -181.0))
    }
}
