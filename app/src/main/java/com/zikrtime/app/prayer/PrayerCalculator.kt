package com.zikrtime.app.prayer

import java.time.LocalDate
import java.time.ZoneId
import java.time.ZoneOffset
import java.time.ZonedDateTime
import kotlin.math.abs
import kotlin.math.acos
import kotlin.math.asin
import kotlin.math.atan
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.roundToLong
import kotlin.math.sin
import kotlin.math.tan

/** Пять обязательных намазов и восход (восход — не намаз, но нужен для расписания). Названия — в ресурсах. */
enum class Prayer(val isPrayer: Boolean) {
    FAJR(true),
    SUNRISE(false),
    DHUHR(true),
    ASR(true),
    MAGHRIB(true),
    ISHA(true);

    companion object {
        val obligatory = entries.filter { it.isPrayer }
    }
}

/**
 * Методы расчёта. Угол фаджра и иши — высота солнца под горизонтом в градусах.
 * Если ishaMinutes задан, иша наступает через это количество минут после магриба.
 */
enum class CalcMethod(
    val fajrAngle: Double,
    val ishaAngle: Double?,
    val ishaMinutes: Int? = null,
    /** Номер метода в API aladhan.com (null — у сервиса такого расписания нет). */
    val aladhanId: Int?,
    /**
     * Поправки в минутах к каждому времени (фаджр, восход, зухр, аср, магриб, иша) — «ихтият»,
     * как в официальных расписаниях. Дробные значения нужны, чтобы округление совпадало с расписанием.
     */
    val offsets: DoubleArray = DoubleArray(6),
) {
    /**
     * Московская Соборная мечеть (ДУМ РФ). Подобрано по официальному расписанию dumrf.ru
     * (24.10.2026: 05:15, 07:14, 12:19, 14:34, 17:12, 18:50): фаджр 18°, иша 15°,
     * восход на 5 мин раньше, зухр на 5 мин и магриб на 4 мин позже расчётных.
     * В Москве приложение каждый день сверяется с сайтом dumrf.ru (см. [DumrfLive]).
     */
    MOSCOW_CATHEDRAL(18.0, 15.0, aladhanId = null, offsets = doubleArrayOf(0.5, -5.0, 5.0, -0.5, 4.0, -0.5)),
    RUSSIA(16.0, 15.0, aladhanId = 14),
    MWL(18.0, 17.0, aladhanId = 3),
    TURKEY(18.0, 17.0, aladhanId = 13),
    MAKKAH(18.5, null, ishaMinutes = 90, aladhanId = 4),
    EGYPT(19.5, 17.5, aladhanId = 5),
    KARACHI(18.0, 18.0, aladhanId = 1),
    ISNA(15.0, 15.0, aladhanId = 2),
}

/** Мазхаб для аср-намаза: длина тени равна предмету (1) или вдвое больше (2, ханафитский). */
enum class AsrMadhab(val shadowFactor: Double) {
    STANDARD(1.0), // шафиитский, маликитский, ханбалитский
    HANAFI(2.0),
}

data class PrayerTimes(
    val date: LocalDate,
    val times: Map<Prayer, ZonedDateTime>,
    val polarEstimate: Boolean = false,
) {
    operator fun get(p: Prayer): ZonedDateTime = times.getValue(p)
}

/**
 * Астрономический расчёт времени намаза.
 * Формулы основаны на открытом алгоритме PrayTimes (praytimes.org): положение солнца,
 * уравнение времени и склонение. Для северных широт (например, Москва летом), где
 * солнце не опускается на нужный угол, используется правило «на основе угла»:
 * доля ночи = угол / 60.
 */
object PrayerCalculator {

