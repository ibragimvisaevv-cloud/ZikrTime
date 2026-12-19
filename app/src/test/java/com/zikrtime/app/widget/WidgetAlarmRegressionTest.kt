package com.zikrtime.app.widget

import com.zikrtime.app.prayer.PrayerAlarms
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class WidgetAlarmRegressionTest {
    @Test fun aCompletedRoundStaysVisible() {
        for (target in listOf(33, 99)) {
            assertEquals(0, tasbihLap(0, target))
            assertEquals(target, tasbihLap(target, target))
            assertEquals(target, tasbihLap(target * 2, target))
            assertEquals(1, tasbihLap(target + 1, target))
        }
        assertEquals(99, tasbihLap(99, 0))
    }

    @Test fun scheduleKeysCoverCitySpecificSourceOverrides() {
        listOf("adj2_city_grozny_DHUHR", "prayer_v1_city_moscow_method",
            "prayer_v1_city_moscow_madhab", "prayer_v1_city_moscow_regional_prayers_preferred",
            "publisher2_grozny", "manual_ot_zone_gps_1_2", "online_updated_at",
            "city_id", "adj_FAJR").forEach { assertTrue(it, PrayerAlarms.affectsSchedule(it)) }
        listOf("last_prayer_signal_v1", "prayer_delivered_FAJR", "tasbih_count",
            "appearance", "alarm_snooze_at").forEach { assertFalse(it, PrayerAlarms.affectsSchedule(it)) }
    }
}
