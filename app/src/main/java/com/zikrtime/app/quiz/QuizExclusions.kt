package com.zikrtime.app.quiz

/**
 * Withdraw the same ID in every language and round type. Keep a reason and a source
 * here when a question is demonstrably ambiguous or incorrect. A missing link alone
 * is not a reason to withdraw it. Restoring an unchanged item keeps its history.
 */
internal object QuizExclusions {
    val reasons: Map<String, String> = mapOf(
    )
}
