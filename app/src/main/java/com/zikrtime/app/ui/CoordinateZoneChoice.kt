package com.zikrtime.app.ui

import com.zikrtime.app.data.Cities
import com.zikrtime.app.data.City
import kotlin.math.*

internal data class NearbyCityChoice(val entry: Cities.Entry, val canOfferCity: Boolean)

/** A suggestion for explicit confirmation only. Never assign neighbours' calendars to a GPS point. */
internal fun nearbyForConfirmation(place: City, entries: List<Cities.Entry>): NearbyCityChoice? {
    if (place.id != null || place.latitude !in -90.0..90.0 || place.longitude !in -180.0..180.0) return null
    val a = Math.toRadians(place.latitude)
    val nearest = entries.mapNotNull { item ->
        if (item.lat !in -90.0..90.0 || item.lon !in -180.0..180.0) return@mapNotNull null
        val b = Math.toRadians(item.lat)
        val dLon = Math.toRadians(item.lon - place.longitude)
        val value = sin((b - a) * .5).pow(2) + cos(a) * cos(b) * sin(dLon * .5).pow(2)
        val distanceKm = 12742.0 * asin(sqrt(value.coerceIn(0.0, 1.0)))
        item to distanceKm
    }.sortedBy { it.second }
    val (closest, km) = nearest.firstOrNull() ?: return null
    if (km > 150.0 || nearest.getOrNull(1)?.let { it.second - km < 1.0 } == true) return null
    return NearbyCityChoice(closest, canOfferCity = km <= 8.0)
}
