package com.zikrtime.app.ui

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Geocoder
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import androidx.core.content.ContextCompat
import com.zikrtime.app.data.Cities
import com.zikrtime.app.data.Places
import com.zikrtime.app.i18n.Lang
import java.util.concurrent.Executors

/** Определение местоположения без сервисов Google и название населённого пункта. */
object LocationHelper {

    private val io = Executors.newSingleThreadExecutor()

    fun hasPermission(context: Context): Boolean =
        ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED

    /** Одноразовое определение местоположения. Ответ приходит в главном потоке. */
    @SuppressLint("MissingPermission")
    fun requestOnce(context: Context, onResult: (Location?) -> Unit) {
        if (!hasPermission(context)) {
            onResult(null)
            return
        }
        val lm = context.getSystemService(LocationManager::class.java)
        val providers = listOf(LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER)
            .filter { runCatching { lm.isProviderEnabled(it) }.getOrDefault(false) }
        if (providers.isEmpty()) {
            onResult(null)
            return
        }
        fun recent(fix: Location): Boolean = hasPermission(context) && usableCityFix(
            android.os.SystemClock.elapsedRealtimeNanos(), fix.elapsedRealtimeNanos,
            fix.accuracy.takeIf { fix.hasAccuracy() }, fix.latitude, fix.longitude,
        )
        val last = (providers + LocationManager.PASSIVE_PROVIDER).mapNotNull { provider ->
            runCatching { lm.getLastKnownLocation(provider) }.getOrNull()?.takeIf(::recent)
        }.maxByOrNull { it.elapsedRealtimeNanos }
        if (last != null) {
            onResult(last)
            return
        }

        // Every call completes on the main looper. A disabled or slow network
        // provider must not consume the entire budget before GPS has a chance.
        val handler = Handler(Looper.getMainLooper())
        var delivered = false
        fun request(index: Int) {
            if (delivered) return
            val provider = providers.getOrNull(index)
            if (provider == null || !hasPermission(context)) {
                delivered = true
                onResult(null)
                return
            }
            var pending = true
            val signal = android.os.CancellationSignal()
            var listener: LocationListener? = null
            lateinit var timeout: Runnable
            fun finish(location: Location?, denied: Boolean = false) {
                if (!pending || delivered) return
                pending = false
                handler.removeCallbacks(timeout)
                runCatching { signal.cancel() }
                listener?.let { runCatching { lm.removeUpdates(it) } }
                if (!denied && (location == null || !recent(location))) {
                    request(index + 1)
                    return
                }
                delivered = true
                onResult(if (denied) null else location)
            }
            timeout = Runnable { finish(null) }
            handler.postDelayed(timeout, 20_000L / providers.size)
            try {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                    lm.getCurrentLocation(provider, signal, context.mainExecutor) { finish(it) }
                } else {
                    val updates = object : LocationListener {
                        override fun onLocationChanged(location: Location) = finish(location)
                        override fun onProviderEnabled(provider: String) = Unit
                        override fun onProviderDisabled(provider: String) = finish(null)
                        @Deprecated("Deprecated in Java")
                        override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) = Unit
                    }
                    listener = updates
                    lm.requestLocationUpdates(provider, 0L, 0f, updates, Looper.getMainLooper())
                }
            } catch (_: SecurityException) {
                finish(null, denied = true)
            } catch (_: IllegalArgumentException) {
                finish(null)
            }
        }
        request(0)
    }

    fun hasPrecise(context: Context): Boolean =
        ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED

    /** Свежее точное место (для карты мечетей): GPS, если разрешено, иначе — как requestOnce. */
    @SuppressLint("MissingPermission")
    fun requestPrecise(context: Context, onResult: (Location?) -> Unit) {
        if (!hasPrecise(context) || Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
            requestOnce(context, onResult)
            return
        }
        val lm = context.getSystemService(LocationManager::class.java)
        val providers = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
            .filter { runCatching { lm.isProviderEnabled(it) }.getOrDefault(false) }
        if (providers.isEmpty()) {
            requestOnce(context, onResult)
            return
        }
        fun usable(fix: Location): Boolean = hasPrecise(context) && usableMapLocation(
            android.os.SystemClock.elapsedRealtimeNanos(), fix.elapsedRealtimeNanos,
            fix.accuracy.takeIf { fix.hasAccuracy() }, fix.latitude, fix.longitude,
        )
        val cached = providers.mapNotNull { provider ->
            runCatching { lm.getLastKnownLocation(provider) }.getOrNull()?.takeIf(::usable)
        }.maxByOrNull { it.elapsedRealtimeNanos }

        // A recent accurate fix is sufficient. Otherwise keep it as a bounded
        // fallback while requesting a new fix and deliver one terminal result.
        if (cached != null && cached.hasAccuracy() && cached.accuracy <= 40f &&
            android.os.SystemClock.elapsedRealtimeNanos() - cached.elapsedRealtimeNanos <= 10_000_000_000L) {
            onResult(cached)
            return
        }
        val handler = Handler(Looper.getMainLooper())
        val signal = android.os.CancellationSignal()
        lateinit var timeout: Runnable
        val answer = MapLocationResult(cached, ::usable) { result ->
            handler.removeCallbacks(timeout)
            onResult(result)
        }
        timeout = Runnable {
            answer.finish(null)
            signal.cancel()
        }
        fun request(index: Int) {
            if (answer.completed) return
            val provider = providers.getOrNull(index)
            if (provider == null || !hasPrecise(context)) {
                answer.finish(null)
                return
            }
            try {
                lm.getCurrentLocation(provider, signal, context.mainExecutor) { fix ->
                    if (fix != null && usable(fix)) answer.finish(fix) else request(index + 1)
                }
            } catch (_: SecurityException) {
                answer.finish(null)
            } catch (_: IllegalArgumentException) {
                request(index + 1)
            }
        }
        handler.postDelayed(timeout, 25_000)
        request(0)
    }

    /** A locality, never a district. Offline, use only a uniquely identified catalog centre. */
    fun placeName(context: Context, location: Location, onResult: (String?) -> Unit) {
        val app = context.applicationContext
        val main = Handler(Looper.getMainLooper())
        val lang = Lang.content(app)
        val accuracy = location.accuracy.takeIf { location.hasAccuracy() }
        val lat = location.latitude
        val lon = location.longitude
        val match = uniqueCityCenter(Cities.load(app).second, accuracy) { city ->
            Places.distanceKm(lat, lon, city.lat, city.lon) * 1_000.0
        }
        val fallback = match?.names?.get(lang) ?: match?.names?.get("en")
        var completed = false
        lateinit var timeout: Runnable
        fun finish(name: String?) {
            if (completed) return
            completed = true
            main.removeCallbacks(timeout)
            onResult(name?.trim()?.takeIf { it.isNotBlank() } ?: fallback)
        }
        timeout = Runnable { finish(null) }
        if (!runCatching { Geocoder.isPresent() }.getOrDefault(false)) {
            finish(null)
            return
        }
        val locale = Lang.locale(app)
        main.postDelayed(timeout, 5_000)
        io.execute {
            @Suppress("DEPRECATION")
            val name = runCatching {
                Geocoder(app, locale).getFromLocation(lat, lon, 1)?.firstOrNull()?.locality
            }.getOrNull()
            main.post { finish(name) }
        }
    }
}
