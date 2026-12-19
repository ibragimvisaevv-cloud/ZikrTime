package com.zikrtime.app.widget

import android.app.AlarmManager
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.SystemClock
import android.util.SizeF
import android.view.View
import android.widget.RemoteViews
import com.zikrtime.app.MainActivity
import com.zikrtime.app.R
import com.zikrtime.app.data.Cities
import com.zikrtime.app.data.Store
import com.zikrtime.app.i18n.Lang
import com.zikrtime.app.prayer.Prayer
import com.zikrtime.app.prayer.PrayerSchedule
import com.zikrtime.app.ui.clockFormatter
import com.zikrtime.app.ui.prayerName
import java.time.ZonedDateTime
import java.time.chrono.HijrahDate
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoField

internal object PrayerWidgetRenderer {
    fun update(c: Context, manager: AppWidgetManager, id: Int, fallback: Pair<Int, Int>) {
        val options = manager.getAppWidgetOptions(id)
        val now = ZonedDateTime.now(PrayerSchedule.zone())
        @Suppress("DEPRECATION")
        val sizes = if (Build.VERSION.SDK_INT >= 31) options.getParcelableArrayList<SizeF>(AppWidgetManager.OPTION_APPWIDGET_SIZES) else null
        val views = if (Build.VERSION.SDK_INT >= 31 && !sizes.isNullOrEmpty()) {
            RemoteViews(sizes.distinct().take(8).associateWith { render(c, id, it.width.toInt() to it.height.toInt(), now) })
        } else {
            val minW = options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, fallback.first)
            val maxH = options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, fallback.second)
            val maxW = options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH, minW)
            val minH = options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, maxH)
            RemoteViews(render(c, id, maxW to minH, now), render(c, id, minW to maxH, now))
        }
        manager.updateAppWidget(id, views)
    }

    fun render(c: Context, id: Int, size: Pair<Int, Int>, now: ZonedDateTime, darkOverride: Boolean? = null, datesOverride: Boolean? = null): RemoteViews {
        val local = Lang.wrap(c)
        val res = local.resources
        val dark = darkOverride ?: WidgetPreferences.dark(c, id)
        val automatic = darkOverride == null && Build.VERSION.SDK_INT >= 31 && WidgetPreferences.followsSystem(c,id)
        val showDates = datesOverride ?: WidgetPreferences.dates(c,id)
        val ink = if (dark) 0xFFF1EFE7.toInt() else 0xFF242923.toInt()
        val secondary = if (dark) 0xFFC0C4BA.toInt() else 0xFF62675E.toInt()
        val gold = if (dark) 0xFFD6BD8E.toInt() else 0xFF796039.toInt()
        fun paint(view: RemoteViews, viewId: Int, color: Int) {
            if (automatic && Build.VERSION.SDK_INT >= 31) {
                val pair = when (color) {
                    ink -> 0xFF242923.toInt() to 0xFFF1EFE7.toInt()
                    gold -> 0xFF796039.toInt() to 0xFFD6BD8E.toInt()
                    else -> 0xFF62675E.toInt() to 0xFFC0C4BA.toInt()
                }
                view.setColorInt(viewId, "setTextColor", pair.first, pair.second)
            } else view.setTextColor(viewId, color)
        }
        val measured = PrayerWidgetModel.layout(size.first, size.second, c.resources.configuration.fontScale)
        val short = size.second < 62 || (measured == PrayerWidgetModel.Layout.COMPACT && size.second < 80)
        val type = if (short) PrayerWidgetModel.Layout.COMPACT else measured
        val hasData = Store.onboarded && Store.location.latitude.isFinite() && Store.location.longitude.isFinite()
        val layout = if (!hasData) R.layout.widget_prayer_empty else when (type) {
            PrayerWidgetModel.Layout.COMPACT -> if (short) R.layout.widget_prayer_short else R.layout.widget_prayer_compact
            PrayerWidgetModel.Layout.WIDE -> R.layout.widget_prayer_wide
            PrayerWidgetModel.Layout.SQUARE -> R.layout.widget_prayer_square
            PrayerWidgetModel.Layout.DAY -> R.layout.widget_prayer_day
        }
        val v = RemoteViews(c.packageName, layout)
        v.setInt(R.id.widget_root, "setBackgroundResource", if (automatic) R.drawable.widget_surface_auto else if (dark) R.drawable.widget_surface_dark else R.drawable.widget_surface_light)
        // Architecture is a separate non-text layer; fully opaque surfaces protect against busy wallpapers.
        v.setImageViewResource(R.id.w_bg, if (type == PrayerWidgetModel.Layout.SQUARE) { if (automatic) R.drawable.widget_arch_auto else if (dark) R.drawable.widget_arch_dark else R.drawable.widget_arch_light } else { if (automatic) R.drawable.widget_horizon_auto else if (dark) R.drawable.widget_horizon_dark else R.drawable.widget_horizon_light })
        v.setOnClickPendingIntent(R.id.widget_root, open(c, if (hasData) "prayer" else "city"))
        if (!hasData) {
            paint(v, R.id.w_empty_title, ink); paint(v, R.id.w_empty_action, gold)
            v.setTextViewText(R.id.w_empty_action, res.getString(R.string.widget_setup_city))
            return v
        }
        if (short) {
            // With a 48–64 dp host put the name and time on one line, keeping the timer visible.
            v.setTextViewTextSize(R.id.w_name, android.util.TypedValue.COMPLEX_UNIT_DIP, 13f)
            v.setTextViewTextSize(R.id.w_time, android.util.TypedValue.COMPLEX_UNIT_DIP, if (size.first < 160) 18f else 21f)
            v.setTextViewTextSize(R.id.w_countdown, android.util.TypedValue.COMPLEX_UNIT_DIP, 12f)
        } else if (type == PrayerWidgetModel.Layout.SQUARE && size.second < 174) {
            v.setTextViewTextSize(R.id.w_time, android.util.TypedValue.COMPLEX_UNIT_DIP, 32f)
            v.setTextViewTextSize(R.id.w_name, android.util.TypedValue.COMPLEX_UNIT_DIP, 14f)
            v.setTextViewTextSize(R.id.w_countdown, android.util.TypedValue.COMPLEX_UNIT_DIP, 13f)
        } else if (type == PrayerWidgetModel.Layout.COMPACT) {
            // Fixed launcher cells cannot grow with font scaling. Keep all three essentials,
            // cap only at available space (never below the normal readable sizes).
            val textScale = minOf(c.resources.configuration.fontScale, (size.second - 16) / 71f, (size.first - 28) / 96f).coerceAtLeast(1f)
            v.setTextViewTextSize(R.id.w_name, android.util.TypedValue.COMPLEX_UNIT_DIP, 14f * textScale)
            v.setTextViewTextSize(R.id.w_time, android.util.TypedValue.COMPLEX_UNIT_DIP, 30f * textScale)
            v.setTextViewTextSize(R.id.w_countdown, android.util.TypedValue.COMPLEX_UNIT_DIP, 13f * textScale)
        }
        val (next, at) = PrayerSchedule.next(now)
        if (com.zikrtime.app.BuildConfig.DEBUG && id >= 0) {
            c.filesDir.resolve("widget-render-$id.json").writeText(org.json.JSONObject()
                .put("next",next.name).put("at",at.toString()).put("now",now.toString())
                .put("city",Store.location.id).put("date",now.toLocalDate().toString()).put("layout",type.name)
                .put("width",size.first).put("height",size.second).put("dark",dark).toString())
        }
        val baseName = prayerName(res, next)
        val nextDate = if (at.toLocalDate() != now.toLocalDate())
            at.format(DateTimeFormatter.ofPattern("d MMM", Lang.locale(local))) else null
        val name = if (nextDate != null) "$baseName · $nextDate" else baseName
        val title = when (type) {
            PrayerWidgetModel.Layout.COMPACT -> R.string.widget_compact_name
            PrayerWidgetModel.Layout.WIDE -> R.string.widget_timeline_name
            PrayerWidgetModel.Layout.SQUARE -> R.string.widget_square_name
            PrayerWidgetModel.Layout.DAY -> R.string.widget_day_name
        }
        val providerTitle = when (AppWidgetManager.getInstance(c).getAppWidgetInfo(id)?.provider?.shortClassName?.substringAfterLast('.')) {
            "CompactPrayerWidget" -> R.string.widget_compact_name
            "TimelineWidget" -> R.string.widget_timeline_name
            "NextPrayerWidget" -> R.string.widget_square_name
            "TodayWidget" -> R.string.widget_day_name
            else -> title
        }
        v.setContentDescription(R.id.widget_root, res.getString(providerTitle) + ", " + name + ", " + at.format(clockFormatter(local)))
        v.setTextViewText(R.id.w_name, if (short || type == PrayerWidgetModel.Layout.WIDE) baseName else name)
        paint(v, R.id.w_name, ink)
        v.setTextViewText(R.id.w_time, at.format(clockFormatter(local)))
        paint(v, R.id.w_time, ink)
        paint(v, R.id.w_countdown, gold)
        val exact = Build.VERSION.SDK_INT < 31 || c.getSystemService(AlarmManager::class.java).canScheduleExactAlarms()
        if (exact) {
            v.setChronometer(R.id.w_countdown, PrayerWidgetModel.countdownBase(SystemClock.elapsedRealtime(), now.toInstant().toEpochMilli(), at.toInstant().toEpochMilli()),
                if (type == PrayerWidgetModel.Layout.WIDE) "%s" else res.getString(R.string.home_in_time, "%s"), true)
            v.setChronometerCountDown(R.id.w_countdown, true)
        } else {
            // A RemoteViews Chronometer cannot install an onTick listener to stop at zero.
            // Without exact events use a truthful absolute time and a refresh action, never a negative live timer.
            v.setChronometer(R.id.w_countdown, SystemClock.elapsedRealtime(), null, false)
            v.setTextViewText(R.id.w_countdown, res.getString(R.string.widget_refresh))
            v.setOnClickPendingIntent(R.id.w_countdown, PendingIntent.getBroadcast(c, 9901,
                Intent(c, NextPrayerWidget::class.java).setAction(AppWidgetManager.ACTION_APPWIDGET_UPDATE), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE))
        }
        val locale = Lang.locale(local)
        val date = now.toLocalDate()
        val gregorian = date.format(DateTimeFormatter.ofPattern(if (type == PrayerWidgetModel.Layout.DAY) "EEE, d MMM" else "d MMM · EEE", locale))
        val hijri = runCatching {
            val h = HijrahDate.from(date)
            "${h.get(ChronoField.DAY_OF_MONTH)} ${res.getStringArray(R.array.hijri_months)[h.get(ChronoField.MONTH_OF_YEAR)-1]}" + if (type == PrayerWidgetModel.Layout.DAY) " ${h.get(ChronoField.YEAR_OF_ERA)}" else ""
        }.getOrDefault("")
        if (type == PrayerWidgetModel.Layout.WIDE || type == PrayerWidgetModel.Layout.DAY) {
            v.setTextViewText(R.id.w_city, Cities.displayName(local, Store.location)); paint(v, R.id.w_city, secondary)
        }
        if (type == PrayerWidgetModel.Layout.WIDE) {
            // A date on the left used to clip the prayer itself at 4×1. Keep the date next to the timer.
            paint(v, R.id.w_until, secondary)
            v.setTextViewText(R.id.w_until, nextDate ?: res.getString(R.string.widget_countdown_label))
        }
        if (type == PrayerWidgetModel.Layout.SQUARE || type == PrayerWidgetModel.Layout.DAY) {
            v.setTextViewText(R.id.w_date, if (type == PrayerWidgetModel.Layout.DAY && showDates) "$gregorian · $hijri" else gregorian)
            paint(v, R.id.w_date, secondary)
        }
        if (type == PrayerWidgetModel.Layout.SQUARE) {
            v.setTextViewText(R.id.w_label, res.getString(R.string.home_next_prayer)); paint(v, R.id.w_label, secondary)
            v.setTextViewText(R.id.w_hijri, hijri); paint(v, R.id.w_hijri, secondary)
            v.setViewVisibility(R.id.w_hijri, if (showDates) View.VISIBLE else View.GONE)
        }
        if (type == PrayerWidgetModel.Layout.DAY) {
            // Keep the decorative horizon out of the last row of the timetable.
            v.setViewVisibility(R.id.w_bg, View.GONE)
            val times = PrayerSchedule.forDate(date, now.zone)
            val prayed = Store.prayedOn(date)
            v.removeAllViews(R.id.w_schedule)
            Prayer.entries.chunked(3).forEach { prayers ->
                val row = RemoteViews(c.packageName, R.layout.widget_prayer_row)
                prayers.forEach { prayer ->
                    val cell = RemoteViews(c.packageName, R.layout.widget_prayer_cell)
                    val active = prayer == next && times[prayer].toInstant() == at.toInstant()
                    val mark = if (prayer in prayed) "✓ " else if (!prayer.isPrayer) "☀ " else if (active) "› " else ""
                    cell.setTextViewText(R.id.w_cell_name, mark + prayerName(res, prayer))
                    cell.setTextViewText(R.id.w_cell_time, times[prayer].format(clockFormatter(local)))
                    paint(cell, R.id.w_cell_name, if (active) gold else secondary)
                    paint(cell, R.id.w_cell_time, if (active) gold else ink)
                    val available = prayer.isPrayer && !times[prayer].isAfter(now)
                    val description = prayerName(res,prayer) + " " + times[prayer].format(clockFormatter(local)) +
                        if (available) ", " + res.getString(R.string.widget_tap_to_mark) else ""
                    cell.setContentDescription(R.id.w_cell, description)
                    if (available) cell.setOnClickPendingIntent(R.id.w_cell, PendingIntent.getBroadcast(c, 200 + prayer.ordinal,
                        Intent(c, TodayWidget::class.java).setAction(TodayWidget.ACTION_TOGGLE)
                            .setData(android.net.Uri.parse("zikrtime://widget/prayed/$date/${prayer.ordinal}")).putExtra(TodayWidget.EXTRA_INDEX, prayer.ordinal)
                            .putExtra("date", date.toString()), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE))
                    else cell.setOnClickPendingIntent(R.id.w_cell, open(c, "prayer"))
                    row.addView(R.id.w_row, cell)
                }
                v.addView(R.id.w_schedule, row)
            }
        }
        return v
    }

    private fun open(c: Context, route: String) = PendingIntent.getActivity(c, route.hashCode(), Intent(c, MainActivity::class.java)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP).putExtra(MainActivity.EXTRA_OPEN, route), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
}
