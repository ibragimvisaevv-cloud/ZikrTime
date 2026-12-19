package com.zikrtime.app.data

/** Old v1 generic tasbih positions do not point into this collection. */
object AzkarStore {
    private const val KEY = "azkar_reading_v2"
    internal val sessions = AzkarSessions(
        load = { Store.getRaw(KEY) },
        save = { Store.putRaw(KEY, it) },
        onComplete = { Store.recordMaterialCompleted(it) },
    )
    val pendingPeriod: String? get() = sessions.pendingPeriod
    val hasPending: Boolean get() = pendingPeriod != null
    val pendingIndex: Int get() = sessions.reading(pendingPeriod ?: "morning").index
    fun start(period: String) = sessions.start(period)
}
