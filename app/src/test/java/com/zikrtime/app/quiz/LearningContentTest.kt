package com.zikrtime.app.quiz

import org.junit.Assert.*
import org.junit.Test
import java.io.File

class LearningContentTest {
    @Test fun allLocalesShareLearningIdentityWithoutInventedReviewEvidence() {
        val langs=listOf("ru","en","uz","tg","kk","ky","az","tr")
        val master=QuestionBank.parse(File("src/main/assets/quiz/ru.json").readText())
        for(lang in langs) {
            val bank=QuestionBank.parse(File("src/main/assets/quiz/$lang.json").readText())
            assertEquals(master.questions.map { it.id to it.contentVersion },bank.questions.map { it.id to it.contentVersion })
            assertEquals(master.sourceQuestions.map { it.id }, bank.sourceQuestions.map { it.id })
            assertEquals(450, bank.sourceQuestions.size)
            assertTrue(QuizExclusions.reasons.keys.all { id -> bank.sourceQuestions.any { it.id == id } })
            assertTrue(QuizExclusions.reasons.values.none { it.isBlank() })
            assertTrue(bank.questions.none { it.excluded || it.id in QuizExclusions.reasons })
            for (level in 1..3) assertEquals(150, bank.sourceQuestions.count { it.difficulty == level })
            val additions = bank.sourceQuestions.filter { it.id.matches(Regex("l[123][xn]?_.*")) }
            assertEquals(367, additions.size)
            additions.forEach {
                assertFalse("$lang/${it.id}: source reference", it.source.originalReference.isNullOrBlank())
                assertNotNull("$lang/${it.id}: source link", it.source.safeWebUrl)
            }
            bank.sourceQuestions.forEach {
                assertNull("No documented review exists: $lang/${it.id}",it.source.reviewedOriginal)
                assertNull("No documented translation review exists: $lang/${it.id}",it.source.reviewedTranslation)
                assertEquals(it.contentVersion,it.source.contentVersion)
            }
        }
    }
}
