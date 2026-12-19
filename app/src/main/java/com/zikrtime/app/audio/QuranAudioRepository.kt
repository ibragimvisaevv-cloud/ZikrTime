@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)

package com.zikrtime.app.audio

import android.content.Context
import android.os.Handler
import android.os.Looper
import androidx.media3.common.MimeTypes
import androidx.media3.database.StandaloneDatabaseProvider
import androidx.media3.datasource.DataSource
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.datasource.cache.Cache
import androidx.media3.datasource.cache.CacheDataSource
import androidx.media3.datasource.cache.CacheSpan
import androidx.media3.datasource.cache.CacheKeyFactory
import androidx.media3.datasource.cache.ContentMetadata
import androidx.media3.datasource.cache.LeastRecentlyUsedCacheEvictor
import androidx.media3.datasource.cache.NoOpCacheEvictor
import androidx.media3.datasource.cache.SimpleCache
import androidx.media3.exoplayer.offline.Download
import androidx.media3.exoplayer.offline.DownloadManager
import androidx.media3.exoplayer.offline.DownloadRequest
import androidx.media3.exoplayer.offline.DownloadService
import androidx.media3.exoplayer.scheduler.Requirements
import java.io.File
import java.util.concurrent.Executor
import java.util.concurrent.ConcurrentHashMap
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import com.zikrtime.app.data.QuranContent
import org.json.JSONObject

/** One owner per process: playback never opens a second cache for the same directory. */
object QuranAudioRepository {
    const val TEMPORARY_CACHE_BYTES = QuranAudioPolicy.TEMPORARY_CACHE_BYTES
    private val main = Handler(Looper.getMainLooper())
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val mutableState = MutableStateFlow(QuranAudioStorageState())
    val state: StateFlow<QuranAudioStorageState> = mutableState.asStateFlow()
    private val mutableReciter = MutableStateFlow(QuranReciter.ALAFASY)
    val selectedReciter: StateFlow<QuranReciter> = mutableReciter.asStateFlow()
    private val catalogs = mutableMapOf<QuranReciter, QuranAudioCatalog>()
    private val allTracks = mutableMapOf<String, QuranAudioTrack>()
    private val currentCatalog get() = catalogs[selectedReciter.value]
    val tracks: List<QuranAudioTrack> get() = currentCatalog?.tracks.orEmpty()
    val sourceUrl get() = currentCatalog?.source ?: "https://www.mp3quran.net/eng/afs"
    val permissionSourceUrl get() = currentCatalog?.permissionSource ?: "https://www.mp3quran.net/eng/contact-us"

    private fun savedVoice(context: Context) = QuranReciter.fromId(context
        .getSharedPreferences("quran_audio", Context.MODE_PRIVATE).getString("reciter", null)) ?: QuranReciter.ALAFASY

    fun restoreSelection(context: Context) {
        if (app == null) mutableReciter.value = savedVoice(context)
    }

    internal fun voice(context: Context) = if (app != null) selectedReciter.value else savedVoice(context)

    internal fun selectVoice(voice: QuranReciter): Boolean {
        val context = app ?: return false
        if (voice !in catalogs) { setError(QuranAudioStorageError.CATALOG); return false }
        if (voice == selectedReciter.value) return true
        ayahTimings = null
        ayahTimingsAttempted = false
        mutableReciter.value = voice
        context.getSharedPreferences("quran_audio", Context.MODE_PRIVATE).edit().putString("reciter", voice.id).apply()
        mutableState.value = state.value.copy(error = null)
        publish()
        return true
    }

    private var app: Context? = null
    private var database: StandaloneDatabaseProvider? = null
    private var temporary: SimpleCache? = null
    private var offline: SimpleCache? = null
    private var manager: DownloadManager? = null
    private val records = mutableMapOf<String, Download>()
    private val preparing = mutableSetOf<String>()
    private val failures = mutableMapOf<String, QuranAudioStorageError>()
    private val integrity = ConcurrentHashMap<String, Boolean>()
    private val verifying = mutableMapOf<String, Any>()
    private val verifyLock = Mutex()
    private val publishLater = Runnable { publish() }
    private var ayahTimings: QuranAyahTimingCatalog? = null
    private var ayahTimingsAttempted = false

