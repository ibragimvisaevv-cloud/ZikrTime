package com.zikrtime.app.data

import com.zikrtime.app.BuildConfig
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test

class ReviewDeliveryTest {
    @Test fun debugSubmissionStopsEvenBeforePreferencesOrNetworkAccess() = runBlocking {
        assumeTrue(BuildConfig.DEBUG)
        // No Android context, preferences or upload form are installed in this process.
        for (target in listOf("seller:qa", "place:qa")) {
            assertEquals(Reviews.SendResult.DEBUG_DISABLED, Reviews.send(target, 4, "", ""))
        }
    }

    @Test fun invalidRatingsAndUnsupportedEpochValuesCannotBreakTheReviewScreen() {
        fun review(rating: Int, date: Long) =
            """{"reviews":{"seller:qa":{"avg":4.0,"n":1,"items":[{"r":$rating,"d":$date}]}}}"""
        assertEquals(4, Reviews.parse(review(4, 1796500000)).reviews["seller:qa"]!!.items.single().rating)
        assertTrue(runCatching { Reviews.parse(review(9, 1796500000)) }.isFailure)
        assertTrue(runCatching { Reviews.parse(review(4, Long.MAX_VALUE)) }.isFailure)
    }
}
