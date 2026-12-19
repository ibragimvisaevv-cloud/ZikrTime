package com.zikrtime.audit

import android.graphics.Bitmap
import android.util.Log
import android.content.Context
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.zikrtime.app.MainActivity
import com.zikrtime.app.R
import com.zikrtime.app.data.Store
import com.zikrtime.app.i18n.Lang
import com.zikrtime.app.quiz.*
import com.zikrtime.app.ui.Nav
import com.zikrtime.app.ui.Tab
import com.zikrtime.app.screentime.BlockActivity
import com.zikrtime.app.screentime.BlockReason
import org.json.JSONObject
import org.junit.*
import org.junit.runner.RunWith
import java.io.File
import java.time.LocalDate

/** ONLY in the CI test APK. The production quiz, navigation, storage and scoring are unmodified. */
@RunWith(AndroidJUnit4::class)
class QuizUiTest {
    @get:Rule val ui = createAndroidComposeRule<MainActivity>()
    private val language = checkNotNull(InstrumentationRegistry.getArguments().getString("quiz_locale")).also {
        check(it in setOf("az","en","kk","ky","tg","tr","uz"))
    }
    private val app get() = InstrumentationRegistry.getInstrumentation().targetContext
    private val evidence get() = File(app.filesDir, "quizproof").apply { mkdirs() }
    private lateinit var bank: QuizBank
    private val ids=listOf("fiqh_adhan","fiqh_daily_prayers","fiqh_eid_fitr","fiqh_fajr_rakats","fiqh_first_qibla","fiqh_four_rakats","fiqh_hajj_month","fiqh_jumuah","fiqh_maghrib_rakats","fiqh_pillars_iman","fiqh_pillars_islam","fiqh_qadr","fiqh_qibla","fiqh_ramadan_number","fiqh_sai","fiqh_suhoor","fiqh_tawaf","fiqh_tayammum","fiqh_wudu","fiqh_zakat","fiqh_zakat_fitr","fiqh_zamzam","l3x_waiting_proposal_contract","l3x_will_reconciliation","prophet_adam","prophet_ayyub","prophet_count","seerah_mother","seerah_nurse","seerah_birthplace","seerah_hijra","seerah_companion_hijra","seerah_muezzin","seerah_first_caliph","arabic_subhanallah","arabic_alhamdulillah","arabic_allahuakbar","arabic_niyyah","l3_musa_helper_purpose","l3_gift_response","l3_midian_contract","l3n_caravan_discovery","l3n_prison_dreams","l3n_king_dream_pair","l3n_returned_goods","l3n_fear_comparison","l3n_flood_commands","prophet_nuh","prophet_kaaba","prophet_yunus","prophet_tawrat","prophet_zabur","prophet_injil","prophet_suleyman","prophet_yaqub","prophet_yusuf_well","prophet_harun","prophet_yahya","prophet_last","seerah_khadija","seerah_age40","seerah_mission_years","seerah_calendar","seerah_isra","seerah_badr","seerah_grave","arabic_inshaallah","arabic_astaghfirullah","arabic_sabr","arabic_shukr","arabic_barakah","arabic_islam","l3n_largest_spared","quran_suras","quran_first_sura","quran_longest","quran_shortest","quran_month","quran_jibril","quran_hira","quran_iqra","quran_kursi_sura","quran_greatest_ayah","quran_no_basmala","quran_two_basmala","quran_third","quran_maryam","quran_fatiha_ayat","ayah_ikhlas","ayah_fatiha_2","ayah_fatiha_5","ayah_asr","ayah_falaq","ayah_nas","ayah_kawthar","l2x_mustard_hidden_locations","l3_barrier_help","l2x_words_and_deeds_rise","l3n_ancestry_argument","l1x_hud_aad","l3_hiring_qualities")
    private lateinit var linkLabel:String
    private lateinit var promptCorrect:String
    private lateinit var promptWrong:String
    private lateinit var formatWrong:String
    private val nav:Nav get() = MainActivity::class.java.getDeclaredField("nav").apply { isAccessible=true }.get(ui.activity) as Nav
    private fun tag(id:String) = ui.onNodeWithTag(id,useUnmergedTree=true)
    private fun label(txt:String) = ui.onNodeWithText(txt,useUnmergedTree=true)
    private fun tap(id:String) { tag(id).performScrollTo().assertIsDisplayed().performTouchInput { click() }; ui.waitForIdle() }
    private fun snap(name:String) {
        val b = InstrumentationRegistry.getInstrumentation().uiAutomation.takeScreenshot() ?: error("null screenshot")
        File(evidence,"$name.jpg").outputStream().use { out -> check(b.compress(Bitmap.CompressFormat.JPEG,87,out)) }
        b.recycle()
    }
    private fun write(name:String,vararg fields:Any?) {
        val text = fields.joinToString("\t") { it.toString().replace('\t',' ').replace('\r',' ').replace('\n',' ').take(290) }
        File(evidence,"$name.tsv").appendText(text+"\n")
        Log.i("QuizProof", "$name $text")
    }
    @Before fun init() {
        check(app.checkSelfPermission("android.permission.INTERNET")==android.content.pm.PackageManager.PERMISSION_DENIED)
        app.getSharedPreferences("zikrtime",Context.MODE_PRIVATE).edit().putString("language",language).commit()
        ui.runOnIdle {
            nav.tab=Tab.KNOWLEDGE
            Store.onlineTimes=false
            Store.guideDismissed=true
            Store.onboarded=true
            Store.personalProgressEnabled=true
            Store.blockingEnabled=false
            LearningStore.selectLevel(KnowledgeLevel.BEGINNER)
        }
        ui.activityRule.scenario.recreate()
        ui.waitForIdle()
        ui.runOnIdle {
            check(Lang.content(ui.activity)==language)
            bank=QuestionBank.load(ui.activity)
            linkLabel=ui.activity.getString(R.string.source_open_link)
            promptCorrect=ui.activity.getString(R.string.quiz_correct)
            promptWrong=ui.activity.getString(R.string.quiz_wrong)
            formatWrong=ui.activity.getString(R.string.quiz_correct_answer)
        }
        check(ids.distinct().size==101 && bank.questions.map{it.id}.containsAll(ids))
        check(bank.questions.filter{it.id in ids}.all{!it.source.originalReference.isNullOrBlank() && it.source.safeWebUrl!=null})
        write("info",android.os.Build.VERSION.SDK_INT, Lang.content(ui.activity), bank.questions.size, ids.size, LocalDate.now())
    }
    private fun inject(scope:String, pool:List<Question>, key:String, stage:String="QUIZ",category:String?=null) {
        ui.runOnIdle { nav.stack.clear() }; ui.waitForIdle()
        val level=pool.first().difficulty
        check(pool.all{it.difficulty==level && (category==null || category==it.category)})
        val round=LearningSession("audit-$key",scope,category,pool.map{it.id},pool.associate{it.id to it.contentVersion},
            stage,rewardDate=LocalDate.now().toString(),level=level)
        ui.runOnIdle {
            LearningStore.selectLevel(KnowledgeLevel.fromId(level)!!)
            val rec=JSONObject(Store.getRaw("learning_state_v1")?:"{}")
            val sessions=rec.optJSONObject("sessions")?:JSONObject()
            sessions.put(scope,LearningSessions.encode(round))
            rec.put("sessions",sessions)
            Store.putRaw("learning_state_v1",rec.toString())
            nav.stack.clear()
            when(scope) {
                "normal" -> nav.startQuiz(category)
                "review" -> nav.startReview()
                "training" -> nav.startTraining(category)
            }
        }
        ui.waitForIdle()
    }
    private fun state(scope:String):LearningSession = ui.runOnIdle { checkNotNull(LearningStore.session(scope)) }
    private fun stats() = ui.runOnIdle { listOf(Store.totalAnswered,Store.totalCorrect,Store.bonusMinutes()) }
    private fun showText(txt:String) = label(txt).performScrollTo().assertIsDisplayed()
    private fun answer(scope:String,q:Question,good:Boolean,recreate:Boolean,photo:String):List<Any> {
        val s=state(scope)
        check(s.stage=="QUIZ" && s.questionIds[s.index]==q.id && s.selected==null)
        val before=stats()
        val order=LearningStore.displayOrder(s,q)
        val pick=if(good)q.answerIndex else (q.answerIndex+1)%q.options.size
        val slot=order.indexOf(pick)
        tag("learning_question").performScrollTo().assertIsDisplayed().assertTextEquals(q.text)
        if(q.arabic!=null) showText(q.arabic!!)
        for ((pos,canonical) in order.withIndex()) {
            ui.onNode(hasText(q.options[canonical]) and hasAnyAncestor(hasTestTag("learning_answer_$pos")),
                useUnmergedTree=true).assertExists()
        }
        if(photo.isNotEmpty()) snap(photo+"-prompt")
        val tagId="learning_answer_$slot"
        tap(tagId)
        val a=state(scope)
        check(a.selected==pick && (q.id in a.correctIds)==good)
        val result=stats()
        check(result[0]-before[0]==1 && result[1]-before[1]==(if(good)1 else 0) && result[2]==before[2])
        // An actual second finger tap on the already selected answer must be inert.
        tap(tagId)
        check(state(scope)==a && stats()==result)
        tag("learning_feedback").assertExists()
        showText(if(good)promptCorrect else promptWrong)
        if(!good)showText(String.format(formatWrong,q.correctOption))
        showText(q.info)
        if(recreate){
            ui.activityRule.scenario.recreate()
            ui.waitForIdle()
            check(state(scope)==a && stats()==result)
            check(order==LearningStore.displayOrder(state(scope),q))
            tag("learning_question").assertTextEquals(q.text)
            showText(q.info)
        }
        if(photo.isNotEmpty()) snap(photo+"-feedback")
        q.source.originalReference?.takeIf{it.isNotBlank()}?.let{showText(it)}
        if(q.source.safeWebUrl!=null) {
            ui.onNode(hasText(linkLabel) and hasClickAction()).performScrollTo().assertIsDisplayed()
            if(photo.isNotEmpty()) snap(photo+"-source")
        }
        return listOf(slot,pick,order.joinToString(""),result[0]-before[0],result[1]-before[1],result[2]-before[2],q.info.length,q.source.originalReference.orEmpty())
    }