    /** Call on the main thread, lazily when entering audio or creating a media service. */
    fun init(context: Context) {
        check(Looper.myLooper() == Looper.getMainLooper())
        if (app != null) return
        val application = context.applicationContext
        for (voice in QuranReciter.entries) {
            val catalog = runCatching {
                application.assets.open(voice.catalogPath).bufferedReader(Charsets.UTF_8).use {
                    QuranAudioCatalog.parse(it.readText(), voice)
                }
            }.getOrNull() ?: continue
            catalogs[voice] = catalog
            catalog.tracks.forEach { allTracks[it.cacheKey] = it }
        }
        val saved = savedVoice(application)
        if (saved !in catalogs) {
            setError(QuranAudioStorageError.CATALOG)
            return
        }
        mutableReciter.value = saved
        try {
            val provider = StandaloneDatabaseProvider(application)
            database = provider
            temporary = SimpleCache(File(application.cacheDir, "quran-audio-stream-v1"),
                LeastRecentlyUsedCacheEvictor(TEMPORARY_CACHE_BYTES), provider)
            // Explicit downloads are excluded from Android backup and are never automatically evicted.
            offline = SimpleCache(File(application.noBackupFilesDir, "quran-audio-downloads-v1"),
                NoOpCacheEvictor(), provider)
            val preferences = application.getSharedPreferences("quran_audio", Context.MODE_PRIVATE)
            val wifiOnly = preferences.getBoolean("wifi_only", true)
            mutableState.value = mutableState.value.copy(wifiOnly = wifiOnly, error = null)
            allTracks.values.forEach { track ->
                runCatching { QuranAudioStorageError.valueOf(preferences.getString(failureKey(track.cacheKey), "")!!) }
                    .getOrNull()?.let { failures[track.cacheKey] = it }
                temporary!!.addListener(track.cacheKey, cacheListener)
            }
            val downloadManager = DownloadManager(application, provider, offline!!, httpFactory(),
                Executor { it.run() })
            manager = downloadManager
            app = application
            downloadManager.maxParallelDownloads = 1
            downloadManager.minRetryCount = 2
            downloadManager.requirements = requirements(wifiOnly)
            downloadManager.addListener(object : DownloadManager.Listener {
                override fun onInitialized(downloadManager: DownloadManager) {
                    runCatching {
                        downloadManager.downloadIndex.getDownloads().use { cursor ->
                            while (cursor.moveToNext()) {
                                val download = cursor.download
                                idOf(download)?.let { records[it] = download }
                            }
                        }
                    }.onFailure { setError(QuranAudioStorageError.STORAGE) }
                    publish()
                }

                override fun onDownloadChanged(downloadManager: DownloadManager, download: Download,
                    finalException: Exception?) {
                    val id = idOf(download) ?: return
                    if (download.state != Download.STATE_COMPLETED || records[id]?.state != Download.STATE_COMPLETED) {
                        verifying.remove(id)
                        integrity.remove(id)
                    }
                    records[id] = download
                    preparing.remove(id)
                    if (download.state == Download.STATE_FAILED) {
                        val error = classifyFailure(finalException)
                        failures[id] = error
                        preferences.edit().putString(failureKey(id), error.name).apply()
                    } else if (download.state == Download.STATE_COMPLETED) {
                        failures.remove(id)
                        preferences.edit().remove(failureKey(id)).apply()
                    }
                    publish()
                }

                override fun onDownloadRemoved(downloadManager: DownloadManager, download: Download) {
                    val id = idOf(download) ?: return
                    records.remove(id)
                    verifying.remove(id)
                    integrity.remove(id)
                    preferences.edit().remove("verified_" + id).apply()
                    failures.remove(id)
                    preparing.remove(id)
                    preferences.edit().remove(failureKey(id)).apply()
                    publish()
                }

                override fun onRequirementsStateChanged(downloadManager: DownloadManager,
                    requirements: Requirements, notMetRequirements: Int) = publish()

                override fun onDownloadsPausedChanged(downloadManager: DownloadManager, downloadsPaused: Boolean) = publish()
            })
            publish()
        } catch (_: Exception) {
            manager?.release()
            manager = null
            temporary?.release()
            temporary = null
            offline?.release()
            offline = null
            database?.close()
            database = null
            app = null
            mutableState.value = mutableState.value.copy(ready = false, error = QuranAudioStorageError.STORAGE)
        }
    }

    fun track(surahId: Int): QuranAudioTrack? = tracks.getOrNull(surahId - 1)?.takeIf { it.surahId == surahId }

    /** The same downloaded surah bytes serve clips; no second recording or extra offline copy. */
    fun ayahTiming(surahId: Int, ayah: Int): QuranAyahTiming? = timingCatalog()?.timing(surahId, ayah)

