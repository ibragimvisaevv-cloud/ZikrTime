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
    @Test fun zInteractive() {
        context.getSharedPreferences("quran_reading",Context.MODE_PRIVATE).edit().clear().commit()
        val progress = QuranProgress(context)
        val loc = QuranProgress.Location(2,255)
        val book=QuranContent.read { context.assets.open("quran/$it").use { s -> s.readBytes() } }
        var test=launch()
        var step="loading"
        try {
            await("index_list",20000)
            search("٢:٢٥٥")
            index("surah_2")
            pick("surah_2")
            verify(book.verses(2)[254])
            find("listen_here").assertIsDisplayed()
            record("DIRECT\t2:255\tar-ru")
            shot("selected_255")
            step="invalid jump"
            jump(2550)
            await("jump_error")
            find("ayah_input").performTextReplacement("255")
            pick("go")
            await("arabic_255")
            record("INPUT\t2550\trejected")
            step="whole"
            pick("read_mode")
            await("whole_255")
            find("whole_255").assertIsDisplayed()
            shot("whole_255")
            pick("fullscreen")
            await("exit_fullscreen")
            shot("full_255")
            pick("exit_fullscreen")
            pick("read_mode")
            await("arabic_255")
            record("MODE\twhole / full / verse\t2:255")
            step="bookmark"
            pick("bookmark_255")
            await("saved_indicator_255")
            check(loc in progress.bookmarks(book))
            check(progress.stop(book)==loc)
            pick("ayah_actions_255")
            await("note_open")
            pick("note_open")
            await("stop_note")
            find("stop_note").performTextReplacement("Тест 255")
            pick("stop_save")
            await("saved_note_preview_255")
            check(progress.note(loc)=="Тест 255")
            record("SAVE\tbookmark+note\t2:255")
            step="confirmations"
            pick("saved_note_preview_255")
            await("stop_note")
            find("stop_note").performTextReplacement("Новый текст")
            pick("note_close")
            await("note_keep")
            pick("note_keep")
            pick("stop_save")
            rule.waitUntil(5000) { progress.note(loc)=="Новый текст" }
            shot("bookmark_note")
            record("EDIT\tcancel-discard+update\t2:255")
            step="recreate"
            test.recreate()
            await("saved_note_preview_255",14000)
            check(progress.note(loc)=="Новый текст" && loc in progress.bookmarks(book))
            pick("surahs")
            await("index_list")
            index("personal_notes")
            pick("personal_notes")
            index("note_2_255")
            pick("note_2_255")
            await("saved_note_preview_255")
            pick("surahs")
            await("index_list")
            index("bookmarks")
            pick("bookmarks")
            index("saved_2_255")
            pick("saved_2_255")
            await("saved_note_preview_255")
            record("REOPEN\tnote / saved\t2:255")
            step="delete"
            pick("saved_note_preview_255")
            await("note_delete")
            pick("note_delete")
            await("note_delete_cancel")
            pick("note_delete_cancel")
            check(progress.note(loc)=="Новый текст")
            pick("note_delete")
            await("note_delete_confirm")
            pick("note_delete_confirm")
            rule.waitUntil(5000) { progress.note(loc).isEmpty() }
            check(loc in progress.bookmarks(book))
            pick("bookmark_255")
            rule.waitUntil(5000) { loc !in progress.bookmarks(book) }
            check(progress.stop(book)==null)
            record("DELETE\tnote and bookmark separately\t2:255")
            step="theme"
            pick("tools")
            rule.onNodeWithTag("reader_options",true).performClick()
            await("paper_dark")
            pick("paper_dark")
            check(progress.paperTheme=="dark")
            rule.onNodeWithTag("reader_scale",true).performSemanticsAction(androidx.compose.ui.semantics.SemanticsActions.SetProgress) { it(1.35f) }
            shot("paper_dark")
            inst.sendKeyDownUpSync(android.view.KeyEvent.KEYCODE_BACK)
            rule.waitUntil(5000) { !present("paper_dark") }
            shot("paper_dark_page")
            record("APPEARANCE\tdark\t135%")
            step="timer"
            pick("tools")
            await("timer_open")
            pick("timer_open")
            await("timer_minutes")
            find("timer_minutes").performTextReplacement("1200")
            pick("timer_start")
            rule.waitForIdle()
            check(progress.timer.remaining==0L)
            find("timer_minutes").performTextReplacement("1")
            pick("timer_start")
            await("timer_status")
            Thread.sleep(2500)
            pick("timer_status")
            await("timer_pause")
            pick("timer_pause")
            rule.waitUntil(5000) { progress.timer.paused }
            val left=progress.timer.remaining
            check(left in 1 until 60000L)
            Thread.sleep(1500)
            check(progress.timer.remaining==left)
            pick("timer_status")
            await("timer_pause")
            pick("timer_pause")
            rule.waitUntil(5000) { !progress.timer.paused }
            pick("timer_status")
            await("timer_cancel")
            pick("timer_cancel")
            rule.waitUntil(5000) { progress.timer.remaining==0L }
            record("TIMER\t1200 rejected / 1 minute / pause / resume / cancel\t$left")
            step="cold reading"
            test.close()
            test=launch()
            await("index_list",20000)
            index("continue")
            pick("continue")
            await("arabic_255")
            check(progress.paperTheme=="dark")
            record("CONTINUE\t2:255\tdark")
            record("INTERACTIVE\tOK")
        } catch(t: Throwable) {
            record("ERROR\t$step\t"+t.toString().take(360))
            shot("interactive_error")
            throw t
        } finally { test.close() }
    }
}
