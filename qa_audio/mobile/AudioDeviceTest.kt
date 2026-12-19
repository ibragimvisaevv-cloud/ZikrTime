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
    @Test fun exercise() {
        open("quran_audio")
        check(runStep("screen-silent") {
            waitFor(24000) { player.state.value.connected && repository.state.value.ready }
            check(!snap().isPlaying)
            device.waitForIdle(3000L)
            device.wait(Until.hasObject(By.res("audio_play_pause")),19500L)
            capture("01-online")
        })
        runStep("UI-stream") {
            hit("audio_play_pause")
            expect(28000) { it.isPlaying && it.surahId == 1 && it.durationMs > 0 }
            capture("02-playing")
            hit("audio_play_pause")
            expect { !it.isPlaying && !it.playWhenReady }
        }
        runStep("UI-picker") {
            hit("quran_reciter_select")
            device.waitForIdle(1500L)
            capture("03-reciter")
            hit("quran_reciter_yasser-dosari")
            waitFor { repository.selectedReciter.value == QuranReciter.DOSARI }
            check(!snap().isPlaying)
        }
        ui { repository.setWifiOnly(false) }
        for (voice in QuranReciter.entries) {
            runStep("stream-" + voice.id) {
                ui { player.selectReciter(voice) }
                play1()
                expect(9000) { it.positionMs > 400 && it.reciterId == voice.id }
                check(ui { service.currentRecordingUrl() } == repository.track(1)?.url)
                ui { player.pause() }
                expect { !it.playWhenReady }
            }
            runStep("save-" + voice.id) {
                ui { repository.download(1); repository.download(1) }
                waitFor(30000) { download(1)?.status in listOf(QuranAudioDownloadStatus.COMPLETED, QuranAudioDownloadStatus.FAILED) }
                val record = checkNotNull(download(1))
                print("CACHE|$voice|$record")
                check(record.status == QuranAudioDownloadStatus.COMPLETED && record.bytesDownloaded == repository.track(1)?.sizeBytes)
            }
        }
        ui { player.selectReciter(QuranReciter.ALAFASY) }
        runStep("interrupt-download") {
            ui { repository.download(2) }
            waitFor(15000) { download(2)?.status == QuranAudioDownloadStatus.DOWNLOADING }
            Thread.sleep(350)
            ui { repository.cancel(2) }
            waitFor(15000) { download(2) == null }
            check(download(1)?.status == QuranAudioDownloadStatus.COMPLETED)
        }
        runStep("clear-temp") {
            ui { player.stop(); repository.clearTemporaryCache() }
            waitFor(9000) { !repository.state.value.clearingCache }
            print("CACHE|cleared|"+repository.state.value)
            check(download(1)?.status == QuranAudioDownloadStatus.COMPLETED)
        }
        try {
            command("svc data disable")
            command("svc wifi disable")
            command("cmd connectivity airplane-mode enable")
            val cm=context.getSystemService(android.net.ConnectivityManager::class.java)
            val isolated=runStep("no-active-network") { waitFor(14000) { cm.activeNetwork==null } }
            print("FLIGHT|"+command("cmd connectivity airplane-mode")+"|"+cm.activeNetwork)
            Thread.sleep(1200)
            runStep("offline-queue") {
                ui { repository.download(114) }
                Thread.sleep(1500)
                print("QUEUE|"+download(114))
                waitFor(12000) { download(114)?.status == QuranAudioDownloadStatus.WAITING_FOR_NETWORK }
                print("CACHE|offline|"+download(114))
            }
            for (voice in QuranReciter.entries) runStep("offline-" + voice.id) {
                ui { player.selectReciter(voice) }
                check(isolated && cm.activeNetwork==null)
                play1()
                expect { it.positionMs > 300 && it.reciterId == voice.id }
                verse(3,3,.75f)
                check(ui { service.currentRecordingUrl() } == repository.track(1)?.url)
                ui { player.pause() }
            }
        } finally { command("cmd connectivity airplane-mode disable"); command("svc wifi enable"); command("svc data enable") }
        runStep("download-recover") {
            ui { player.selectReciter(QuranReciter.ALAFASY) }
            waitFor(35000) { download(114)?.status == QuranAudioDownloadStatus.COMPLETED }
            ui { repository.remove(114) }
            waitFor { download(114)==null }
            check(download(1)?.status == QuranAudioDownloadStatus.COMPLETED)
        }
        runStep("speeds") {
            play1()
            for (s in listOf(.5f,.75f,1f,1.25f,1.5f)) {
                ui { player.setSpeed(s) };expect { it.speed == s && it.isPlaying }
                val from = snap().positionMs
                val start = now()
                Thread.sleep(1000)
                val elapsed = now() - start
                val actual = snap().positionMs - from
                print("RATE|$s|$elapsed|$actual")
                check(kotlin.math.abs(actual-s*elapsed) < 280)
            }
        }
        runStep("seek") {
            ui { player.pause() }
            expect { !it.playWhenReady }
            ui { player.seekTo(5000L) }
            expect { it.positionMs in 4880L..5120L }
            ui { player.skipBy(15000L) }
            expect { it.positionMs in 19700L..20300L }
            ui { player.skipBy(-15000L) }
            expect { it.positionMs in 4700L..5300L }
        }
        runStep("word") {
            verse(2)
            ui { player.pause() }
            expect { !it.playWhenReady }
            val clip = checkNotNull(ui { repository.ayahTiming(1,2) })
            val target = ui { QuranWordTimings.seekStart(context,clip,3) }
            check(target > clip.startMs)
            check(ui { player.seekToWord(1,2,3) })
            expect { !it.isPlaying && it.ayah==2 && kotlin.math.abs(it.positionMs+clip.startMs-target) <= 80 }
            print("WORD|2:3|$target|"+snap())
        }
        runStep("next-previous") {
            ui { player.nextAyah() }; expect { it.ayah == 3 && !it.playWhenReady }
            ui { player.previousAyah() }; expect { it.ayah == 2 && !it.playWhenReady }
        }
        runStep("3x-final") {
            verse(3,3,1.5f)
            val iterations = mutableSetOf<Int>()
            waitFor(17000) { val s=snap(); if (s.isPlaying) iterations+=s.repeatIteration; s.ended && !s.playWhenReady }
            print("REPEAT|$iterations")
            check(iterations == setOf(1,2,3) && snap().ayah==3)
        }
        runStep("continue") {
            verse(3,1,1.5f,true)
            expect(9500) { it.isPlaying && it.ayah==4 && it.speed==1.5f && it.continueAfter }
        }
        runStep("voice-while-playing") {
            verse(1,0,.75f)
            for (voice in QuranReciter.entries.drop(1)+QuranReciter.ALAFASY) {
                ui { player.selectReciter(voice) }
                expect(8000) { it.reciterId==voice.id && it.isPlaying && it.ayah==1 && it.speed==.75f && it.repeatCount==0 }
                print("VOICE|"+snap())
            }
        }
        runStep("adhan-preview") {
            play1()
            ui { AdhanSound.togglePreview(context,AdhanSound.voices.first().id) }
            expect { !it.playWhenReady && !it.isPlaying }
            check(AdhanSound.previewing!=null)
            play1()
            check(AdhanSound.previewing==null)
        }
        runStep("notification-focus") { play1();focus(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK) }
        runStep("call-focus") { play1();focus(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT) }
        runStep("noisy") {
            play1()
            print("SIGNAL_HEADSET")
            expect(9500) { !it.playWhenReady && !it.isPlaying }
        }
        runStep("emulated-ring") {
            play1()
            print("SIGNAL_RING")
            expect(10000) { !it.isPlaying || !it.playWhenReady }
            Thread.sleep(3500L)
            print("RING|"+snap())
        }
        command("am start -n com.zikrtime.app/.MainActivity --activity-single-top")
        waitFor(13000) { player.state.value.connected }
        runStep("background") {
            play1()
            device.pressHome()
            val from = snap().positionMs
            Thread.sleep(2450)
            check(snap().isPlaying && snap().positionMs > from+750)
        }
        try {
            runStep("screen-off-media") {
                device.sleep()
                Thread.sleep(1000)
                check(!device.isScreenOn && snap().isPlaying)
                print("LOCK|"+command("cmd media_session dispatch pause"))
                expect { !it.playWhenReady }
                print("LOCK|"+command("cmd media_session dispatch play"))
                expect { it.isPlaying }
            }
        } finally {
            device.wakeUp()
            command("wm dismiss-keyguard")
            command("am start -n com.zikrtime.app/.MainActivity --activity-single-top")
        }
        waitFor(15000) { player.state.value.connected }
        runStep("cycles-100") {
            val start=now()
            for (i in 1..100) {
                ui { player.play(1) }
                expect(5000) { it.surahId==1 && it.isPlaying }
                val pos = snap().positionMs
                expect { it.isPlaying && it.positionMs>pos }
                ui { player.stop() }
                expect { !it.isPlaying && it.surahId==null && !it.playWhenReady }
                print("CYCLE|$i|$pos|"+(now()-start))
            }
        }
        runStep("sleep-replace-cancel") {
            ui {
                QuranSleepTimer.schedule(1)
                val first = checkNotNull(QuranSleepTimer.deadline.value)
                QuranSleepTimer.schedule(15)
                check(checkNotNull(QuranSleepTimer.deadline.value) - first >= 14 * 60_000L)
                QuranSleepTimer.cancel()
                check(QuranSleepTimer.deadline.value==null)
            }
        }
        runStep("UI-previous-next") {
            play1()
            ui { player.seekTo(14000L) }
            expect { it.isPlaying && it.positionAyah==2 }
            ui { player.pause() }
            expect { !it.isPlaying && it.positionAyah==2 }
            device.swipe(440,1350,440,440,15)
            Thread.sleep(650)
            capture("04-steps")
            hit("audio_next_ayah")
            expect { !it.isPlaying && it.positionAyah==3 }
            hit("audio_previous_ayah")
            expect { !it.isPlaying && it.positionAyah==2 }
        }
        runStep("UI-sleep") {
            hit("audio_sleep_timer")
            Thread.sleep(420)
            device.swipe(430,1370,430,900,15)
            Thread.sleep(550)
            capture("05-sleep")
            hit("audio_sleep_min_15")
            waitFor { QuranSleepTimer.deadline.value != null }
            hit("audio_sleep_timer")
            hit("audio_sleep_cancel")
            waitFor { QuranSleepTimer.deadline.value == null }
        }
        runStep("sleep-minute-background") {
            verse(3,0,1.5f)
            ui { QuranSleepTimer.schedule(1) }
            val due=checkNotNull(QuranSleepTimer.deadline.value)
            val started=now()
            device.pressHome()
            val voices = mutableSetOf<Int>()
            waitFor(66000) {
                val s=snap()
                if (s.isPlaying) voices+=s.repeatIteration
                QuranSleepTimer.deadline.value==null && !s.playWhenReady && !s.isPlaying
            }
            print("TIMER|actual="+(now()-started)+"|late="+(now()-due)+"|iterations="+voices)
            check(now()-due in 0L..3000L)
            check(voices.size>=6)
            Thread.sleep(1700L)
            check(!snap().playWhenReady)
        }
        command("am start -n com.zikrtime.app/.MainActivity --activity-single-top")
        waitFor(15000) { player.state.value.connected }
        runStep("timer-stop-cancel") {
            ui { QuranSleepTimer.schedule(1);player.stop() }
            waitFor { QuranSleepTimer.deadline.value == null }
        }
        runStep("force-stop-fixture") {
            ui { player.selectReciter(QuranReciter.ALAFASY) }
            verse(7,3,.75f)
            ui { player.pause() }
            expect { !it.playWhenReady && !it.isPlaying }
            ui { player.seekTo(1800) }
            expect { it.positionMs in 1700L..1950L && it.ayah==7 }
            Thread.sleep(850)
            check(command("getprop ro.kernel.qemu").trim()=="1" || command("getprop ro.boot.qemu").trim()=="1")
            val cache = File(context.noBackupFilesDir,"quran-audio-downloads-v1")
            val candidates=cache.walkTopDown().filter { it.isFile && it.name.endsWith(".exo") }.toList()
            print("OFFLINEFILES|"+candidates.map { it.length() })
            val file=candidates.single { it.length()==repository.track(1)?.sizeBytes }
            java.io.RandomAccessFile(file,"rw").use { raf ->
                raf.seek(8193)
                val value=raf.read()
                raf.seek(8193)
                raf.write(value xor 1)
            }
            file.setLastModified(System.currentTimeMillis() + 5000L)
            Thread.sleep(400)
        }
        print("END-OF-PROBE")
    }

    @Test fun restore() {
        open("quran_audio")
        check(runStep("restore") {
            waitFor(30000) { player.state.value.connected && repository.state.value.ready }
            expect { !it.isPlaying && !it.playWhenReady && it.ayah==7 && it.surahId==1 && it.repeatCount==3 && it.speed==.75f && it.positionMs in 1690L..1990L }
        })
        runStep("corruption-detected") {
            waitFor(12000) { download(1)?.status==QuranAudioDownloadStatus.FAILED }
            check(download(1)?.error==QuranAudioStorageError.STORAGE)
            print("CACHE|corrupt|"+download(1))
        }
        runStep("corruption-repaired") {
            ui { repository.download(1) }
            waitFor(45000) { download(1)?.status==QuranAudioDownloadStatus.COMPLETED }
            print("CACHE|new|"+download(1))
            try {
                command("svc data disable")
                command("svc wifi disable")
                command("cmd connectivity airplane-mode enable")
                waitFor(14000) { context.getSystemService(android.net.ConnectivityManager::class.java).activeNetwork==null }
                verse(7)
            } finally { command("cmd connectivity airplane-mode disable"); command("svc wifi enable"); command("svc data enable") }
        }
        ui { player.stop() }
        print("END-OF-RESTORE")
    }
}
