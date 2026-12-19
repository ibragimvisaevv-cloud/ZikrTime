package com.zikrtime.app.quiz

import android.content.SharedPreferences
import com.zikrtime.app.data.*
import java.io.File
import java.lang.reflect.Proxy
import java.time.LocalDate
import org.json.JSONObject
import org.junit.Test

/**
 * Runs in a disposable JVM. Only Android's SharedPreferences driver is replaced.
 * Real QuestionBank, LearningStore, Store and reward ledger are compiled from the checkout.
 * The parallel oracle reads the source JSON, not the value returned by the parser.
 */
class OfflineRegisterTest {
    private val out = File("build/bank-replay").apply { mkdirs() }
    private val languages = listOf("ru","en","az","kk","ky","tg","tr","uz")
    private val disk = linkedMapOf<String, Any?>()
    private val batch = linkedMapOf<String, Any?>()
    @Suppress("UNCHECKED_CAST")
    private val cache = Store.javaClass.getDeclaredField("cache").apply { isAccessible = true }
        .get(null) as MutableMap<String, Any?>
    private val preferences = Store.javaClass.getDeclaredField("prefs").apply { isAccessible = true }
    private fun installFixture() {
        val loader = javaClass.classLoader
        val editor = Proxy.newProxyInstance(loader, arrayOf(SharedPreferences.Editor::class.java)) { handle, m, args ->
            when {
                m.name.startsWith("put") -> { batch[args!![0] as String] = args[1]; handle }
                m.name == "apply" || m.name == "commit" -> {
                    disk.putAll(batch);batch.clear()
                    if (m.name=="apply") null else true
                }
                else -> error(m.name)
            }
        }
        val driver = Proxy.newProxyInstance(loader,arrayOf(SharedPreferences::class.java)) { _,m,_ ->
            check(m.name=="edit")
            editor
        }
        preferences.set(null,driver)
    }