    fun calculate(
        date: LocalDate,
        latitude: Double,
        longitude: Double,
        method: CalcMethod,
        madhab: AsrMadhab,
        zone: ZoneId,
    ): PrayerTimes {
        // The civil and mean-solar date can differ by a day across the international
        // date line (e.g. Kiritimati, UTC+14 at 157°W). Anchor the solar cycle at local noon.
        val solarDate = date.atTime(12, 0).atZone(zone).toInstant()
            .plusSeconds((longitude * 240.0).roundToLong()).atZone(ZoneOffset.UTC).toLocalDate()
        val jDate = julian(solarDate.year, solarDate.monthValue, solarDate.dayOfMonth) - longitude / (15.0 * 24.0)

        // Начальные приближения (часы местного солнечного времени), затем два шага уточнения:
        // на втором шаге положение солнца берётся уже на найденное время.
        fun positions(atLatitude: Double, day: Double = jDate): DoubleArray {
            var t = doubleArrayOf(5.0, 6.0, 12.0, 13.0, 18.0, 18.0, 18.0)
            val iterations = if (abs(latitude) >= 60.0) 5 else 2
            repeat(iterations) { i ->
                val dayPortion = t.map { if (it.isNaN()) 0.0 else it / 24.0 }.toDoubleArray()
                // Converge on local noon or the correct side of midnight near a polar
                // tangent. A missing sunset must not be re-evaluated at dawn.
                val project = iterations > 2 && i < iterations - 1
                t = compute(dayPortion, day, atLatitude, method, madhab, project)
            }
            val utc = t.map { it - longitude / 15.0 }.toDoubleArray()
            adjustHighLatitudes(utc, method)
            utc[MAGHRIB] = utc[SUNSET]
            method.ishaMinutes?.let { utc[ISHA] = utc[MAGHRIB] + it / 60.0 }
            return intArrayOf(FAJR, SUNRISE, DHUHR, ASR, MAGHRIB, ISHA).mapIndexed { i, field ->
                (utc[field] + method.offsets[i] / 60.0) * 60.0
            }.toDoubleArray()
        }
        fun orderedAtMinutePrecision(values: DoubleArray): Boolean =
            values.all { it.isFinite() } && (1 until values.size).all { values[it].roundToLong() > values[it - 1].roundToLong() }

        // Aqrab al-balad. Near polar night, solar formulae can also return finite
        // but inverted times. Use the nearest latitude with six distinct, ordered events.
        var effectiveLat = latitude
        var minutes = positions(effectiveLat)
        while (abs(effectiveLat) > 45.0 && !orderedAtMinutePrecision(minutes)) {
            effectiveLat -= if (effectiveLat > 0) 0.5 else -0.5
            minutes = positions(effectiveLat)
        }
        // At the edge of polar day, a single day's sunset -> sunrise approximation
        // can put Isha at or beyond the following Fajr. Use the actual following
        // sunrise for the angle rule in that case, preserving the other five events.
        // Fixed intervals and nights too short for distinct minutes retain the
        // established nearest-latitude fallback, never an arbitrary minute offset.
        var nightEstimate = false
        if (abs(latitude) >= 60.0 && minutes[4] - minutes[1] > 18 * 60) {
            var nextLat = latitude
            var next = positions(nextLat, jDate + 1)
            while (abs(nextLat) > 45.0 && !orderedAtMinutePrecision(next)) {
                nextLat -= if (nextLat > 0) 0.5 else -0.5
                next = positions(nextLat, jDate + 1)
            }
            val nextDawn = 1_440 + next[0].roundToLong()
            while (abs(effectiveLat) > 45.0 && minutes.last().roundToLong() >= nextDawn) {
                nightEstimate = true
                val angle = method.ishaAngle
                if (angle != null) {
                    val sunset = minutes[4] - method.offsets[4]
                    val nextSunrise = 1_440 + next[1] - method.offsets[1]
                    val limit = sunset + (nextSunrise - sunset) * angle / 60.0 + method.offsets[5]
                    if (limit.roundToLong() > minutes[4].roundToLong() && limit.roundToLong() < nextDawn) {
                        minutes[5] = limit
                        break
                    }
                }
                do {
                    effectiveLat -= if (effectiveLat > 0) 0.5 else -0.5
                    minutes = positions(effectiveLat)
                } while (abs(effectiveLat) > 45.0 && !orderedAtMinutePrecision(minutes))
            }
        }
        val midnightUtc = solarDate.atStartOfDay(ZoneOffset.UTC).toInstant()
        val times = Prayer.entries.associateWith { prayer ->
            midnightUtc.plusSeconds(minutes[prayer.ordinal].roundToLong() * 60).atZone(zone)
        }
        return PrayerTimes(date, times, polarEstimate = nightEstimate || effectiveLat != latitude)
    }

    // Индексы во внутреннем массиве
    private const val FAJR = 0
    private const val SUNRISE = 1
    private const val DHUHR = 2
    private const val ASR = 3
    private const val SUNSET = 4
    private const val MAGHRIB = 5
    private const val ISHA = 6

    private const val RISE_SET_ANGLE = 0.833

    private fun compute(
        dayPortion: DoubleArray,
        jDate: Double,
        lat: Double,
        method: CalcMethod,
        madhab: AsrMadhab,
        project: Boolean,
    ): DoubleArray {
        val fajr = sunAngleTime(method.fajrAngle, dayPortion[FAJR], jDate, lat, ccw = true, project = project)
        val sunrise = sunAngleTime(RISE_SET_ANGLE, dayPortion[SUNRISE], jDate, lat, ccw = true, project = project)
        val dhuhr = midDay(dayPortion[DHUHR], jDate)
        val asr = asrTime(madhab.shadowFactor, dayPortion[ASR], jDate, lat, project)
        val sunset = sunAngleTime(RISE_SET_ANGLE, dayPortion[SUNSET], jDate, lat, ccw = false, project = project)
        val maghrib = sunset
        val isha = method.ishaAngle?.let { sunAngleTime(it, dayPortion[ISHA], jDate, lat, ccw = false, project = project) }
            ?: Double.NaN
        return doubleArrayOf(fajr, sunrise, dhuhr, asr, sunset, maghrib, isha)
    }