    internal fun clipTiming(reference: QuranAudioAyah, includeBasmala: Boolean): QuranAyahTiming? {
        val catalog = timingCatalog() ?: return null
        val ayah = catalog.timing(reference.surahId, reference.ayah) ?: return null
        val start = if (includeBasmala && reference.ayah == 1) catalog.basmalaStart(reference.surahId) else null
        return if (start != null) ayah.copy(startMs = start) else ayah
    }

    fun timingAtOrAfter(surahId: Int, positionMs: Long): QuranAyahTiming? =
        timingCatalog()?.timingAtOrAfter(surahId, positionMs)

    private fun timingCatalog(): QuranAyahTimingCatalog? {
        if (!ayahTimingsAttempted) {
            val context = app ?: return null
            ayahTimingsAttempted = true
            ayahTimings = runCatching {
                val metadata = context.assets.open("quran/manifest.json").use { it.readBytes() }
                require(QuranContent.sha256(metadata) == QuranContent.MANIFEST_SHA256)
                val surahs = JSONObject(metadata.toString(Charsets.UTF_8)).getJSONArray("surahs")
                val counts = (0 until surahs.length()).associate { i ->
                    val entry = surahs.getJSONObject(i)
                    entry.getInt("id") to entry.getInt("ayahCount")
                }
                val timings = context.assets.open(selectedReciter.value.timingPath).use { it.readBytes() }
                require(QuranContent.sha256(timings) == selectedReciter.value.timingHash)
                QuranAyahTimingCatalog.parse(timings.toString(Charsets.UTF_8), counts, selectedReciter.value)
            }.getOrNull()
        }
        return ayahTimings
    }

    /** Saved downloads are read-only to the player; only the download manager writes them. */
    fun playbackDataSourceFactory(): DataSource.Factory {
        val streamFactory = CacheDataSource.Factory()
            .setCache(checkNotNull(temporary))
            .setUpstreamDataSourceFactory(httpFactory())
            .setFlags(CacheDataSource.FLAG_IGNORE_CACHE_ON_ERROR)
        return CacheDataSource.Factory()
            .setCache(checkNotNull(offline))
            // A damaged saved copy remains available for explicit retry/removal, never for playback.
            .setCacheKeyFactory { spec ->
                val key = CacheKeyFactory.DEFAULT.buildCacheKey(spec)
                if (integrity[key] == false) "stream-repair-" + key else key
            }
            .setCacheWriteDataSinkFactory(null)
            .setUpstreamDataSourceFactory(streamFactory)
            .setFlags(CacheDataSource.FLAG_IGNORE_CACHE_ON_ERROR)
    }

    internal fun downloadManager(context: Context): DownloadManager {
        init(context)
        return checkNotNull(manager) { "Audio storage is not available" }
    }

    /** Adds exactly one chosen surah. Existing completed or active downloads are never duplicated. */
    fun download(surahId: Int) = onMain {
        val context = app ?: return@onMain
        val item = track(surahId) ?: return@onMain
        val existing = state.value.downloads[surahId]
        if (existing?.status == QuranAudioDownloadStatus.COMPLETED || existing?.status == QuranAudioDownloadStatus.VERIFYING ||
            existing?.status in setOf(QuranAudioDownloadStatus.DOWNLOADING, QuranAudioDownloadStatus.QUEUED,
                QuranAudioDownloadStatus.WAITING_FOR_WIFI, QuranAudioDownloadStatus.WAITING_FOR_NETWORK,
                QuranAudioDownloadStatus.REMOVING) || !preparing.add(item.cacheKey)) return@onMain
        dismissError()
        scope.launch {
            val needed = (item.sizeBytes - (existing?.bytesDownloaded ?: 0)).coerceAtLeast(0)
            val queuedIds = (records.filterValues { it.state in setOf(Download.STATE_QUEUED,
                Download.STATE_DOWNLOADING, Download.STATE_STOPPED, Download.STATE_RESTARTING) }.keys + preparing) - item.cacheKey
            val queued = queuedIds.sumOf { key ->
                ((allTracks[key]?.sizeBytes ?: 0) - (records[key]?.bytesDownloaded ?: 0)).coerceAtLeast(0)
            }
            val enough = withContext(Dispatchers.IO) {
                QuranAudioPolicy.enoughSpace(context.noBackupFilesDir.usableSpace, needed, queued)
            }
            if (!preparing.contains(item.cacheKey)) return@launch
            if (!enough) {
                preparing.remove(item.cacheKey)
                setError(QuranAudioStorageError.NOT_ENOUGH_SPACE)
                return@launch
            }
            // A completed index entry with missing/wrong-length bytes must not make a retry reuse corrupt data.
            if (existing?.status == QuranAudioDownloadStatus.FAILED && records[item.cacheKey]?.state == Download.STATE_COMPLETED) {
                val reset = withContext(Dispatchers.IO) { runCatching { offline?.removeResource(item.cacheKey) } }
                if (reset.isFailure) {
                    preparing.remove(item.cacheKey)
                    setError(QuranAudioStorageError.STORAGE)
                    return@launch
                }
                if (!preparing.contains(item.cacheKey)) return@launch
            }
            val request = DownloadRequest.Builder(item.cacheKey, android.net.Uri.parse(item.url))
                .setMimeType(MimeTypes.AUDIO_MPEG).setCustomCacheKey(item.cacheKey).build()
            try {
                DownloadService.sendAddDownload(context, QuranDownloadService::class.java, request, true)
            } catch (_: Exception) {
                preparing.remove(item.cacheKey)
                setError(QuranAudioStorageError.START_FAILED)
            }
        }
    }

