package com.zikrtime.app.ui

/** Only monotonic device time can reliably age a fix through clock and zone changes. */
internal fun usableMapLocation(
    nowNanos: Long, fixNanos: Long, accuracyMeters: Float?, latitude: Double, longitude: Double,
): Boolean = fixNanos > 0L && nowNanos >= fixNanos && nowNanos - fixNanos <= 120_000_000_000L &&
    (accuracyMeters == null || accuracyMeters in 0f..1_000f) &&
    latitude in -90.0..90.0 && longitude in -180.0..180.0

/** Serialised on the main looper. A stale non-null fallback must not swallow a terminal null. */
internal class MapLocationResult<T : Any>(
    private val fallback: T?,
    private val usable: (T) -> Boolean,
    private val onResult: (T?) -> Unit,
) {
    var completed = false
        private set

    fun finish(current: T?) {
        if (completed) return
        completed = true
        onResult(current?.takeIf(usable) ?: fallback?.takeIf(usable))
    }
}
