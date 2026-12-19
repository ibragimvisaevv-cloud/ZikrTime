package com.zikrtime.app.audio

import java.io.File
import java.security.MessageDigest

internal data class QuranOfflinePart(val position: Long, val length: Long, val file: File)

/** Ordered, contiguous spans of an explicit offline download. Stream-cache spans are never passed here. */
internal object QuranOfflineIntegrity {
    fun fingerprint(track: QuranAudioTrack, parts: List<QuranOfflinePart>): String? {
        var offset = 0L
        val stamp = StringBuilder(track.sha256)
        for ((position, length, file) in parts) {
            if (position != offset || length <= 0L || length > track.sizeBytes - offset ||
                !file.isFile || file.length() != length) return null
            stamp.append('|').append(file.name).append(':').append(length).append(':').append(file.lastModified())
            offset += length
        }
        return stamp.toString().takeIf { offset == track.sizeBytes && offset > 0L }
    }

    /** Called off the main thread. A retry or removal while hashing cannot certify a different file. */
    fun verifiedStamp(track: QuranAudioTrack, parts: List<QuranOfflinePart>, previous: String?): String? {
        val stamp = fingerprint(track, parts) ?: return null
        if (stamp == previous) return stamp
        val digest = MessageDigest.getInstance("SHA-256")
        val buffer = ByteArray(64 * 1024)
        for (part in parts) {
            part.file.inputStream().use { input ->
                while (true) {
                    val bytes = input.read(buffer)
                    if (bytes < 0) break
                    digest.update(buffer, 0, bytes)
                }
            }
        }
        val actual = digest.digest().joinToString("") { "%02x".format(it.toInt() and 255) }
        return stamp.takeIf { actual == track.sha256 && fingerprint(track, parts) == stamp }
    }
}
