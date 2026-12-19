package com.zikrtime.app.ui

import org.junit.Assert.*
import org.junit.Test

class RouteStatesTest {
    @Test fun popReplaceClearAndFreshQuizDoNotRetainOldBundles() {
        val states = RouteStates()
        val open = mutableSetOf<String>()
        fun route(vararg keys: String) {
            val current = setOf("tabs", *keys)
            open.addAll(current)
            states.reconcile(current) { assertTrue(open.remove(it)) }
            assertEquals(current, open)
        }
        route("1")
        route("1", "2-1")
        route("1", "2-2")
        route("1", "2-2", "3")
        route("1")
        route()
        repeat(10_000) {
            route("guide", "quran-$it")
            route("guide", "audio-$it")
            route("guide")
        }
        route()
        assertEquals(setOf("tabs"), open)
    }
}
