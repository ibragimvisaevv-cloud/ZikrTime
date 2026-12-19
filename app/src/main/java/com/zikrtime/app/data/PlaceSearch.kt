package com.zikrtime.app.data

/**
 * Search terms follow the selected place. The alias table helps people find a
 * verified OSM/curated entry under both the local and Russian settlement names.
 * It never creates a marker or attributes services to a mosque.
 */
internal object PlaceSearch {
    private val punctuation = Regex("[^\\p{L}\\p{N}]+")
    private val aliases = mapOf(
        "cur_berkat_zaytaeva" to "беркат юрт berkat yurt",
        "cur_berkat_dzhuma_baza" to "беркат юрт berkat yurt",
        "cur_berkat_dzhanaralieva" to "беркат юрт berkat yurt",
        "cur_tsentora_north_mosque" to "центора юрт tsentora yurt",
        "osmw1300587065" to "мескер юрт mesker yurt мескер эвлар",
        "osmw989047202" to "шали shali",
        "osmw248954098" to "аргун argun",
    )

    private fun normalize(value: String) = value.lowercase().replace('ё', 'е').replace(punctuation, " ").trim()

    private fun terms(query: String) = normalize(query).split(' ').filter(String::isNotBlank)

    fun searchable(place: Places.Place) = normalize(buildString {
        append(place.name).append(' ').append(place.address)
        aliases[place.id]?.let { append(' ').append(it) }
        if (place.kind == "mosque") append(" мечеть маьждиг mosque")
    })

    fun filter(source: List<Places.Place>, kind: String, query: String): List<Places.Place> {
        val words = terms(query)
        if (query.isNotBlank() && words.isEmpty()) return emptyList()
        if (words.isEmpty() && kind == "all") return source
        return source.filter { place ->
            val category = when (kind) {
                "mosque" -> place.kind == "mosque"
                "room" -> place.kind == "room" || place.kind == "mall"
                else -> true
            }
            category && words.all { it in place.searchable }
        }
    }

    // Public mosque street directory, not coordinates. Both municipal records list
    // these streets. Group by street because some have more than one prayer hall.
    // https://old.shalinsky.ru/rayon/svedeniya-o-mechetyakh-rayona.php
    const val MESKER_SOURCE = "https://mesker-yrt.ru/documents/pasport/pasport2024.pdf#page=10"
    private val meskerWords = setOf("мескер", "юрт", "mesker", "yurt", "эвлар")
    private val streets = listOf(
        "Алаудинова", "Аргунская", "Баширова", "Беноевская", "Вишнёвая",
        "Гудермесская", "Дзержинского", "Кадырова", "Кунта-Хаджи Кишиева",
        "Митаева", "Нурадилова", "Почтовая", "Пушкина", "Степная", "Туннельная", "Шерипова",
    )

    fun localStreets(lat: Double, lon: Double, kind: String, query: String): List<String> {
        if (kind == "room") return emptyList()
        val words = terms(query)
        // OSM way 1300587065 is a verified point within the village. Nearness is
        // used solely for directory visibility and never to position other places.
        val near = Places.distanceKm(lat, lon, 43.247785, 45.912997) <= 3.0
        if (!near && words.none { it == "мескер" || it == "mesker" }) return emptyList()
        val wanted = words.filterNot { it in meskerWords || it in listOf("село", "ул", "улица", "мечеть", "мечети", "mosque", "маьждиг") || it.all(Char::isDigit) }
        return streets.filter { street -> wanted.all { it in normalize(street) } }
    }

    fun externalSearch(kind: String, query: String): String {
        val q = query.trim()
        if (q.isEmpty()) return if (kind == "room") "молельная комната" else "мечеть"
        if (listOf("мечет", "молельн", "маьждиг", "mosque").any { q.contains(it, ignoreCase = true) }) return q
        return (if (kind == "room") "молельная комната " else "мечеть ") + q
    }
}
