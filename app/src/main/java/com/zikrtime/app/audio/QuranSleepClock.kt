package com.zikrtime.app.audio

/** Relative to elapsed time, independent of changes to the city, date or system time. */
internal object QuranSleepClock {
    val minutes = listOf(1, 5, 15, 30, 60)

    fun deadline(now: Long, minutes: Int): Long? {
        if (minutes !in this.minutes || now < 0L) return null
        val delay = minutes * 60_000L
        return if (now > Long.MAX_VALUE - delay) null else now + delay
    }

    fun remaining(deadline: Long?, now: Long): Long =
        if (deadline == null || deadline <= now || now < 0L) 0L else deadline - now
}
