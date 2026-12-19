package com.zikrtime.app.prayer

import org.junit.Assert.*
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.EOFException
import java.io.IOException
import java.time.LocalDate
import java.time.LocalTime

class PrayerByteRangesTest {
    @Test fun exactByteSelectionMatchesFullRead() {
        for (sep in listOf("\n", "\r\n")) {
            val a = "ufa\t2026-01-15\t06:03\t07:23\t12:30\t14:23\t16:26\t17:55$sep"
            val b = a.replace("ufa", "grozny")
            val all = (a + b).toByteArray()
            val index = RegionalTimes.rangeIndex(sequenceOf(
                "regional.tsv\tufa\t0\t${a.length}\t${all.size}",
                "regional.tsv\tgrozny\t${a.length}\t${all.size}\t${all.size}"
            )).getValue("regional.tsv")
            val range = index.getValue("grozny")
            val only = String(range.read(ByteArrayInputStream(all)))
            assertEquals(b, only)
            fun load(src: String) = mutableMapOf<LocalDate, List<LocalTime>>().also {
                RegionalTimes.readRows("grozny", "regional.tsv", src.lineSequence(), it, mutableSetOf())
            }
            assertEquals(1, load(only).size)
            assertEquals(load(a + b), load(only))
            assertThrows(IOException::class.java) { range.read(ByteArrayInputStream(all, 1, all.size - 1)) }
            assertThrows(EOFException::class.java) {
                range.read(object : ByteArrayInputStream(all) { override fun skip(n: Long) = 0L })
            }
        }
    }

    @Test fun overlapsHolesDoubleKeysAndInvalidLengthsFailClosed() {
        for (bad in listOf(
            "b\t4\t10\t10", "b\t6\t10\t10", "a\t5\t10\t10", "b\t5\t12\t10",
            "b\t5\t9\t10", "b\t-1\t10\t10", "b\t5\t10\t11", "b\t5\t5\t10"
        )) {
            assertThrows(IllegalArgumentException::class.java) {
                RegionalTimes.rangeIndex(sequenceOf("a.tsv\ta\t0\t5\t10", "a.tsv\t$bad"))
            }
        }
    }
}
