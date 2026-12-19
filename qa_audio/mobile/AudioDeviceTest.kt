@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package com.zikrtime.app.audio

import android.content.*
import androidx.media3.database.StandaloneDatabaseProvider
import androidx.media3.datasource.cache.ContentMetadataMutations
import androidx.media3.datasource.cache.LeastRecentlyUsedCacheEvictor
import androidx.media3.datasource.cache.SimpleCache
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference
import org.junit.After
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
    private val failures = mutableListOf<String>()
    @After fun verify() { check(failures.isEmpty()) { "Failed checks: " + failures } }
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
            failures += id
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
    /** Disposable instrumentation assets are fetched and hashed by the runner, never by the device. */
    @Test fun seed() {
        val db=StandaloneDatabaseProvider(context)
        val cache = SimpleCache(File(context.cacheDir, "quran-audio-stream-v1"),
                LeastRecentlyUsedCacheEvictor(QuranAudioRepository.TEMPORARY_CACHE_BYTES), db)
        try {
            for (voice in QuranReciter.entries) {
                val data = kit.context.assets.open(voice.id+".mp3").use { it.readBytes() }
                val track=QuranAudioCatalog.parse(context.assets.open(voice.catalogPath).bufferedReader().use { it.readText() }, voice).tracks.first()
                check(data.size.toLong()==track.sizeBytes)
                val digest=java.security.MessageDigest.getInstance("SHA-256").digest(data).joinToString("") { "%02x".format(it) }
                check(digest==track.sha256)
                val key=track.cacheKey
                val span=cache.startReadWrite(key,0,track.sizeBytes)
                check(!span.isCached)
                try {
                    val f=cache.startFile(key,0,track.sizeBytes)
                    f.writeBytes(data)
                    cache.commitFile(f,track.sizeBytes)
                } finally { cache.releaseHoleSpan(span) }
                val meta=ContentMetadataMutations()
                ContentMetadataMutations.setContentLength(meta,track.sizeBytes)
                cache.applyContentMetadataMutations(key,meta)
                check(cache.isCached(key,0,track.sizeBytes))
                print("FIXTURE|$key|"+track.sizeBytes+"|"+digest)
            }
        } finally { cache.release();db.close() }
    }
    private fun noListenersAudible(){
        val manager=context.getSystemService(AudioManager::class.java)
        val changed=AtomicInteger(0)
        val whenBecame=AtomicReference<Long>()
        val observer=object: BroadcastReceiver() {
            override fun onReceive(c:Context?, intent:Intent?) {
                if (intent?.action == AudioManager.ACTION_AUDIO_BECOMING_NOISY) {
                    changed.incrementAndGet()
                    whenBecame.set(now())
                    print("HEADSET|broadcast-received|"+now())
                }
            }
        }
        ui { context.registerReceiver(observer,IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY),Context.RECEIVER_EXPORTED) }
        fun routed() = manager.getDevices(AudioManager.GET_DEVICES_OUTPUTS).map { it.type }.sorted()
        try {
            play1()
            expect(7000) {it.isPlaying && it.positionMs > 500}
            print("HEADSET|playing|"+snap()+"|"+routed())
            print("SIGNAL_HEADSET")
            repeat(34) { if(changed.get()==0) Thread.sleep(200) }
            val hardware=changed.get()>0
            print("HEADSET|after-hardware|"+routed()+"|event="+hardware+"|playing="+snap().isPlaying)
            if(!hardware) {
                check(snap().isPlaying)
                print("SIGNAL_BROADCAST")
            }
            waitFor(15000) { changed.get()>0 }
            expect(4500) { !it.isPlaying && !it.playWhenReady }
            val pauseAt = snap().positionMs
            val observedAfter = now()-whenBecame.get()
            Thread.sleep(1500)
            val later = snap()
            print("HEADSET|paused|"+pauseAt+"|"+later.positionMs+"|event-count="+changed.get()+"|observed-ms="+observedAfter+"|hardware="+hardware)
            check(kotlin.math.abs(pauseAt-later.positionMs)<=100 && !later.isPlaying && !later.playWhenReady)
        } finally {
            ui { context.unregisterReceiver(observer) }
        }
    }
    @Test fun loss() {
        open("quran_audio")
        waitFor(36000) { player.state.value.connected && repository.state.value.ready }
        runStep("noisy") { noListenersAudible() }
        runStep("user-resume") { play1(); expect { it.isPlaying }; ui {player.pause()};expect { !it.playWhenReady } }
        runStep("notification-focus") { play1();focus(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK) }
        runStep("call-focus") { play1();focus(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT) }
        runStep("offline-queue-cancel") {
            ui { repository.download(114) }
            waitFor(12000) { download(114)?.status == QuranAudioDownloadStatus.WAITING_FOR_NETWORK }
            print("CACHE|offline|"+download(114))
            ui { repository.cancel(114) }
            waitFor(12000) { download(114)==null }
        }
        ui { player.stop() }
        print("END-OF-LOSS")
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
