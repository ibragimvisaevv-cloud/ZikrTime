package com.zikrtime.app.data

import org.junit.Assert.*
import org.junit.Test

class ShopDeliveryTest {
    private val blank = """{"version":1,"categories":[],"sellers":[],"products":[]}"""
    private val seller = """{"id":"s","name":"Fixture","website":"https://example.invalid/shop","city":{"en":"","ru":"Грозный"}}"""
    private val product = """{"id":"p","seller":"s","title":{"ru":"Тест"},"images":["",null,"logo.jpg","logo.jpg"]}"""

    @Test fun anEmptyDeliveryNeedsAllListsAndAUsableVersion() {
        assertTrue(Shop.parseDelivery(blank).sellers.isEmpty())
        for (invalid in listOf("{}", """{"categories":[],"sellers":[]}""", blank.replace(":1", ":2"),
            blank.replace("sellers", "other"), blank.replace("products", "other"))) {
            assertTrue(runCatching { Shop.parseDelivery(invalid) }.isFailure)
        }
    }

    private fun catalog(sellers: String, products: String) =
        """{"categories":[],"sellers":[$sellers],"products":[$products]}"""

    @Test fun malformedDeliveryCannotReplaceAValidCache() {
        for (invalid in listOf(catalog("$seller,$seller", ""), catalog(seller, "$product,$product"),
            catalog("",product), catalog(seller.replace("Fixture", " "),product), catalog(seller,product.replace("Тест","")))) {
            assertTrue(runCatching { Shop.parseDelivery(invalid) }.isFailure)
        }
        val valid = Shop.parseDelivery(catalog(seller,product))
        assertEquals("Грозный",valid.sellers.single().city.get("en"))
        assertEquals("example.invalid",valid.sellers.single().websiteHost)
        assertEquals(listOf("logo.jpg"), valid.products.single().images)
    }

    @Test fun noRetrySuppressionByInvalidOrFutureTimestamps() {
        assertTrue(Shop.isFresh(true, 1, 60000))
        assertFalse(Shop.isFresh(true, 1, 60001))
        assertFalse(Shop.isFresh(true, 60001, 60000))
        assertFalse(Shop.isFresh(false, 60000, 60000))
    }

    @Test fun onlyHttpsSitesWithoutEmbeddedUserInfoAreShown() {
        for (bad in listOf("not a url", "tel:123", "http://example.invalid","https://user@example.invalid")) {
            assertNull(Shop.parseDelivery(catalog(seller.replace("https://example.invalid/shop",bad), "")).sellers.single().websiteHost)
        }
    }
}
