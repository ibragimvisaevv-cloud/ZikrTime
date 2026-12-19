package com.zikrtime.app.audio

import android.accessibilityservice.AccessibilityServiceInfo
import android.content.Intent
import android.os.Bundle
import android.os.SystemClock
import android.util.Log
import android.view.accessibility.AccessibilityNodeInfo as Node
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.zikrtime.app.MainActivity
import com.zikrtime.app.data.QuranIndexSearch
import com.zikrtime.app.data.QuranRepository
import kotlinx.coroutines.runBlocking
import org.junit.Test
import org.junit.runner.RunWith

/** Fresh visible accessibility nodes only. No interaction with media, hardware or network. */
@RunWith(AndroidJUnit4::class)
class AudioSearchOnly {
    private val kit = InstrumentationRegistry.getInstrumentation()
    private val context = kit.targetContext
    private val automation = kit.uiAutomation
    private var launcherAlerts = 0
    private var lastOwner = "initial"
    private val row = Regex("audio_track_([0-9]+)")
    private fun now() = SystemClock.elapsedRealtime()
    private fun log(value: String) = Log.i("SearchCheck", value)

    private fun snapshot(): List<Node> {
        val root = automation.rootInActiveWindow ?: return emptyList()
        val out = ArrayList<Node>()
        fun walk(n: Node) {
            out.add(n)
            for (i in 0 until n.childCount) n.getChild(i)?.let { walk(it) }
        }
        walk(root)
        val owner = root.packageName.toString()
        if (owner != lastOwner) {
            log("WINDOW|"+owner)
            lastOwner = owner
        }
        val close = out.firstOrNull { it.viewIdResourceName=="android:id/aerr_close" }
        val wait = out.firstOrNull { it.viewIdResourceName=="android:id/aerr_wait" }
        if (close!=null || wait!=null) {
            val title=out.firstOrNull { it.viewIdResourceName=="android:id/alertTitle" }?.text?.toString().orEmpty()
            val launcher=title.contains("Pixel Launcher",true) || title.contains("Nexus Launcher",true) || title.contains("Launcher3",true)
            log("ALERT|title="+title+"|launcher="+launcher)
            check(launcher) { "Unexpected unresponsive process: "+title }
            launcherAlerts++
            check(launcherAlerts<=8)
            check((close ?: wait!!).performAction(Node.ACTION_CLICK))
            Thread.sleep(800)
            return emptyList()
        }
        if (owner!=context.packageName) return emptyList()
        return out.filter { it.isVisibleToUser }
    }

    private fun tracks(nodes: List<Node>) = nodes.mapNotNull {
        row.matchEntire(it.viewIdResourceName.orEmpty())?.groupValues?.get(1)?.toInt()
    }
    private fun field(nodes: List<Node>) = nodes.firstOrNull {
        it.viewIdResourceName=="audio_search" && it.isEditable
    } ?: nodes.firstOrNull { it.isEditable || it.className=="android.widget.EditText" }
    private fun findField(maxMs: Long): Node {
        val begin=now()
        var lastScroll = begin
        var info = ""
        while (now()-begin<maxMs) {
            val nodes=snapshot()
            val field=field(nodes)
            if (field!=null) return field
            val list=nodes.firstOrNull { it.viewIdResourceName=="audio_list" }
            if (list!=null && now()-lastScroll>1200) {
                val rows=tracks(nodes)
                val up=rows.isNotEmpty()
                info=nodes.mapNotNull { it.viewIdResourceName }.take(18).joinToString(",")
                log("SCROLL|up="+up+"|ids="+info)
                list.performAction(if (up) Node.ACTION_SCROLL_BACKWARD else Node.ACTION_SCROLL_FORWARD)
                lastScroll=now()
            }
            Thread.sleep(240)
        }
        error("audio_search unavailable: owner="+lastOwner+" ids="+info)
    }

    private fun checkQuery(query:String,target:Int) {
        val args=Bundle().apply { putCharSequence(Node.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,query) }
        var previous=""
        for (retry in 1..3) {
            val input=findField(14000L)
            val ok=input.performAction(Node.ACTION_SET_TEXT,args)
            log("INPUT|"+query+"|attempt="+retry+"|accepted="+ok)
            if (!ok) { Thread.sleep(350);continue }
            val begin=now()
            var consecutive=0
            var scrolled=false
            while (now()-begin<8500L) {
                Thread.sleep(360)
                val nodes=snapshot()
                val contents=field(nodes)?.text?.toString().orEmpty()
                val active=tracks(nodes)
                val detail="field="+contents.take(35)+"|tracks="+active
                if (detail!=previous) {
                    log("OBSERVE|"+query+"|"+detail)
                    previous=detail
                }
                if (contents.contains(query) && active==listOf(target)) {
                    consecutive++
                    if (consecutive==2) return
                } else consecutive=0
                if (!scrolled && contents.contains(query) && active.isEmpty() && now()-begin>2400) {
                    nodes.firstOrNull { it.viewIdResourceName=="audio_list" }?.performAction(Node.ACTION_SCROLL_FORWARD)
                    scrolled=true
                }
            }
        }
        error("Expected only "+target+" for "+query+", saw "+previous)
    }

    @Test fun sixQueries() {
        val config = automation.serviceInfo
        config.flags = config.flags or AccessibilityServiceInfo.FLAG_REPORT_VIEW_IDS
        automation.serviceInfo=config
        repeat(5) { snapshot(); Thread.sleep(300) }
        val intent=Intent(context, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
            .putExtra("qa_onboarded",true).putExtra("qa_screen","quran_audio").putExtra("qa_surah",1)
        kit.startActivitySync(intent)
        val all=runBlocking { QuranRepository.load(context).surahs }
        check(all.size==114)
        log("AUDIO_CATALOG|"+all.size)
        val errors=mutableListOf<String>()
        val cases=listOf("Ясин" to 36,"٣٦" to 36,"Я Син" to 36,"Yaseen" to 36,"يس" to 36,"114" to 114)
        for ((query,expected) in cases) {
            val t=now()
            val filtered=QuranIndexSearch.filter(all,query).map { it.id }
            try {
                check(filtered==listOf(expected)) { "catalog: "+filtered }
                checkQuery(query,expected)
                log("SEARCH|PASS|"+query+"|"+expected+"|"+filtered+"|"+(now()-t))
            } catch (e:Exception) {
                errors.add(query)
                log("SEARCH|FAIL|"+query+"|"+expected+"|"+filtered+"|"+e.toString().take(400))
            }
        }
        log("SUMMARY|launcherAlerts="+launcherAlerts+"|failed="+errors)
        check(errors.isEmpty()) { "Search checks failed for "+errors }
    }
}
