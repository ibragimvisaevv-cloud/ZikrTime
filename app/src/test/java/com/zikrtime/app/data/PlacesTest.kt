package com.zikrtime.app.data

import org.junit.Assert.*
import org.junit.Test

class PlacesTest {
    private fun place(fields: String = ""): Places.Place = Places.parse(
        """{"places":[{"id":"osm_node_123","name":"Test","lat":55.7,"lon":37.6$fields}]}"""
    ).places.single()

    @Test fun missingFieldsStayUnknownAndTechnicalDatesDoNotBecomeConfirmation() {
        val p = place(",\"created\":123,\"updated\":456,\"imported_at\":\"2026-01-01\"")
        assertNull(p.wudu)
        assertNull(p.women)
        assertEquals("", p.hours)
        assertEquals("", p.entrance)
        assertEquals("", p.accessConditions)
        assertEquals("", p.source)
        assertEquals("", p.confirmedAt)
    }

    @Test fun booleansAreStrictAndExplicitUnknownOverridesLegacyGender() {
        for (token in listOf("null", "\"false\"", "\"true\"", "0", "1", "{}", "[]")) {
            val p = place(",\"who\":\"both\",\"wudu\":$token,\"women\":$token")
            assertNull("$token is not Boolean false", p.wudu)
            assertNull("$token is not a legacy gender value", p.women)
        }
        assertEquals(true, place(",\"wudu\":true,\"women\":true").wudu)
        assertEquals(false, place(",\"wudu\":false,\"women\":false").women)
        assertEquals(true, place(",\"who\":\"both\"").women)
        assertEquals(false, place(",\"who\":\"men\"").women)
        assertNull(place(",\"who\":\"all\"").women)
    }

    @Test fun optionalFieldsAreTextAndConfirmationMustBeAnActualIsoDate() {
        val p = place(",\"src\":\"osm\",\"access_conditions\":\"Ask reception\",\"entrance\":\"East\",\"source_details\":\"Phone call\",\"confirmed_at\":\"2026-01-01\"")
        assertEquals("osm", p.source)
        assertEquals("Ask reception", p.accessConditions)
        assertEquals("East", p.entrance)
        assertEquals("Phone call", p.sourceDetails)
        assertEquals("2026-01-01", p.confirmedAt)
        for (bad in listOf("2026-02-30", "2026-1-01", "123")) assertEquals("", Places.confirmedDate(bad))
        val malformed = place(",\"access_conditions\":null,\"entrance\":123,\"source_details\":false,\"hours\":null")
        assertEquals("", malformed.accessConditions)
        assertEquals("", malformed.entrance)
        assertEquals("", malformed.sourceDetails)
        assertEquals("", malformed.hours)
    }

    @Test fun malformedEntriesAndDuplicateIdsCannotBreakTheList() {
        val d = Places.parse("""{"places":[null,{},42,{"id":"bad","name":"Invalid","lat":95,"lon":0},{"id":"ok","name":"Valid","lat":0,"lon":0},{"id":"ok","name":"Duplicate","lat":1,"lon":1}]}""")
        assertEquals(listOf("ok"), d.places.map { it.id })
        assertEquals("Valid", d.places.single().name)
    }

    @Test fun unsupportedOldBackendDoesNotOfferAnUnavailableSubmissionFlow() {
        assertFalse(Places.parse("""{"places":[]}""").correctionsEnabled)
        assertFalse(Places.parse("""{"places":[],"corrections_enabled":"true"}""").correctionsEnabled)
        assertTrue(Places.parse("""{"places":[],"corrections_enabled":true}""").correctionsEnabled)
    }

    @Test fun correctionLinkPreservesExactIdAndRejectsUnsupportedPayloads() {
        assertEquals("https://t.me/ZikrTimeTestBot?start=fix_osm_node_123", Places.correctionUrl("ZikrTimeTestBot", "osm_node_123"))
        for (id in listOf("", "../x", "id&start=other", "x".repeat(49))) assertNull(Places.correctionUrl("ZikrTimeTestBot", id))
        assertNull(Places.correctionUrl("", "osm_node_123"))
        assertNull(Places.correctionUrl("bad/bot", "osm_node_123"))
    }

    @Test fun additionalSourcesKeepTheirIdentityAndRejectUnsafeLinks() {
        val p = place(",\"src\":\"wikidata\",\"source_url\":\"https://www.wikidata.org/wiki/Q123\",\"wikidata_url\":\"https://www.wikidata.org/wiki/Q123\"")
        assertEquals("wikidata", p.source)
        assertEquals("https://www.wikidata.org/wiki/Q123", p.sourceUrl)
        assertEquals(p.sourceUrl, p.wikidataUrl)
        assertEquals("https://www.openstreetmap.org/way/123", Places.sourceUrl("https://www.openstreetmap.org/way/123"))
        for (bad in listOf("javascript:alert(1)", "https://www.wikidata.org.evil.test/wiki/Q123", "https://www.wikidata.org/wiki/Q123?next=https://evil.test", "http://www.wikidata.org/wiki/Q123")) {
            assertEquals("", Places.sourceUrl(bad))
        }
        assertEquals("", place().sourceUrl)
    }
    @Test fun brokenCopyAndClockRollbackMustRetryAndIgnoreStaleMetadata() {
        assertFalse(Places.fresh(1_000_000L, 1000L, true))
        assertFalse(Places.fresh(1000L, 1001L, false))
        assertFalse(Places.fresh(1000L, 61000L, true))
        assertTrue(Places.fresh(1000L, 60999L, true))
        for (invalid in listOf("", "{}", """{"places":[null,42,{}]}""", """{"places":[""")) {
            assertNull(Places.decodeResponse(invalid))
        }
        assertEquals(0, Places.decodeResponse("""{"places":[]}""")!!.places.size)
    }