    /** Правило для высоких широт: фаджр не раньше, а иша не позже, чем (угол/60) ночи от восхода/заката. */
    private fun adjustHighLatitudes(t: DoubleArray, method: CalcMethod) {
        val night = timeDiff(t[SUNSET], t[SUNRISE])

        val fajrPortion = method.fajrAngle / 60.0 * night
        if (t[FAJR].isNaN() || timeDiff(t[FAJR], t[SUNRISE]) > fajrPortion) {
            t[FAJR] = t[SUNRISE] - fajrPortion
        }

        val ishaAngle = method.ishaAngle ?: return
        val ishaPortion = ishaAngle / 60.0 * night
        if (t[ISHA].isNaN() || timeDiff(t[SUNSET], t[ISHA]) > ishaPortion) {
            t[ISHA] = t[SUNSET] + ishaPortion
        }
    }

    // ---- Астрономия ----

    private data class SunPosition(val declination: Double, val equation: Double)

    private fun sunPosition(jd: Double): SunPosition {
        val d = jd - 2451545.0
        val g = fixAngle(357.529 + 0.98560028 * d)
        val q = fixAngle(280.459 + 0.98564736 * d)
        val l = fixAngle(q + 1.915 * dsin(g) + 0.020 * dsin(2 * g))
        val e = 23.439 - 0.00000036 * d
        val ra = darctan2(dcos(e) * dsin(l), dcos(l)) / 15.0
        val eqt = q / 15.0 - fixHour(ra)
        val decl = darcsin(dsin(e) * dsin(l))
        return SunPosition(decl, eqt)
    }

    /** Near a polar tangent, even a small error in the apparent declination
     * can move the selected reference latitude by one full step. Use the
     * apparent longitude and corrected obliquity (Meeus, Astronomical Algorithms,
     * ch. 25) there. Keep the existing ordinary-latitude method unchanged. */
    private fun declination(jd: Double, latitude: Double): Double {
        if (abs(latitude) < 60.0) return sunPosition(jd).declination
        val t = (jd - 2451545.0) / 36525.0
        val anomaly = fixAngle(357.52911 + t * (35999.05029 - 0.0001537 * t))
        val mean = fixAngle(280.46646 + t * (36000.76983 + 0.0003032 * t))
        val center = (1.914602 - t * (0.004817 + t * 0.000014)) * dsin(anomaly) +
            (0.019993 - t * 0.000101) * dsin(2 * anomaly) + 0.000289 * dsin(3 * anomaly)
        val node = 125.04 - 1934.136 * t
        val apparent = mean + center - 0.00569 - 0.00478 * dsin(node)
        val seconds = 21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))
        val tilt = 23.0 + (26 + seconds / 60) / 60 + 0.00256 * dcos(node)
        return darcsin(dsin(tilt) * dsin(apparent))
    }

    private fun midDay(time: Double, jDate: Double): Double {
        val eqt = sunPosition(jDate + time).equation
        return fixHour(12.0 - eqt)
    }

    private fun sunAngleTime(angle: Double, time: Double, jDate: Double, lat: Double, ccw: Boolean, project: Boolean): Double {
        val decl = declination(jDate + time, lat)
        val noon = midDay(time, jDate)
        val cosArg = (-dsin(angle) - dsin(decl) * dsin(lat)) / (dcos(decl) * dcos(lat))
        if (!project && (cosArg < -1.0 || cosArg > 1.0)) return Double.NaN // солнце не достигает этого угла
        val t = darccos(cosArg.coerceIn(-1.0, 1.0)) / 15.0
        return noon + if (ccw) -t else t
    }

    private fun asrTime(factor: Double, time: Double, jDate: Double, lat: Double, project: Boolean): Double {
        val decl = declination(jDate + time, lat)
        val angle = -darccot(factor + dtan(abs(lat - decl)))
        return sunAngleTime(angle, time, jDate, lat, ccw = false, project = project)
    }

    private fun julian(yearIn: Int, monthIn: Int, day: Int): Double {
        var year = yearIn
        var month = monthIn
        if (month <= 2) {
            year -= 1
            month += 12
        }
        val a = floor(year / 100.0)
        val b = 2 - a + floor(a / 4.0)
        return floor(365.25 * (year + 4716)) + floor(30.6001 * (month + 1)) + day + b - 1524.5
    }

    // ---- Тригонометрия в градусах ----

    private fun dtr(d: Double) = d * Math.PI / 180.0
    private fun rtd(r: Double) = r * 180.0 / Math.PI
    private fun dsin(d: Double) = sin(dtr(d))
    private fun dcos(d: Double) = cos(dtr(d))
    private fun dtan(d: Double) = tan(dtr(d))
    private fun darcsin(x: Double) = rtd(asin(x))
    private fun darccos(x: Double) = rtd(acos(x))
    private fun darctan2(y: Double, x: Double) = rtd(atan2(y, x))
    private fun darccot(x: Double) = rtd(atan(1.0 / x))

    private fun fixAngle(a: Double) = fix(a, 360.0)
    private fun fixHour(a: Double) = fix(a, 24.0)
    private fun fix(a: Double, b: Double): Double {
        val r = a - b * floor(a / b)
        return if (r < 0) r + b else r
    }

    /** Разница во времени от t1 до t2 по кругу 24 часов. */
    private fun timeDiff(t1: Double, t2: Double) = fixHour(t2 - t1)
}