    /** Cancellation also removes partial offline bytes; it never touches other surahs. */
    fun cancel(surahId: Int) = remove(surahId)

    fun remove(surahId: Int) = onMain {
        val context = app ?: return@onMain
        val item = track(surahId) ?: return@onMain
        preparing.remove(item.cacheKey)
        try {
            DownloadService.sendRemoveDownload(context, QuranDownloadService::class.java, item.cacheKey, true)
        } catch (_: Exception) { setError(QuranAudioStorageError.START_FAILED) }
    }

    fun setWifiOnly(value: Boolean) = onMain {
        val context = app ?: return@onMain
        context.getSharedPreferences("quran_audio", Context.MODE_PRIVATE).edit().putBoolean("wifi_only", value).apply()
        mutableState.value = mutableState.value.copy(wifiOnly = value)
        manager?.requirements = requirements(value)
        if (records.values.any { it.state in setOf(Download.STATE_QUEUED, Download.STATE_DOWNLOADING) }) {
            runCatching { DownloadService.sendSetRequirements(context, QuranDownloadService::class.java, requirements(value), true) }
                .onFailure { setError(QuranAudioStorageError.START_FAILED) }
        }
        publish()
    }

    /** Removes cache spans through the cache API, never releases a cache that the player is reading. */
    fun clearTemporaryCache() = onMain {
        val cache = temporary ?: return@onMain
        if (state.value.clearingCache) return@onMain
        mutableState.value = state.value.copy(clearingCache = true, error = null)
        scope.launch {
            val result = withContext(Dispatchers.IO) {
                runCatching { cache.keys.toList().forEach(cache::removeResource) }
            }
            mutableState.value = state.value.copy(clearingCache = false,
                error = if (result.isFailure) QuranAudioStorageError.STORAGE else state.value.error)
            publish()
        }
    }

    fun dismissError() = onMain { mutableState.value = mutableState.value.copy(error = null) }

    private fun requirements(wifiOnly: Boolean) = Requirements(
        Requirements.NETWORK or if (wifiOnly) Requirements.NETWORK_UNMETERED else 0)

    private fun httpFactory() = DefaultHttpDataSource.Factory()
        .setUserAgent("ZikrTime-QuranAudio/1")
        .setConnectTimeoutMs(15_000).setReadTimeoutMs(20_000)
        .setAllowCrossProtocolRedirects(false)
        .setContentTypePredicate { type -> type?.substringBefore(';')?.trim()?.equals("audio/mpeg", ignoreCase = true) == true }

    private fun idOf(download: Download): String? = download.request.id.takeIf { key ->
        allTracks[key]?.url == download.request.uri.toString()
    }

    // Preserve the error preference used by existing Alafasy downloads.
    private fun failureKey(key: String): String = "error_" + key.removePrefix("alafasy-v1-")

    /** Read no MP3 data on the UI thread. Recheck newly downloaded or changed spans one at a time. */
    private fun verifyDownload(item: QuranAudioTrack, saved: Cache) {
        val key = item.cacheKey
        if (integrity.containsKey(key) || key in verifying) return
        val context = app ?: return
        val request = Any()
        verifying[key] = request
        scope.launch {
            val preferences = context.getSharedPreferences("quran_audio", Context.MODE_PRIVATE)
            val preference = "verified_" + key
            val stamp = withContext(Dispatchers.IO) {
                verifyLock.withLock {
                    runCatching {
                        val parts = saved.getCachedSpans(key).map { span ->
                            QuranOfflinePart(span.position, span.length, checkNotNull(span.file))
                        }
                        QuranOfflineIntegrity.verifiedStamp(item, parts, preferences.getString(preference, null))
                    }.getOrNull()
                }
            }
            if (verifying[key] !== request) return@launch
            verifying.remove(key)
            if (records[key]?.state != Download.STATE_COMPLETED) return@launch
            integrity[key] = stamp != null
            preferences.edit().putString(preference, stamp).apply()
            publish()
        }
    }

