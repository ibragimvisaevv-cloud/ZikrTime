package com.zikrtime.app.data

import java.time.Duration
import java.time.LocalDate
import java.time.ZonedDateTime

internal data class FastingWindow(val date: LocalDate, val dawn: ZonedDateTime, val sunset: ZonedDateTime) {
    fun contains(now: ZonedDateTime) = !now.isBefore(dawn) && now.isBefore(sunset)
    fun next(now: ZonedDateTime): ZonedDateTime? = when {
        now.isBefore(dawn) -> dawn
        now.isBefore(sunset) -> sunset
        else -> null
    }

    companion object {
        /** A prayer row can begin the previous evening or end after midnight. */
        fun select(now: ZonedDateTime, windows: List<FastingWindow>): FastingWindow {
            require(windows.isNotEmpty())
            return windows.firstOrNull { it.contains(now) }
                ?: windows.filter { it.dawn.isAfter(now) }.minByOrNull { it.dawn.toInstant() }
                ?: windows.maxBy { it.sunset.toInstant() }
        }

        fun minutes(now: ZonedDateTime, until: ZonedDateTime): Long {
            val d = Duration.between(now, until)
            if (d.isNegative || d.isZero) return 0
            return d.seconds / 60 + if (d.seconds % 60 != 0L || d.nano > 0) 1 else 0
        }
    }
}
