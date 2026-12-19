package com.zikrtime.app.prayer

import kotlin.math.asin
import kotlin.math.atan2
import kotlin.math.hypot

data class ForwardDirection(val bearing: Float?, val elevation: Float)

/** An upright phone faces along negative device Z, independently of display rotation. */
fun forwardDirection(rotation: FloatArray, declination: Float): ForwardDirection {
    require(rotation.size == 9)
    val east = -rotation[2]
    val north = -rotation[5]
    val up = -rotation[8]
    val elevation = Math.toDegrees(asin(up.coerceIn(-1f, 1f)).toDouble()).toFloat()
    val bearing = projectedBearing(east, north, declination)
    return ForwardDirection(bearing, elevation)
}

fun qiblaAngleDifference(target: Float, heading: Float): Float =
    (((target - heading) % 360f + 540f) % 360f) - 180f

private fun projectedBearing(east: Float, north: Float, declination: Float): Float? {
    if (!east.isFinite() || !north.isFinite() || !declination.isFinite() || hypot(east, north) < 0.15f) return null
    return ((Math.toDegrees(atan2(east, north).toDouble()) + declination + 360.0) % 360.0).toFloat()
}

/** Screen-top axis in a display-remapped ENU matrix. If held upright or face down, ask for a level phone. */
internal fun screenTopBearing(remapped: FloatArray, declination: Float): Float? {
    require(remapped.size == 9)
    // The top edge becomes vertical at 90 degrees. atan2(0,0) would spuriously point north.
    if (!remapped[8].isFinite() || remapped[8] < 0.70710677f) return null
    return projectedBearing(remapped[1], remapped[4], declination)
}

/** SensorEvent.values[4] is in radians. A value of -1 means there is no numerical estimate. */
internal fun uncertainHeading(status: Int, estimate: Float?): Boolean =
    status <= 1 || (estimate != null && estimate != -1f &&
        (!estimate.isFinite() || estimate < 0f || estimate > Math.toRadians(5.0).toFloat()))

internal fun smoothHeading(previous: Float?, sample: Float?): Float? = when {
    sample == null || !sample.isFinite() -> null
    previous == null || !previous.isFinite() -> qiblaAngleDifference(sample, 0f)
    else -> previous + qiblaAngleDifference(sample, previous) * 0.25f
}
