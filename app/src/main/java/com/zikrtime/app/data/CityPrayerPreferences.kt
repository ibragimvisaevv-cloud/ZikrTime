package com.zikrtime.app.data

import com.zikrtime.app.prayer.AsrMadhab
import com.zikrtime.app.prayer.CalcMethod

/** Source, school and method belong to the same location as its existing corrections.
 * Keep legacy values for rollback, but import them only once and only into the active city. */
internal object CityPrayerPreferences {
    const val REGIONAL = "regional_prayers_preferred"
    const val MIGRATED = "place_prayer_import_v1"
    fun key(city: City, option: String) = "prayer_v1_${PrayerAdjustments.place(city)}_$option"

    fun migrate(old: Map<String, *>, city: City): Map<String, String> {
        if (old[MIGRATED] == "1") return emptyMap()
        val method = CalcMethod.entries.find { it.name == old["method"] }
        val school = AsrMadhab.entries.find { it.name == old["madhab"] }
        val explicit = old[REGIONAL]?.toString()?.toBooleanStrictOrNull()
        return buildMap {
            fun copy(option: String, value: String) {
                val target = key(city, option)
                if (target !in old) put(target, value)
            }
            method?.let { copy("method", it.name) }
            school?.let { copy("madhab", it.name) }
            // An explicit choice of local data takes precedence over an old backup method.
            if (explicit != null || method != null) copy(REGIONAL, (explicit ?: false).toString())
            put(MIGRATED, "1")
        }
    }
}
