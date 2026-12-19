package com.zikrtime.app.ui

/** Coordinates SaveableStateHolder eviction without saving a second copy of the stack. */
internal class RouteStates {
    private var retained: Set<String> = emptySet()

    fun reconcile(live: Set<String>, drop: (String) -> Unit) {
        retained.forEach { if (it !in live) drop(it) }
        retained = live.toSet()
    }
}
