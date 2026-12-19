@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package com.zikrtime.app.audio

import android.content.*
import android.media.*
import android.os.SystemClock
import android.util.Log
import android.graphics.Bitmap
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.*
import com.zikrtime.app.MainActivity
import com.zikrtime.app.prayer.AdhanSound
import java.io.File
import java.util.concurrent.FutureTask
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AudioDeviceTest {
    private val kit = InstrumentationRegistry.getInstrumentation()
    private val context = kit.targetContext
    private val device = UiDevice.getInstance(kit)
    private val screen = File(context.getExternalFilesDir(null), "proofs").apply { mkdirs() }
    private val player = QuranAudioPlayer
    private val service = QuranPlaybackService
    private val repository = QuranAudioRepository
    private fun <T> ui(block: () -> T): T {
        val task = FutureTask<T> { block() }
        kit.runOnMainSync(task)
        return task.get()
    }
    private fun print(line: String) = Log.i("AudioProbe", line)
    private fun now() = SystemClock.elapsedRealtime()
    private fun waitFor(max: Long = 6000, condition: () -> Boolean) {
        val start = now()
        while (!condition()) {
            if (now()-start >= max) error("timeout " + snap())
            Thread.sleep(35L)
        }
    }
    private fun snap() = ui { service.snapshot() ?: player.snapshot() }
    private fun expect(max: Long = 6000, test: (QuranPlaybackState) -> Boolean) = waitFor(max) { test(snap()) }
    private fun runStep(id: String, action: () -> Unit): Boolean {
        val start = now()
        return try {
            action()
            val s = snap()
            print("PROBE|$id|PASS|" + (now()-start) + "|"+ listOf(s.reciterId,s.surahId,s.ayah,s.positionMs,s.durationMs,s.speed,s.repeatIteration,s.isPlaying,s.positionWord,s.errorCode).joinToString("|"))
            true
        } catch (e: Throwable) {
            print("PROBE|$id|FAIL|" + (now()-start) + "|" + e.toString().take(1050))
            Log.w("AudioProbe",e.stackTraceToString().take(1800))
            false
        }
    }
    private fun capture(id: String) {
        val image = kit.uiAutomation.takeScreenshot() ?: error("No image")
        File(screen,"$id.png").outputStream().use { image.compress(Bitmap.CompressFormat.PNG,100,it) }
        image.recycle()
    }
    private fun command(c: String): String = device.executeShellCommand(c)
    private fun open(screen: String) {
        val i = Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
            .putExtra("qa_onboarded",true).putExtra("qa_screen",screen).putExtra("qa_surah",1)
        kit.startActivitySync(i)
    }
    private fun hit(tag: String) {
        val item = device.wait(Until.findObject(By.res(tag)), if (tag=="audio_play_pause") 24000L else 5000L)
        if (item == null) {
            val stream=java.io.ByteArrayOutputStream()
            device.dumpWindowHierarchy(stream)
            val xml=stream.toString("UTF-8")
            print("TREE|$tag|"+ Regex("resource-id=\\\"([^\\\"]+)").findAll(xml).take(35).map { it.groupValues[1] }.joinToString(","))
            capture("missing-$tag")
            error("tag missing $tag")
        }
        check(item.isEnabled) { "$tag disabled" }
        item.click()
    }
    private fun play1() {
        ui { player.play(1) }
        expect(18000) { it.ayah == null && it.surahId == 1 && it.isPlaying && it.durationMs > 0 }
    }
    private fun verse(ayah: Int = 1, n: Int=1, speed: Float=1f, next: Boolean=false) {
        ui { player.playAyahFromWord(1,ayah,1,n,speed,next) }
        expect(12000) { it.surahId == 1 && it.ayah == ayah && it.isPlaying && it.repeatCount == n && it.speed == speed }
    }
    private fun download(id: Int) = repository.state.value.downloads[id]
    private fun focus(type: Int) {
        val am = context.getSystemService(AudioManager::class.java)
        val attrs = AudioAttributes.Builder().setUsage(if (type == AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
            AudioAttributes.USAGE_NOTIFICATION else AudioAttributes.USAGE_VOICE_COMMUNICATION).build()
        val req = AudioFocusRequest.Builder(type).setAudioAttributes(attrs).setOnAudioFocusChangeListener { }.build()
        val previous = am.getStreamVolume(AudioManager.STREAM_MUSIC)
        try {
            check(am.requestAudioFocus(req) == AudioManager.AUDIOFOCUS_REQUEST_GRANTED)
            Thread.sleep(1250L)
            print("FOCUS|$type|during|"+snap())
            check(snap().isPlaying == (type == AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK))
        } finally { am.abandonAudioFocusRequest(req) }
        Thread.sleep(750L)
        print("FOCUS|$type|after|"+snap())
        check(snap().isPlaying == (type == AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK))
        check(am.getStreamVolume(AudioManager.STREAM_MUSIC) == previous)
    }
    private fun seekTag(tag:String,up:Boolean=false,max:Int=10): UiObject2 {
        repeat(max+1) {
            val item=device.findObject(By.res(tag))
            if (item!=null && item.visibleBounds.height()>=55) return item
            if (up) device.swipe(440,510,440,1060,65) else device.swipe(440,1120,440,570,65)
            Thread.sleep(380L)
        }
        capture("missing-$tag")
        throw IllegalStateException("missing $tag")
    }
    private fun backTop() {
        repeat(5) {
            if (device.hasObject(By.res("quran_reciter_select"))) return
            device.swipe(440,420,440,1360,28)
            Thread.sleep(370L)
        }
    }
    private fun textAction(text:String) {
        val n=device.wait(Until.findObject(By.text(text)),4200L) ?: error("No dialog action $text")
        n.click()
        Thread.sleep(650L)
    }
    @Test fun controls() {
        open("quran_audio")
        runStep("fresh-wait") {
            waitFor(48000) {
                val wait = device.findObject(By.res("android:id/aerr_wait"))
                if (wait != null) {
                    val title=device.findObject(By.res("android:id/alertTitle"))?.text.orEmpty()
                    print("SYSTEM-ALERT|"+title)
                    capture("system-alert")
                    if (title.contains("Zikr",true)) error("App ANR: $title")
                    wait.click()
                    Thread.sleep(1000)
                }
                player.state.value.connected && repository.state.value.ready && device.hasObject(By.res("audio_play_pause"))
            }
            check(!snap().isPlaying)
            capture("10-start")
        }
        runStep("ui-picker") {
            hit("quran_reciter_select")
            Thread.sleep(500)
            capture("10-picker")
            hit("quran_reciter_yasser-dosari")
            waitFor { repository.selectedReciter.value == QuranReciter.DOSARI }
            check(!snap().isPlaying)
            hit("quran_reciter_select")
            hit("quran_reciter_mishary-alafasy")
            waitFor { repository.selectedReciter.value == QuranReciter.ALAFASY }
        }
        runStep("ui-play") {
            hit("audio_play_pause")
            expect(30000) { it.isPlaying && it.durationMs > 0 }
            capture("11-play")
            hit("audio_play_pause")
            expect { !it.isPlaying && !it.playWhenReady }
        }
        runStep("ui-speed-step") {
            if (snap().surahId==null) { play1();ui{player.pause()};expect { !it.playWhenReady } }
            seekTag("audio_speed_75").click()
            expect { it.speed==.75f }
            seekTag("audio_seek_forward",up=true).click()
            expect { !it.playWhenReady && it.positionMs >= 15000L && it.positionAyah!=null }
            val first=snap().positionAyah!!
            seekTag("audio_next_ayah").click()
            expect { it.positionAyah==first+1 && !it.playWhenReady }
            seekTag("audio_previous_ayah",up=true).click()
            expect { it.positionAyah==first && !it.playWhenReady }
            capture("12-step")
        }
        runStep("ui-timer") {
            seekTag("audio_sleep_timer").click()
            seekTag("audio_sleep_min_15").click()
            waitFor { QuranSleepTimer.deadline.value!=null }
            Thread.sleep(550)
            capture("13-timer")
            seekTag("audio_sleep_timer",up=true).click()
            seekTag("audio_sleep_cancel").click()
            waitFor { QuranSleepTimer.deadline.value==null }
            seekTag("audio_stop",up=true).click()
            expect { it.surahId==null && !it.isPlaying }
        }
        runStep("ui-download") {
            if (snap().surahId!=null) ui { player.stop() }
            backTop()
            seekTag("audio_download_player").click()
            waitFor(35000) { download(1)?.status==QuranAudioDownloadStatus.COMPLETED }
            check(repository.state.value.downloadedBytes==837734L)
            capture("14-download")
        }
        runStep("ui-storage") {
            hit("audio_storage_open")
            val wifi=repository.state.value.wifiOnly
            textAction(context.getString(com.zikrtime.app.R.string.qaudio_wifi_only))
            waitFor { repository.state.value.wifiOnly!=wifi }
            textAction(context.getString(com.zikrtime.app.R.string.qaudio_wifi_only))
            waitFor { repository.state.value.wifiOnly==wifi }
            capture("15-storage")
            textAction(context.getString(com.zikrtime.app.R.string.qaudio_clear_cache))
            textAction(context.getString(com.zikrtime.app.R.string.qaudio_clear_cache))
            waitFor { !repository.state.value.clearingCache && repository.state.value.temporaryBytes==0L }
            check(download(1)?.status==QuranAudioDownloadStatus.COMPLETED)
            textAction(context.getString(com.zikrtime.app.R.string.qaudio_close))
        }
        runStep("ui-search-yasin") {
            if (!device.hasObject(By.res("audio_list"))) { device.pressBack();Thread.sleep(650) }
            backTop()
            seekTag("audio_search")
            fun search(query:String, target:Int) {
                val field = seekTag("audio_search",up=true)
                val editable = device.findObject(By.clazz("android.widget.EditText")) ?: field
                editable.text=query
                Thread.sleep(600)
                seekTag("audio_track_$target",max=4)
                val xml=java.io.ByteArrayOutputStream()
                device.dumpWindowHierarchy(xml)
                print("SEARCH|$query|"+Regex("audio_track_([0-9]+)").findAll(xml.toString("UTF-8")).map { it.value }.toList())
                capture("search-"+target+"-"+query.length)
            }
            search("Ясин",36)
            search("٣٦",36)
            search("Я Син",36)
            search("Yaseen",36)
            search("يس",36)
            search("114",114)
            seekTag("audio_search",up=true).text=""
            Thread.sleep(500)
        }
        runStep("ui-filter-search") {
            backTop()
            seekTag("audio_downloads_filter").click()
            Thread.sleep(400)
            seekTag("audio_track_1")
            check(!device.hasObject(By.res("audio_track_2")))
            seekTag("audio_all_filter",up=true).click()
            Thread.sleep(300)
            val input=seekTag("audio_search")
            input.text="404"
            Thread.sleep(520)
            check(device.hasObject(By.text(context.getString(com.zikrtime.app.R.string.qaudio_no_results))))
            capture("16-empty")
            seekTag("audio_search",up=true).text="114"
            seekTag("audio_track_114")
            capture("17-filter")
        }
        runStep("ui-delete") {
            backTop()
            seekTag("audio_delete_player").click()
            textAction(context.getString(com.zikrtime.app.R.string.qaudio_cancel))
            check(download(1)?.status==QuranAudioDownloadStatus.COMPLETED)
            seekTag("audio_delete_player").click()
            textAction(context.getString(com.zikrtime.app.R.string.qaudio_confirm_delete))
            waitFor(12000) { download(1)==null && repository.state.value.downloadedBytes==0L }
            capture("18-remove")
        }
        runStep("accessibility") {
            command("cmd uimode night yes")
            command("settings put system font_scale 1.4")
            Thread.sleep(2000)
            backTop()
            seekTag("audio_play_pause")
            capture("19-dark-large")
            command("wm size 1800x900")
            Thread.sleep(1800)
            backTop()
            seekTag("audio_play_pause")
            check(!snap().playWhenReady)
            capture("20-landscape")
            command("wm size 900x1800")
            command("settings put system font_scale 1.0")
            command("cmd uimode night no")
        }
        print("END-OF-CONTROLS")
    }
    @Test fun timing() {
        open("quran_audio")
        check(runStep("await-player") {
            waitFor(36000) { player.state.value.connected && repository.state.value.ready }
        })
        for (voice in QuranReciter.entries) {
            runStep("clock-"+voice.id) {
                ui { player.selectReciter(voice) }
                verse(2,3,1.25f)
                val started=now()
                val iterations=mutableSetOf<Int>()
                while (now()-started<36000) {
                    val pair=ui { service.snapshot() to player.state.value }
                    val state=checkNotNull(pair.first)
                    val view=pair.second
                    if (state.ended && !state.playWhenReady) break
                    if (state.isPlaying) {
                        iterations+=state.repeatIteration
                        check(state.ayah==2 && state.surahId==1 && state.reciterId==voice.id)
                        print("SYNC|"+listOf(voice.id,now()-started,state.repeatIteration,state.positionMs,state.clipStartMs,
                            state.playingWord,view.playingWord,view.playingAyah,view.isPlaying,view.repeatIteration,view.positionMs).joinToString("|"))
                    }
                    Thread.sleep(90)
                }
                check(snap().ended)
                check(iterations==setOf(1,2,3))
            }
        }
        runStep("fast-selections") {
            ui {
                player.selectReciter(QuranReciter.ALAFASY)
                for (i in 1..16) player.playAyahFromWord(1,1+i%6,1)
                player.playAyahFromWord(1,7,3)
            }
            expect(20000) { it.ayah==7 && it.isPlaying && it.reciterId=="mishary-alafasy" }
            Thread.sleep(580)
            val state=snap()
            check(state.ayah==7 && state.isPlaying && state.positionWord!=null)
            ui { player.pause() }
            expect { !it.isPlaying && !it.playWhenReady }
        }
        ui { player.stop() }
        print("END-OF-TIMING")
    }
}
