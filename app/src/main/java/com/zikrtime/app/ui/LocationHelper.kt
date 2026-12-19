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
        val providers = listOf(LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER, LocationManager.PASSIVE_PROVIDER)
            .filter { runCatching { lm.isProviderEnabled(it) }.getOrDefault(false) }

        fun recent(fix: Location?): Location? = fix?.takeIf {
            val age = android.os.SystemClock.elapsedRealtimeNanos() - it.elapsedRealtimeNanos
            age in 0L..120_000_000_000L && (!it.hasAccuracy() || it.accuracy <= 10_000f)
        }
        val last = providers.mapNotNull {
            recent(runCatching { lm.getLastKnownLocation(it) }.getOrNull())
        }.maxByOrNull { it.elapsedRealtimeNanos }
        if (last != null) {
            onResult(last)
            return
        }
        val provider = providers.firstOrNull { it != LocationManager.PASSIVE_PROVIDER }
        if (provider == null) {
            onResult(last)
            return
        }

        val handler = Handler(Looper.getMainLooper())
        var delivered = false
        fun deliver(loc: Location?) {
            if (delivered) return
            delivered = true
            onResult(recent(loc))
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            lm.getCurrentLocation(provider, null, context.mainExecutor) { deliver(it) }
            handler.postDelayed({ deliver(null) }, 20_000)
        } else {
            val listener = object : LocationListener {
                override fun onLocationChanged(location: Location) {
                    lm.removeUpdates(this)
                    deliver(location)
                }
                override fun onProviderEnabled(provider: String) = Unit
                override fun onProviderDisabled(provider: String) = Unit
                @Deprecated("Deprecated in Java")
                override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) = Unit
            }
            lm.requestLocationUpdates(provider, 0L, 0f, listener, Looper.getMainLooper())
            handler.postDelayed({
                lm.removeUpdates(listener)
                deliver(null)
            }, 20_000)
        }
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

    /** Название города по координатам (если на телефоне есть геокодер). Ответ — в главном потоке. */
    fun placeName(context: Context, lat: Double, lon: Double, onResult: (String?) -> Unit) {
        val main = Handler(Looper.getMainLooper())
        if (!Geocoder.isPresent()) {
            onResult(null)
            return
        }
        val geocoder = Geocoder(context, Lang.locale(context))
        io.execute {
            val name = runCatching {
                @Suppress("DEPRECATION")
                val list = geocoder.getFromLocation(lat, lon, 1)
                list?.firstOrNull()?.let { it.locality ?: it.subAdminArea ?: it.adminArea }
            }.getOrNull()
            main.post { onResult(name) }
        }
    }
}
