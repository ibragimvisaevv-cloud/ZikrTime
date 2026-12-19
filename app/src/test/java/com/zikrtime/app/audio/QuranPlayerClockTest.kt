package com.zikrtime.app.audio

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class QuranPlayerClockTest {
    private val shown = QuranPlaybackState(
        connected = true, isPlaying = true, surahId = 1, ayah = 2,
        clipStartMs = 4_000L, clipEndMs = 14_000L, positionMs = 2_500L,
        speed = 1.25f, repeatCount = 3, repeatIteration = 2, positionWord = 3
    )

    @Test fun activeClipUsesServiceEvenWhenWordOrPositionDiffers() {
        assertTrue(shown.sameRunningClip(shown.copy(positionMs = 2_370L, positionWord = 2)))
        assertTrue(shown.copy(ayah = null, positionAyah = 2).sameRunningClip(
            shown.copy(ayah = null, positionAyah = 1)))
    }

    @Test fun unrelatedOrStaleSamplesDoNotReplaceUserState() {
        for (different in listOf(
            shown.copy(connected = false), shown.copy(isPlaying = false), shown.copy(surahId = null),
            shown.copy(surahId = 2), shown.copy(ayah = 1), shown.copy(ayah = null),
            shown.copy(reciterId = QuranReciter.DOSARI.id), shown.copy(clipStartMs = 0L),
            shown.copy(clipEndMs = 14_500L), shown.copy(speed = 1f), shown.copy(repeatIteration = 1)
        )) {
            assertFalse(shown.sameRunningClip(different))
            assertFalse(different.sameRunningClip(shown))
        }
        val empty = shown.copy(surahId = null, ayah = null)
        assertFalse(empty.sameRunningClip(empty))
    }
}
