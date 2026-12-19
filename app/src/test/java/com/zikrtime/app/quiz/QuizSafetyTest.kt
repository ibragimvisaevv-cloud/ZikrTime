package com.zikrtime.app.quiz

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import kotlin.random.Random

class QuizSafetyTest {
    private val sample = """{"id":"one","cat":"topic","q":"Question","options":["A","B","C","D"],"answer":1}"""
    private fun parsed(vararg questions: String) = QuestionBank.parse(
        """{"categories":[{"id":"topic","name":"Topic"}],"questions":[${questions.joinToString(",")}]}"""
    )
    private val valid = parsed(sample).questions.single()
    private fun session(ids: List<String> = listOf("one", "two", "three", "four")) = LearningSession(
        "round","normal","topic",ids,ids.associateWith { 1 },"QUIZ",rewardDate="2026-12-19",level=1
    )

    @Test fun noSilentFirstOptionOrAmbiguousQuestions() {
        for (invalid in listOf(
            sample.replace(""","answer":1""",""),
            sample.replace("1}","-1}"),
            sample.replace("1}","4}"),
            sample.replace("1}","1.5}"),
            sample.replace("\"B\"","\"  a \""),
            sample.replace("\"B\"","null"),
            sample.replace("\"B\"","\" \""),
            sample.replace("\"B\",",""),
            sample.replace("\"one\"","\"\"")
        )) {
            val b = parsed(invalid,sample.replace("one","kept"))
            assertEquals(invalid,listOf("kept"),b.questions.map { it.id })
        }
        assertTrue(parsed(sample,sample.replace("1}","2}")).questions.isEmpty())
    }

    @Test fun withdrawalKeepsUnchangedHistoryAcrossEveryPath() {
        val old = parsed(sample,sample.replace("one","two"))
        val b = parsed(JSONObject(sample).put("excluded",true).toString(), sample.replace("one","two"))
        assertEquals(2,b.sourceQuestions.size)
        assertEquals(listOf("two"),b.questions.map { it.id })
        assertEquals(listOf("two"),QuestionBank.roundOrder(b,null,emptyList(),Random(3)).map { it.id })
        val stored = mapOf("one" to LearningState(lastAnswerAt=1,lastCorrect=false,nextReviewAt=10))
        assertTrue(WeakTopicPolicy.trainingIds(b,stored,1,now=100).isEmpty())
        assertTrue(LearningPolicy.dueIds(stored,b.questions.associate { it.id to it.contentVersion },100).isEmpty())
        val s = session(listOf("one","two")).copy(selected=1, correctIds=setOf("one"))
        val active = LearningSessions.validated(s,b,KnowledgeLevel.BEGINNER)!!
        assertEquals(listOf("two"),active.questionIds)
        assertNull(active.selected)
        assertTrue(active.correctIds.isEmpty())
        assertEquals(listOf("one"),WeakTopicPolicy.trainingIds(old,stored,1,now=100))
        val done = s.copy(stage="RESULT",addedMinutes=10)
        assertEquals(10,LearningSessions.validated(done,b,KnowledgeLevel.BEGINNER)!!.addedMinutes)
    }

    @Test fun restoredScoresCannotIncludeUnansweredOrWrongChoices() {
        val s = session()
        val b = QuizBank(listOf("topic" to "Topic"),s.questionIds.map { valid.copy(id=it) })
        fun credits(sel: Int?) = LearningSessions.validated(
            s.copy(index=1, selected=sel, correctIds=s.questionIds.toSet()),b,KnowledgeLevel.BEGINNER
        )!!.correctIds
        assertEquals(setOf("one"),credits(null))
        assertEquals(setOf("one"),credits(2))
        assertEquals(setOf("one","two"),credits(1))
        for ((key,value) in listOf("index" to 4, "index" to -1, "id" to "", "selected" to 4)) {
            assertNull(LearningSessions.decode(LearningSessions.encode(s).put(key,value),s.scope))
        }
    }

    @Test fun finishingNeedsLastAnswerOrActualTarget() {
        val s = session()
        val partial = s.copy(index=1,selected=1,correctIds=s.questionIds.toSet())
        assertFalse(LearningSessions.readyToFinish(partial,3))
        val success = s.copy(index=2,selected=1,correctIds=s.questionIds.take(3).toSet())
        assertTrue(LearningSessions.readyToFinish(success,3))
        assertTrue(LearningSessions.readyToFinish(success.copy(scope="blocking"),3))
        assertFalse(LearningSessions.readyToFinish(success.copy(selected=null),3))
        for(scope in listOf("review","training")){
            assertFalse(LearningSessions.readyToFinish(success.copy(scope=scope),3))
            assertTrue(LearningSessions.readyToFinish(success.copy(scope=scope,index=3),3))
        }
    }
}
