package com.zikrtime.app.data

import org.junit.Assert.*
import org.junit.Test
import java.time.LocalDate

class ZakatAmountsTest {
    @Test fun noSilentReplacementOrRoundingAtTheThreshold() {
        val gold = mapOf("gold_price" to "100,01")
        fun due(cash: String) = ZakatAmounts.calculate(gold + ("cash" to cash), false)!!.due.toPlainString()
        assertEquals("0", due("8500,84"))
        assertEquals("212.52", due("8\u202f500,85"))
        assertEquals("212.53", due("8 501"))
        assertEquals("212.53", due("٨٥٠١"))
        assertEquals("0.5", ZakatAmounts.amount(",5")?.toPlainString())
        assertNull(ZakatAmounts.calculate(gold, true))
        assertNull(ZakatAmounts.calculate(gold + ("silver_g" to "0,25"), false))
        val silver = mapOf("silver_price" to "1", "silver_g" to "595")
        assertEquals("14.88", ZakatAmounts.calculate(silver, true)!!.due.toPlainString())
        assertEquals(0, ZakatAmounts.calculate(silver + ("debts" to "999"), true)!!.assets.signum())
        val all = gold + mapOf("cash" to "100", "owed" to "800", "bank" to "1000", "goods" to "100",
            "gold_g" to "100", "silver_g" to "1.5", "silver_price" to "10", "debts" to "16")
        assertEquals("300.00", ZakatAmounts.calculate(all, false)!!.due.toPlainString())
    }

    @Test fun invalidInputCannotBecomeAPositiveAmountOrAnAccidentalZero() {
        for (invalid in listOf("-2", "1.2.3", "1,,4", "1e9", "NaN", "1a9", ".", "1 00", "0.1234567", "8".repeat(90))) {
            assertNull(invalid, ZakatAmounts.amount(invalid))
            assertNull(ZakatAmounts.calculate(mapOf("bank" to invalid, "gold_price" to "100"), false))
        }
    }

    @Test fun pairUsesActualQuoteDateAndRejectsFutureTruncatedAndStaleResults() {
        val date = LocalDate.of(2026, 12, 19)
        fun xml(day: String, code: Int, price: String) =
            """<Record Code="$code" Date="$day.12.2026"><Buy>$price</Buy></Record>"""
        val pair = xml("16", 1, "100,25") + xml("16", 2, "2,13")
        fun parse(s: String) = ZakatAmounts.quote("<Metall>$s</Metall>", date)
        val q = parse(xml("19", 1, "123") + pair + pair.replace("16.", "20."))!!
        assertEquals(date.minusDays(3), q.date)
        assertEquals("100.25", q.gold.toPlainString())
        assertEquals("2.13", q.silver.toPlainString())
        assertNull(parse(pair.replace("16.", "01.")))
        assertNull(parse(pair + xml("16", 1, "50")))
        assertNull(parse(xml("17", 1, "120") + xml("18", 2, "10")))
        assertNull(ZakatAmounts.quote("<Metall>$pair", date))
    }
}