    @Test fun correctedQuestions(){
        write("items","id","lang","level","topic","expectedPoint","slot","canonical","order","answersDelta","pointsDelta","minutesDelta","infoChars","reference","doubleTap","recreate","finish","status","error")
        var fail=0
        for((i,id) in ids.withIndex()){
            val q=bank.questions.single{it.id==id}
            for(good in listOf(true,false)){
                val point=if(good)1 else 0
                val key="item-${i}-$point"
                try{
                    inject("normal",listOf(q),key,category=q.category)
                    val evidence=answer("normal",q,good,good,if(good)id else "")
                    tap("learning_finish")
                    val end=state("normal")
                    check(end.stage=="RESULT" && end.addedMinutes==0 && end.id=="audit-$key")
                    write("items",id,language,q.difficulty,q.category,point,*evidence.toTypedArray(),"PASS",if(good)"PASS" else "not_run","PASS","PASS","")
                }catch(e:Throwable){
                    fail++
                    write("items",id,language,q.difficulty,q.category,point,"","","","","","","","","","","","FAIL",e.message)
                    Log.e("QuizProof","failed $id $good",e)
                    runCatching { snap(key+"-error") }
                    if(fail==5) throw e
                }
            }
        }
        check(fail==0){"failed=$fail"}
    }

