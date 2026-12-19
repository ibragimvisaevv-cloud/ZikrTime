package com.zikrtime.app.data

import java.math.BigDecimal
import java.math.RoundingMode
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.ResolverStyle
import java.util.Locale

/** Exact decimal amounts. Missing quotes must never turn a holding into zero. */
internal object ZakatAmounts {
    data class Result(val assets: BigDecimal, val nisab: BigDecimal, val due: BigDecimal)
    data class Quote(val date: LocalDate, val gold: BigDecimal, val silver: BigDecimal)
    private val syntax = Regex("""(?:[0-9]{1,15}|[0-9]{1,3}(?: [0-9]{3}){1,4})(?:[.][0-9]{0,6})?""")
    private val fields = listOf("cash", "bank", "goods", "owed", "debts", "gold_g", "silver_g", "gold_price", "silver_price")

    fun amount(raw: String?): BigDecimal? {
        if (raw.isNullOrBlank()) return BigDecimal.ZERO
        if (raw.length > 64) return null
        val normalized = raw.trim().map { ch ->
            when (ch) {
                ',', '\u066b' -> '.'
                '\u00a0', '\u202f', '\u2009', '\u066c' -> ' '
                else -> ch.digitToIntOrNull()?.digitToChar() ?: ch
            }
        }.joinToString("").let { if (it.startsWith('.')) "0$it" else it }
        if (!syntax.matches(normalized) || raw.trim() in listOf(".", ",", "\u066b")) return null
        return normalized.replace(" ", "").toBigDecimalOrNull()
    }

    fun calculate(inputs: Map<String, String>, bySilver: Boolean): Result? {
        val n = fields.associateWith { key -> amount(inputs[key]) ?: return null }
        val gold = n.getValue("gold_price")
        val silver = n.getValue("silver_price")
        val wg = n.getValue("gold_g")
        val ws = n.getValue("silver_g")
        if ((!bySilver || wg.signum() > 0) && gold.signum() <= 0) return null
        if ((bySilver || ws.signum() > 0) && silver.signum() <= 0) return null
        val threshold = if (bySilver) silver * BigDecimal(595) else gold * BigDecimal(85)
        val assets = (n.getValue("cash") + n.getValue("bank") + n.getValue("goods") + n.getValue("owed") +
            wg * gold + ws * silver - n.getValue("debts")).max(BigDecimal.ZERO)
        val due = if (assets >= threshold) assets.multiply(BigDecimal("0.025")).setScale(2, RoundingMode.HALF_UP)
            else BigDecimal.ZERO
        return Result(assets, threshold, due)
    }

    private val record = Regex("""<Record\b([^>]*)>(.*?)</Record>""", RegexOption.DOT_MATCHES_ALL)
    private val datePattern = Regex("""\bDate=["'](\d{2}\.\d{2}\.\d{4})["']""")
    private val codePattern = Regex("""\bCode=["']([12])["']""")
    private val buyPattern = Regex("""<Buy>\s*([0-9.,]+)\s*</Buy>""")
    private val dateFormat = DateTimeFormatter.ofPattern("dd.MM.uuuu", Locale.ROOT).withResolverStyle(ResolverStyle.STRICT)

    /** Only two quotes published on the same day. Reject partial/ambiguous updates. */
    fun quote(xml: String, today: LocalDate): Quote? {
        if (xml.length > 150_000 || !xml.contains("</Metall>")) return null
        val pairs = mutableMapOf<LocalDate, MutableMap<String, BigDecimal>>()
        for (match in record.findAll(xml)) {
            val attributes = match.groupValues[1]
            val code = codePattern.find(attributes)?.groupValues?.get(1) ?: continue
            val dateStr = datePattern.find(attributes)?.groupValues?.get(1) ?: continue
            val date = runCatching { LocalDate.parse(dateStr, dateFormat) }.getOrNull() ?: continue
            if (date !in today.minusDays(10)..today) continue
            val raw = buyPattern.find(match.groupValues[2])?.groupValues?.get(1) ?: continue
            val value = amount(raw)?.takeIf { it.signum() > 0 } ?: continue
            val prev = pairs.getOrPut(date) { mutableMapOf() }.put(code, value)
            if (prev != null && prev != value) return null
        }
        val day = pairs.filterValues { it.size == 2 }.keys.maxOrNull() ?: return null
        val pair = pairs.getValue(day)
        return Quote(day, pair.getValue("1"), pair.getValue("2"))
    }
}
