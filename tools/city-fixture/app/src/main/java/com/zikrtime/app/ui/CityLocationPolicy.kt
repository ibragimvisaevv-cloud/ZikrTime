package com.zikrtime.app.ui

/** Accept a coarse fix for city selection. Do not treat it as a particular city centre. */
internal fun usableCityFix(
    nowNanos: Long, fixNanos: Long, accuracyMeters: Float?, latitude: Double, longitude: Double,
): Boolean = fixNanos > 0L && nowNanos >= fixNanos && nowNanos - fixNanos <= 120_000_000_000L &&
    (accuracyMeters == null || accuracyMeters in 0f..10_000f) &&
    latitude in -90.0..90.0 && longitude in -180.0..180.0

/** Only a fallback label, never a replacement for the user's coordinates, city ID or choices. */
internal fun <T> uniqueCityCenter(
    entries: List<T>, accuracyMeters: Float?, distanceMeters: (T) -> Double,
): T? {
    if (accuracyMeters == null || accuracyMeters !in 0f..1_000f) return null
    return entries.singleOrNull { distanceMeters(it) in 0.0..(1_000.0 - accuracyMeters) }
}
