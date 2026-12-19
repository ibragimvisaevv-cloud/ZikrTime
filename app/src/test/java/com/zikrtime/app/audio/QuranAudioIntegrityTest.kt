package com.zikrtime.app.audio

import java.io.File
import java.nio.file.Files
import org.junit.Assert.*
import org.junit.Test

class QuranAudioIntegrityTest {
    private val sample = QuranAudioTrack(1, QuranReciter.ALAFASY.url(1), 3L,
        sha256 = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    @Test fun contiguousAudioCanBeVerifiedAndAChangedByteCannotPassAsAnOfflineCopy() {
        val dir = Files.createTempDirectory("quran-offline-check").toFile()
        val a = File(dir, "part-a")
        val b = File(dir, "part-b")
        try {
            a.writeText("a")
            b.writeText("bc")
            val parts = listOf(QuranOfflinePart(0, 1, a), QuranOfflinePart(1, 2, b))
            val stamp = assertNotNullStamp(parts)
            assertEquals(stamp, QuranOfflineIntegrity.verifiedStamp(sample, parts, stamp))
            assertNull(QuranOfflineIntegrity.verifiedStamp(sample, parts.reversed(), null))
            assertNull(QuranOfflineIntegrity.verifiedStamp(sample, parts.dropLast(1), null))
            assertNull(QuranOfflineIntegrity.verifiedStamp(sample.copy(sha256 = "0".repeat(64)), parts, stamp))
            val time = b.lastModified()
            b.writeText("bd")
            assertTrue(b.setLastModified(time + 5000))
            assertNull(QuranOfflineIntegrity.verifiedStamp(sample, parts, stamp))
            b.writeText("b")
            assertNull(QuranOfflineIntegrity.verifiedStamp(sample, parts, null))
            b.delete()
            assertNull(QuranOfflineIntegrity.verifiedStamp(sample, parts, stamp))
        } finally {
            a.delete()
            b.delete()
            dir.delete()
        }
    }

    private fun assertNotNullStamp(parts: List<QuranOfflinePart>) =
        requireNotNull(QuranOfflineIntegrity.verifiedStamp(sample, parts, null))

    @Test fun sleepClockUsesElapsedTimeAndExpiresOnlyAtDeadline() {
        assertNull(QuranSleepClock.deadline(0, 0))
        assertNull(QuranSleepClock.deadline(-1, 15))
        assertNull(QuranSleepClock.deadline(Long.MAX_VALUE, 60))
        assertEquals(0L,QuranSleepClock.remaining(null,100L))
        for (minutes in QuranSleepClock.minutes) {
            val end = requireNotNull(QuranSleepClock.deadline(66L, minutes))
            assertEquals(minutes * 60_000L, QuranSleepClock.remaining(end,66L))
            assertEquals(1L,QuranSleepClock.remaining(end,end-1))
            assertEquals(0L,QuranSleepClock.remaining(end,end))
            assertEquals(0L,QuranSleepClock.remaining(end,end+1))
        }
    }
}
