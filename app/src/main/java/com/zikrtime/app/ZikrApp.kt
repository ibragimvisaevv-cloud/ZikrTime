package com.zikrtime.app

import android.app.Application
import com.zikrtime.app.data.Store
import com.zikrtime.app.prayer.PrayerAlarms

class ZikrApp : Application() {
    private val handler = android.os.Handler(android.os.Looper.getMainLooper())
    private var scheduleDirty = false
    private var prayerLockDirty = false
    private val refreshFocus = Runnable { com.zikrtime.app.widget.Widgets.updateScreenTime(this) }
    private val refreshWidgets = Runnable {
        if (prayerLockDirty || scheduleDirty) {
            prayerLockDirty = false
            PrayerAlarms.scheduleNext(this)
        }
        if (scheduleDirty) {
            scheduleDirty = false
            com.zikrtime.app.alarm.FajrAlarm.schedule(this)
            com.zikrtime.app.prayer.FridayReminders.schedule(this)
        }
        com.zikrtime.app.widget.Widgets.updateAll(this)
    }
    private val widgetChanges = android.content.SharedPreferences.OnSharedPreferenceChangeListener { _, key ->
        // Coalesce all fields of a city change into one calculation. Appearance never resets alarms.
        val scheduleChanged = PrayerAlarms.affectsSchedule(key)
        val lockChanged = key == "blocking" || key == "prayer_lock" || key == "prayer_lock_min"
        if (lockChanged) prayerLockDirty = true
        if (scheduleChanged || lockChanged || key == "appearance" || key == "language" || key?.startsWith("prayed_") == true) {
            scheduleDirty = scheduleDirty || scheduleChanged
            handler.removeCallbacks(refreshFocus)
            handler.removeCallbacks(refreshWidgets)
            handler.postDelayed(refreshWidgets, 200)
        } else if (key == "packages" || key == "limit" || key?.startsWith("bonus_") == true || key?.startsWith("lockoff_") == true) {
            handler.removeCallbacks(refreshFocus)
            handler.postDelayed(refreshFocus, 200)
        }
    }
    override fun onCreate() {
        super.onCreate()
        Store.init(this)
        com.zikrtime.app.prayer.PrayerCheckReminders.install(this)
        getSharedPreferences("zikrtime", MODE_PRIVATE).registerOnSharedPreferenceChangeListener(widgetChanges)
        PrayerAlarms.createChannels(this)
        com.zikrtime.app.ui.initYandexMapKey()
    }
    override fun onConfigurationChanged(newConfig: android.content.res.Configuration) {
        super.onConfigurationChanged(newConfig)
        handler.removeCallbacks(refreshWidgets); handler.post(refreshWidgets)
    }
}