    private fun pass(scope:String, ids:List<String>, expectedMinutes:Int, key:String){
        val initial=stats()
        for((i,id) in ids.withIndex()){
            val question=bank.questions.single{it.id==id}
            val good=scope!="training" || i>0
            answer(scope,question,good,i==0 && scope!="blocking",if(i==0) "flow-$key" else "")
            tap(if(i==ids.lastIndex)"learning_finish" else "learning_next")
        }
        val end=state(scope)
        val final=stats()
        check(end.stage=="RESULT" && end.addedMinutes==expectedMinutes && final[2]-initial[2]==expectedMinutes)
        check(final[0]-initial[0]==ids.size)
        val points=ids.size-(if(scope=="training")1 else 0)
        check(final[1]-initial[1]==points)
        snap("flow-$key-result")
        write("rounds",scope,key,ids.joinToString("|"),final[0]-initial[0],final[1]-initial[1],final[2]-initial[2],end.stage,"PASS")
    }
    @Test fun allFlows(){
        write("rounds","scope","scenario","ids","answered","points","minutes","stage","status")
        ui.runOnIdle {
            nav.stack.clear()
            nav.tab=Tab.KNOWLEDGE
            LearningStore.clearSession("normal")
            LearningStore.selectLevel(KnowledgeLevel.BEGINNER)
        }
        tap("learning_start")
        tap("learning_skip")
        val natural=state("normal").questionIds.take(3)
        pass("normal",natural,10,"ordinary")
        val fresh=bank.questions.filter{it.difficulty==1 && it.id !in natural && it.category=="quran"}
        val cards=fresh.take(3)
        inject("normal",cards,"prepare","ASK","quran")
        tap("learning_read")
        for((n,q) in cards.withIndex()){
            showText(q.info)
            if(n==1) {
                snap("card-before-recreate")
                ui.activityRule.scenario.recreate();ui.waitForIdle()
                check(state("normal").cardIndex==n)
                showText(q.info)
            }
            tap(if(n==cards.lastIndex)"learning_card_quiz" else "learning_card_next")
        }
        pass("normal",cards.map{it.id},10,"topic-cards")
        // A second round of the same three questions must not pay twice.
        inject("normal",cards,"prepare-repeat","QUIZ","quran")
        pass("normal",cards.map{it.id},0,"replay")
        val review=fresh.drop(3).take(3)
        inject("review",review,"due-review")
        pass("review",review.map{it.id},0,"review")
        val train=fresh.drop(6).take(3)
        inject("training",train,"training")
        pass("training",train.map{it.id},0,"training")
        val block=fresh.drop(9).take(3)
        inject("blocking",block,"blocking")
        val button=ui.activity.getString(R.string.block_quiz_button,3,10)
        val start=BlockActivity.intent(ui.activity,BlockReason.LimitReached(42,40))
        val blocked=InstrumentationRegistry.getInstrumentation().startActivitySync(start)
        try{
            ui.waitForIdle()
            showText(button).performTouchInput { click() }
            ui.waitForIdle()
            pass("blocking", block.map{it.id},10,"blocking-preview")
        }finally{
            InstrumentationRegistry.getInstrumentation().runOnMainSync{blocked.finish()}
        }
    }
}