    @Test fun curatedReferenceIsAnActionButNotAnAccessVerification() {
        val link = "https://yandex.ru/maps/org/dzhuma_mechet/79884703054/"
        val row = place(",\"source_details\":\"Яндекс Карты · $link · HalalGuide\"")
        assertEquals(link, row.sourceUrl)
        assertEquals("Яндекс Карты · HalalGuide", row.sourceDetails)
        assertEquals("", row.confirmedAt)
        for (bad in listOf(link + "?redirect=example.org", link.replace(".ru/", ".ru.invalid/"), link.replace("https", "http"))) {
            assertEquals("", Places.sourceUrl(bad))
        }
    }

    @Test fun localAliasesWholeTokensAndCoLocatedFeaturesKeepIdentities() {
        val points = Places.parse("""{"places":[
            {"id":"cur_berkat_zaytaeva","kind":"mosque","name":"Мечеть","address":"Беркат-Юрт, улица Зайтаева","lat":43.325629,"lon":45.82248},
            {"id":"osmw1300587065","kind":"mosque","name":"Мескер-Эвлар доккха маьждиг","lat":43.247785,"lon":45.912997},
            {"id":"qa-room","kind":"room","name":"Room","lat":43.247785,"lon":45.912997},
            {"id":"qa-room","kind":"room","name":"Repeated id","lat":43.24,"lon":45.91}
        ]}""").places
        assertEquals(3, points.size)
        assertEquals(2, points.distinctBy { it.mapPosition }.size)
        assertEquals("qa-room", PlaceSearch.filter(points, "room", "").single().id)
        for (term in listOf("BERKAT-YURT", "беркат юрт", "Зайтаева, Беркат‑Юрт", "Беркат    юрт")) {
            assertEquals("cur_berkat_zaytaeva", PlaceSearch.filter(points, "all", term).single().id)
        }
        assertEquals("osmw1300587065", PlaceSearch.filter(points, "mosque", "Мескер-Юрт мечеть").single().id)
        assertTrue(PlaceSearch.filter(points, "room", "Мескер-Юрт").isEmpty())
        assertEquals(16, PlaceSearch.localStreets(43.247785, 45.912997, "all", "").distinct().size)
        assertEquals(listOf("Вишнёвая"), PlaceSearch.localStreets(55.7, 37.6, "mosque", "Мескер-Юрт Вишневая"))
        assertTrue(PlaceSearch.localStreets(55.7, 37.6, "all", "").isEmpty())
        assertTrue(PlaceSearch.localStreets(43.247785, 45.912997, "room", "").isEmpty())
        assertEquals("мечеть Беркат-Юрт", PlaceSearch.externalSearch("all", "Беркат-Юрт"))
        assertEquals("молельная комната", PlaceSearch.externalSearch("room", ""))
        assertEquals(20015.09, Places.distanceKm(0.0,0.0,0.0,180.0), 0.1)
    }
    @Test fun independentPointIsReadOnlyAndNeverDuplicatesAModeratedListing() {
        assertTrue(PlaceSearch.showAtagi(43.136,45.775,""))
        assertTrue(PlaceSearch.showAtagi(55.8,37.7,"Новые-Атаги"))
        assertFalse(PlaceSearch.showAtagi(55.8,37.7,""))
        val only = PlaceSearch.includeAtagi(emptyList())
        val point = only.single()
        assertTrue(point.referenceOnly)
        assertNull(point.wudu)
        assertNull(point.women)
        assertEquals("", point.confirmedAt)
        assertEquals(1, PlaceSearch.includeAtagi(only).size)
        assertEquals(point.id, PlaceSearch.filter(only, "mosque", "Novye Atagi").single().id)
        for (row in listOf(
            """{"id":"osmn4119294891","lat":43.13639,"lon":45.77465,"name":"Origin"}""",
            """{"id":"local","lat":43.13639,"lon":45.77465,"kind":"mosque","name":"Local"}""",
            """{"id":"link","lat":43.1,"lon":45.7,"wikidata_url":"https://www.wikidata.org/wiki/Q97441035","name":"Other"}""",
        )) {
            val current = Places.parse("""{"places":[$row]}""").places
            assertSame(current, PlaceSearch.includeAtagi(current))
        }
    }
}