    private fun coldRead() {
        check(batch.isEmpty())
        cache.clear()
        cache.putAll(disk)
    }
    private fun fixture(tag: String, qs: List<Question>): LearningSession {
        cache.clear()
        disk.clear()
        check(batch.isEmpty())
        check(qs.map { it.difficulty }.distinct().size==1)
        val session = LearningSession(tag,"normal",null,qs.map { it.id },qs.associate { it.id to it.contentVersion },
            stage="QUIZ",rewardDate=LocalDate.now().toString(),level=qs.first().difficulty)
        Store.putRaw("learning_level_v1",session.level.toString())
        Store.putRaw("learning_state_v1",JSONObject().put("schema",1).put("sessions",
            JSONObject().put("normal",LearningSessions.encode(session))).toString())
        check(LearningStore.session("normal")==session)
        return session
    }
    private fun evaluate(q: Question, pos: Int, raw: JSONObject, lang: String): String {
        val s=fixture("58-"+lang+"-"+q.id,listOf(q))
        val order=LearningStore.displayOrder(s,q)
        check(order.sorted()==listOf(0,1,2,3))
        val selected=order[pos]
        val expected=if(raw.getInt("answer")==selected) 1 else 0
        check(raw.getJSONArray("options").getString(selected)==q.options[selected])
        check(raw.getJSONArray("options").getString(raw.getInt("answer"))==q.correctOption)
        check(q.info==raw.getString("info") && q.info.isNotBlank())
        check(q.source.originalReference==raw.getJSONObject("source").getString("reference"))
        check(q.source.safeWebUrl!=null)
        val result=checkNotNull(LearningStore.answer(s.scope,q,selected,expectedSessionId=s.id))
        check(result.selected==selected && result.correctIds.size==expected)
        check(Store.totalAnswered==1 && Store.totalCorrect==expected && Store.categoryCorrect(q.category)==expected)
        val before=disk.toMap()
        val second=LearningStore.answer(s.scope,q,(selected+1)%4,expectedSessionId=s.id)
        check(second==result && before==disk)
        coldRead()
        val restored=checkNotNull(LearningStore.session(s.scope))
        check(restored==result && LearningStore.displayOrder(restored,q)==order)
        check(LearningSessions.readyToFinish(restored,3))
        val record=JSONObject(Store.getRaw("learning_state_v1")!!).getJSONObject("questions").getJSONObject(q.id)
        check(record.getLong("shown")>=record.getLong("at") && record.getLong("at")>0)
        check(record.getBoolean("ok")==(expected==1) && record.getLong("due")>record.getLong("at"))
        check(LearningStore.completeCurrent(s.scope,s.id)==0)
        check(Store.bonusMinutes()==0)
        return listOf(lang,q.id,order.joinToString(""),pos,selected,q.answerIndex,expected,Store.totalCorrect,Store.totalAnswered,Store.bonusMinutes(),"PASS","PASS","PASS").joinToString("\t")
    }
    private fun reward(qs: List<Question>,lang:String):String {
        var current=fixture("58-round-"+lang+"-"+qs.first().id,qs)
        for ((index,q) in qs.withIndex()) {
            val s=checkNotNull(LearningStore.answer(current.scope,q,q.answerIndex,expectedSessionId=current.id))
            check(s.correctIds.size==index+1)
            if (index<2) {
                check(!LearningSessions.readyToFinish(s,3))
                check(LearningStore.completeCurrent(s.scope,s.id)==0)
                val target = s.copy(index=index+1,selected=null)
                LearningStore.update(target,s)
                check(LearningStore.session(s.scope)==target)
                current=target
            } else {
                check(LearningSessions.readyToFinish(s,3))
                check(LearningStore.completeCurrent(s.scope,s.id)==10)
                check(Store.bonusMinutes()==10)
                coldRead()
                val saved=disk.toMap()
                check(LearningStore.completeCurrent(s.scope,s.id)==10)
                check(Store.bonusMinutes()==10 && saved==disk && Store.totalCorrect==3 && Store.totalAnswered==3)
            }
        }
        return listOf(lang,qs.first().difficulty,qs.joinToString("|"){it.id},Store.totalAnswered,Store.totalCorrect,Store.bonusMinutes(),"PASS").joinToString("\t")
    }
    @Test fun quiz() {
        val old=preferences.get(null)
        val oldCache=cache.toMap()
        try {
            installFixture()
            val choices=File(out,"choices.tsv").printWriter()
            val rewards=File(out,"rewards.tsv").printWriter()
            choices.println("lang\tid\torder\tslot\tcanonical\tanswer\texpected\tpoints\tanswers\tminutes\tdouble\tpersisted\texplanation")
            rewards.println("lang\tlevel\tids\tanswers\tpoints\tminutes\tpersisted")
            var n=0
            var rounds=0
            for(lang in languages) {
                val text=File("src/main/assets/quiz/$lang.json").readText()
                val bank=QuestionBank.parse(text)
                val raw=JSONObject(text).getJSONArray("questions")
                check(bank.questions.size==450 && raw.length()==450)
                for((index,q) in bank.questions.withIndex()) {
                    val original=raw.getJSONObject(index)
                    check(original.getString("id")==q.id && q.text==original.getString("q"))
                    for(pos in 0..3) {
                        choices.println(evaluate(q,pos,original,lang))
                        n++
                    }
                }
                for(level in 1..3) {
                    val pool=bank.questionsFor(null,level)
                    check(pool.size==150)
                    for(group in pool.chunked(3)) {
                        rewards.println(reward(group,lang))
                        rounds++
                    }
                }
                choices.flush();rewards.flush()
            }
            choices.close();rewards.close()
            check(n==14400 && rounds==1200)
        } finally {
            cache.clear()
            cache.putAll(oldCache)
            preferences.set(null,old)
        }
    }

    @Test fun remembrance() {
        val az=File(out,"azkar.tsv").printWriter()
        az.println("period\tposition\tid\tlang\ttitle\tmeaning\tarabic\tref\turl\ttarget\tprescribed\tcount")
        var data:String?=null
        val ledger=mutableListOf<String>()
        fun store()=AzkarSessions({data},{ data=it },{ledger+=it},{LocalDate.of(2026,12,19)})
        for(period in listOf("morning","evening")){
            store().start(period)
            val group=AzkarContent.items(period)
            check(group.distinctBy{it.id}.size==9)
            val lines=mutableListOf<String>()
            for((pos,item) in group.withIndex()){
                val s=store().reading(period)
                check(s.index==pos && s.marked==pos && s.count==0 && !store().finish(period,s))
                repeat(item.repetitions){i->
                    check(store().increment(period,s)==i+1)
                    check(store().reading(period).count==i+1)
                }
                check(store().increment(period,s)==null)
                val count=store().reading(period).count
                for(lang in languages){
                    val label=item.wording(lang)
                    check(label.title.isNotBlank() && label.meaning.isNotBlank() && item.arabic.isNotBlank())
                    val line=listOf(period,pos+1,item.id,lang,label.title,label.meaning,item.arabic,item.sourceLabel,item.sourceUrl,item.repetitions,item.countIsPrescribed,count)
                    lines.add(line.joinToString("\t"){it.toString().replace(Regex("[\\t\\r\\n]+")," ")})
                }
                store().move(period,s,pos+1)
            }
            val end=store().reading(period)
            check(group.sumOf { it.repetitions }==118)
            check(store().finish(period,end) && !store().finish(period,end))
            lines.forEach { az.println(it) }
        }
        check(ledger.size==2 && ledger.distinct().size==2)
        az.close()
    }
}
