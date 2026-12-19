package com.zikrtime.app.audio

import androidx.annotation.MainThread
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

/** Exactly one timer follows the service, including pauses, voice changes and verse loops.
 * There is no alarm, saved autoplay request, or wake lock of its own. */
internal object QuranSleepTimer {
    private val handler = Handler(Looper.getMainLooper())
    private val dueAt = MutableStateFlow<Long?>(null)
    val deadline = dueAt.asStateFlow()
    private val checkDue = Runnable { checkDeadline() }

    @MainThread
    fun schedule(minutes: Int) {
        check(Looper.myLooper() == Looper.getMainLooper())
        if (!QuranPlaybackService.hasActiveSession) return
        val now = SystemClock.elapsedRealtime()
        val end = QuranSleepClock.deadline(now, minutes) ?: return
        cancel()
        dueAt.value = end
        handler.postDelayed(checkDue, end - now)
    }

    /** The Handler uses uptime. Check elapsed time again when resuming from deep sleep. */
    fun checkDeadline() {
        val end = dueAt.value ?: return
        handler.removeCallbacks(checkDue)
        val left = QuranSleepClock.remaining(end, SystemClock.elapsedRealtime())
        if (left > 0) handler.postDelayed(checkDue, left)
        else {
            dueAt.value = null
            QuranPlaybackService.pauseForSleepTimer()
        }
    }

    /** A stale deadline must not pause a new explicit Play after the device wakes. */
    fun beforeExplicitPlay() {
        if (dueAt.value != null && QuranSleepClock.remaining(dueAt.value, SystemClock.elapsedRealtime()) == 0L) cancel()
    }

    @MainThread
    fun cancel() {
        handler.removeCallbacks(checkDue)
        dueAt.value = null
    }
}