    private fun publish() {
        val downloads = manager ?: return
        val saved = offline ?: return
        val mapped = records.mapNotNull { (id, download) ->
            val item = allTracks[id]?.takeIf { it.reciter == selectedReciter.value } ?: return@mapNotNull null
            val actualLength = download.contentLength.takeIf { it > 0 }
                ?: ContentMetadata.getContentLength(saved.getContentMetadata(item.cacheKey)).takeIf { it > 0 }
                ?: 0L
            val length = actualLength.takeIf { it > 0 } ?: item.sizeBytes
            val cached = saved.getCachedBytes(item.cacheKey, 0, length)
            val allBytes = QuranAudioPolicy.isOfflineReady(download.state == Download.STATE_COMPLETED, actualLength, cached, item.sizeBytes)
            if (allBytes) verifyDownload(item, saved)
            else if (download.state == Download.STATE_COMPLETED) {
                verifying.remove(id)
                integrity[id] = false
            }
            val status = when {
                allBytes && integrity[id] == true -> QuranAudioDownloadStatus.COMPLETED
                allBytes && id in verifying -> QuranAudioDownloadStatus.VERIFYING
                download.state == Download.STATE_COMPLETED -> QuranAudioDownloadStatus.FAILED
                download.state == Download.STATE_FAILED -> QuranAudioDownloadStatus.FAILED
                download.state == Download.STATE_REMOVING || download.state == Download.STATE_RESTARTING -> QuranAudioDownloadStatus.REMOVING
                download.state == Download.STATE_STOPPED || downloads.downloadsPaused -> QuranAudioDownloadStatus.PAUSED
                download.state == Download.STATE_DOWNLOADING -> QuranAudioDownloadStatus.DOWNLOADING
                downloads.notMetRequirements and Requirements.NETWORK != 0 -> QuranAudioDownloadStatus.WAITING_FOR_NETWORK
                downloads.notMetRequirements and Requirements.NETWORK_UNMETERED != 0 -> QuranAudioDownloadStatus.WAITING_FOR_WIFI
                else -> QuranAudioDownloadStatus.QUEUED
            }
            val error = if (status == QuranAudioDownloadStatus.FAILED)
                (failures[id] ?: if (download.state == Download.STATE_COMPLETED) QuranAudioStorageError.STORAGE else QuranAudioStorageError.NETWORK) else null
            item.surahId to QuranAudioDownload(item.surahId, status, cached.coerceAtLeast(0), length, error)
        }.toMap()
        mutableState.value = mutableState.value.copy(ready = downloads.isInitialized,
            downloads = mapped, temporaryBytes = temporary?.cacheSpace ?: 0, downloadedBytes = saved.cacheSpace)
        main.removeCallbacks(publishLater)
        if (mapped.values.any { it.status == QuranAudioDownloadStatus.DOWNLOADING }) main.postDelayed(publishLater, 1000)
    }

    private val cacheListener = object : Cache.Listener {
        override fun onSpanAdded(cache: Cache, span: CacheSpan) = schedulePublish()
        override fun onSpanRemoved(cache: Cache, span: CacheSpan) = schedulePublish()
        override fun onSpanTouched(cache: Cache, oldSpan: CacheSpan, newSpan: CacheSpan) = Unit
    }

    private fun schedulePublish() {
        main.removeCallbacks(publishLater)
        main.postDelayed(publishLater, 500)
    }

    private fun setError(error: QuranAudioStorageError) { mutableState.value = mutableState.value.copy(error = error) }
    private fun onMain(action: () -> Unit) { if (Looper.myLooper() == Looper.getMainLooper()) action() else main.post(action) }
    private fun classifyFailure(error: Throwable?): QuranAudioStorageError {
        var cause = error
        var cacheFailure = false
        repeat(8) {
            if (cause?.message?.contains("ENOSPC", ignoreCase = true) == true ||
                cause?.message?.contains("No space left", ignoreCase = true) == true) return QuranAudioStorageError.NOT_ENOUGH_SPACE
            if (cause is Cache.CacheException) cacheFailure = true
            cause = cause?.cause
        }
        return if (cacheFailure) QuranAudioStorageError.STORAGE else QuranAudioStorageError.NETWORK
    }
}
