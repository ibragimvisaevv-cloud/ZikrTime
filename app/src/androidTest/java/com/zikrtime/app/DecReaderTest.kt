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
    // The production sampler compares elapsedRealtime() while its coroutine runs on the
    // Compose dispatcher. Advance both clocks explicitly in an instrumentation test.
    fun settle(seconds:Int) {
        repeat(seconds+1) {
            Thread.sleep(1000)
            rule.mainClock.advanceTimeBy(1024)
            rule.waitForIdle()
        }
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
            settle(3)
            pick("timer_status")
            await("timer_pause")
            pick("timer_pause")
            rule.waitUntil(5000) { progress.timer.paused }
            val left=progress.timer.remaining
            record("PAUSE\t$left")
            check(left in 1 until 60000L)
            settle(1)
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
    @Test fun zGesturesAndHistory() {
        context.getSharedPreferences("quran_reading",Context.MODE_PRIVATE).edit().clear().commit()
        val progress = QuranProgress(context)
        val loc = QuranProgress.Location(1,1)
        val book = QuranContent.read { context.assets.open("quran/$it").use { s -> s.readBytes() } }
        val test=launch()
        var step="gesture-loading"
        try {
            await("index_list",20000)
            search("Аль-Фатиха")
            index("surah_1")
            pick("surah_1")
            verify(book.verses(1).first())
            step="rtl"
            val layouts=mutableListOf<androidx.compose.ui.text.TextLayoutResult>()
            find("arabic_1").performSemanticsAction(androidx.compose.ui.semantics.SemanticsActions.GetTextLayoutResult) { it(layouts) }
            val layout=layouts.first()
            check(layout.getParagraphDirection(0)==androidx.compose.ui.text.style.ResolvedTextDirection.Rtl)
            check(layout.layoutInput.text.text==book.verses(1).first().arabic)
            record("RTL\t1:1\t"+layout.lineCount)
            step="long-tap"
            find("translation_1").performScrollTo().performTouchInput { longClick(center, 700L) }
            await("personal_actions")
            pick("action_bookmark")
            rule.waitUntil(5000) { loc in progress.bookmarks(book) }
            await("saved_indicator_1")
            shot("long_press_bookmark")
            record("LONGPRESS\ttranslate 1:1\tbookmark")
            step="rotate"
            pick("tools")
            await("rotate")
            pick("rotate")
            rule.waitUntil(15000) { context.resources.configuration.orientation == android.content.res.Configuration.ORIENTATION_LANDSCAPE }
            await("saved_indicator_1",15000)
            shot("rotated")
            pick("tools")
            await("rotate")
            pick("rotate")
            rule.waitUntil(15000) { context.resources.configuration.orientation == android.content.res.Configuration.ORIENTATION_PORTRAIT }
            await("saved_indicator_1",15000)
            record("ROTATE\tlandscape portrait\tbookmark kept")
            step="quiet reading"
            pick("read_mode")
            await("whole_1")
            rule.runOnIdle { QuranStatistics.clear(); Store.personalProgressEnabled = true }
            find("whole_surah").performScrollToIndex(0)
            settle(4)
            pick("tools")
            await("statistics_open")
            val recent = rule.runOnIdle { QuranStatistics.history() }
            val duration=recent.days.values.sumOf { it.millis }
            check("1:1" in recent.uniqueVerses && duration in 1000L..10000L) { "duration $duration, ${recent.uniqueVerses}" }
            pick("statistics_open")
            await("stats_today_time")
            shot("stats")
            settle(2)
            val snapshot = rule.runOnIdle { QuranStatistics.history() }
            check(snapshot==recent)
            record("STATS\t$duration\t"+recent.uniqueVerses.joinToString()+"\tpaused in modal")
            inst.sendKeyDownUpSync(android.view.KeyEvent.KEYCODE_BACK)
            rule.waitUntil(5000) { !present("stats_today_time") }
            step="swipes"
            pick("surahs")
            await("index_list")
            search("2")
            index("surah_2")
            pick("surah_2")
            await("whole_1")
            rule.runOnIdle { QuranStatistics.clear() }
            repeat(3) { find("whole_surah").performTouchInput { swipeUp(durationMillis=120L) } }
            pick("surahs")
            await("index_list")
            val after=rule.runOnIdle { QuranStatistics.history() }
            check(after.uniqueVerses.isEmpty()) { after.uniqueVerses.toString() }
            record("FAST_SCROLL\t3 swipes + back\t0 ayahs")
            step="saved place"
            search("")
            index("bookmarks")
            pick("bookmarks")
            index("saved_1_1")
            pick("saved_1_1")
            await("whole_1")
            check(loc in progress.bookmarks(book))
            record("GESTURES\tOK")
        } catch(t: Throwable) {
            record("ERROR\t$step\t"+t.toString().take(360))
            shot("gesture_error")
            throw t
        } finally { test.close() }
    }
    @Test fun zExactLastVerse() {
        context.getSharedPreferences("quran_reading",Context.MODE_PRIVATE).edit().clear().commit()
        val progress = QuranProgress(context)
        val loc = QuranProgress.Location(114,6)
        val book = QuranContent.read { context.assets.open("quran/$it").use { s -> s.readBytes() } }
        val test=launch()
        try {
            await("index_list",20000)
            search("114:6")
            index("surah_114")
            pick("surah_114")
            verify(book.verses(114).last())
            settle(1)
            shot("exact_114_6")
            pick("quick_bookmark")
            rule.waitForIdle()
            record("LAST\t"+progress.stop(book)?.key)
            check(progress.stop(book)==loc)
            pick("read_mode")
            await("whole_6")
            shot("exact_whole_114_6")
            record("EDGE\tOK")
        } catch(t: Throwable) {
            record("ERROR\tshort last anchor\t"+t.toString().take(360))
            shot("anchor_error")
            throw t
        } finally { test.close() }
    }
}
