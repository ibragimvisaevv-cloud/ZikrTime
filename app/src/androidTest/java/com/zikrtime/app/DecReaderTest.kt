package com.zikrtime.app

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.util.Log
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.zikrtime.app.data.*
import java.io.File
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class DecReaderTest {
    @get:Rule val rule = createEmptyComposeRule()
    val inst get() = InstrumentationRegistry.getInstrumentation()
    val context get() = inst.targetContext
    val out get() = File(context.getExternalFilesDir(null),"audit").apply { mkdirs() }
    fun shot(name: String) {
        rule.waitForIdle()
        Thread.sleep(200)
        val image = inst.uiAutomation.takeScreenshot() ?: error("No image")
        File(out,"$name.png").outputStream().use { image.compress(Bitmap.CompressFormat.PNG,100,it) }
        image.recycle()
    }
    fun record(line: String) {
        Log.i("DecReader",line)
        File(out,"observed.tsv").appendText(line+"\n")
    }
    fun launch() = ActivityScenario.launch<MainActivity>(Intent(context, MainActivity::class.java)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        .putExtra("qa_screen","quran").putExtra("qa_lang","ru").putExtra("qa_onboarded",true))
    fun find(tag:String) = rule.onNodeWithTag("quran_"+tag, useUnmergedTree = true)
    fun present(tag:String) = rule.onAllNodesWithTag("quran_"+tag,true).fetchSemanticsNodes().isNotEmpty()
    fun await(tag:String, millis:Long=8000) {
        rule.waitUntil(millis) { present(tag) }
    }
    fun pick(tag:String) { find(tag).performClick() }
    fun index(tag:String) {
        find("index_list").performScrollToNode(hasTestTag("quran_"+tag))
        find(tag).assertIsDisplayed()
    }
    fun search(query:String) {
        index("search")
        find("search").performTextReplacement(query)
        rule.waitForIdle()
    }
    fun verify(verse:QuranAyah) {
        val n=verse.number
        await("arabic_$n")
        find("arabic_$n").assertIsDisplayed().assertTextEquals(verse.arabic)
        find("translation_$n").assertTextEquals(verse.translation)
    }
    fun jump(n:Int) {
        pick("tools")
        await("jump_open")
        pick("jump_open")
        await("ayah_input")
        find("ayah_input").performTextReplacement(n.toString())
        pick("go")
    }
    @Test fun allChapters() {
        context.getSharedPreferences("quran_reading",Context.MODE_PRIVATE).edit().clear().commit()
        val book=QuranContent.read { context.assets.open("quran/$it").use { s -> s.readBytes() } }
        val test=launch()
        var step="loading"
        try {
            await("index_list",20000)
            shot("index")
            search("Ясин")
            record("search\tЯсин\t"+present("surah_36"))
            search("2:255")
            record("search\t2:255\t"+present("surah_2"))
            search("Аль-Фатиха")
            record("search\tАль-Фатиха\t"+present("surah_1"))
            for (s in book.surahs) {
                val id=s.id
                val count=s.ayahCount
                step="SURAH_$id"
                search(id.toString())
                index("surah_$id")
                pick("surah_$id")
                val verses=book.verses(id)
                verify(verses.first())
                if (id in setOf(1,2,9,36,55,96,108,114)) shot("first_$id")
                if (id==1) record("playbutton\t"+present("listen_here"))
                jump(count)
                verify(verses.last())
                if (id in setOf(1,2,9,36,55,96,108,114)) shot("last_$id")
                pick("surahs")
                await("index_list")
                record("SURAH\t$id\t$count\tfirst-ar-ru\tlast-ar-ru\treturn")
            }
            record("COMPLETE\t114")
        } catch(t:Throwable) {
            record("ERROR\t$step\t"+t.toString().take(380))
            shot("error")
            throw t
        } finally { test.close() }
    }
}
