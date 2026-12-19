package com.zikrtime.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.zikrtime.app.R
import com.zikrtime.app.data.Store
import com.zikrtime.app.data.ZakatAmounts
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId
import com.zikrtime.app.ui.theme.Cream
import com.zikrtime.app.ui.theme.Gold
import com.zikrtime.app.ui.theme.Tabular
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.text.NumberFormat
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

private const val KEY = "zakat_inputs"

/** Учётные цены ЦБ РФ на золото и серебро (₽ за грамм): последняя дата за 10 дней. */
private fun cbrMetalPrices(): ZakatAmounts.Quote? {
    val fmt = DateTimeFormatter.ofPattern("dd/MM/yyyy", Locale.ROOT)
    val to = LocalDate.now(java.time.ZoneId.of("Europe/Moscow"))
    val url = "https://www.cbr.ru/scripts/xml_metall.asp?date_req1=${to.minusDays(10).format(fmt)}&date_req2=${to.format(fmt)}"
    val conn = URL(url).openConnection() as HttpURLConnection
    conn.connectTimeout = 10_000
    conn.readTimeout = 15_000
    try {
        if (conn.responseCode != 200) return null
        val xml = conn.inputStream.bufferedReader(Charsets.ISO_8859_1).use { r ->
            val chunk = CharArray(4096)
            val text = StringBuilder()
            while (true) {
                val n = r.read(chunk)
                if (n < 0) break
                if (text.length + n > 150_000) return null
                text.append(chunk, 0, n)
            }
            text.toString()
        }
        return ZakatAmounts.quote(xml, to)
    } finally {
        conn.disconnect()
    }
}

@Composable
@OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
fun ZakatScreen() {
    val nav = LocalNav.current
    val scope = rememberCoroutineScope()
    val fields = listOf(
        "cash" to R.string.zakat_cash,
        "bank" to R.string.zakat_bank,
        "goods" to R.string.zakat_goods,
        "owed" to R.string.zakat_owed,
        "gold_g" to R.string.zakat_gold_g,
        "silver_g" to R.string.zakat_silver_g,
        "debts" to R.string.zakat_debts,
        "gold_price" to R.string.zakat_gold_price,
        "silver_price" to R.string.zakat_silver_price,
    )
    val values = remember {
        mutableStateMapOf<String, String>().apply {
            runCatching { JSONObject(Store.getRaw(KEY) ?: "{}") }.getOrNull()?.let { o -> o.keys().forEach { put(it, o.optString(it, "")) } }
        }
    }
    var bySilver by remember { mutableStateOf(values["by"] == "silver") }
    var loading by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    var priceRevision by remember { mutableStateOf(0) }
    val pricesDate = values["priceDate"]?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
    val invalid = fields.any { ZakatAmounts.amount(values[it.first]) == null }

    fun save() {
        Store.putRaw(KEY, JSONObject(values.toMap() + ("by" to if (bySilver) "silver" else "gold")).toString())
    }
    fun loadPrices() {
        if (loading) return
        val requestRevision = priceRevision
        loading = true
        failed = false
        scope.launch {
            val p = withContext(Dispatchers.IO) { runCatching { cbrMetalPrices() }.getOrNull() }
            loading = false
            if (requestRevision != priceRevision) return@launch
            failed = p == null
            if (p != null) {
                values["gold_price"] = p.gold.toPlainString()
                values["silver_price"] = p.silver.toPlainString()
                values["priceDate"] = p.date.toString()
                save()
            }
        }
    }
    fun editField(key: String, raw: String) {
        if (key == "gold_price" || key == "silver_price") {
            priceRevision++
            values.remove("priceDate")
            failed = false
        }
        values[key] = raw
        save()
    }
    LaunchedEffect(Unit) {
        if (values["gold_price"].isNullOrBlank() && values["silver_price"].isNullOrBlank()) loadPrices()
    }

    val result = ZakatAmounts.calculate(values, bySilver)
    val money = remember { NumberFormat.getNumberInstance(Locale("ru")).apply { maximumFractionDigits = 2 } }

    ScreenScaffold(title = stringResource(R.string.zakat_title), onBack = { nav.back() }) {
        // Итог
        LandscapePanel(R.drawable.shop_market) {
            Column(Modifier.padding(22.dp)) {
                Text(stringResource(R.string.zakat_due), style = MaterialTheme.typography.labelLarge, color = Cream.copy(alpha = 0.85f))
                val amount = result?.let { money.format(it.due) + " ₽" } ?: "—"
                Text(amount, fontSize = if (amount.length > 10) 24.sp else 38.sp, fontWeight = FontWeight.Light, color = Gold, style = Tabular)
                Spacer(Modifier.height(6.dp))
                Text(
                    when {
                        invalid -> stringResource(R.string.zakat_invalid_value)
                        result == null -> stringResource(R.string.zakat_need_prices)
                        result.assets >= result.nisab -> stringResource(R.string.zakat_above, money.format(result.assets), money.format(result.nisab))
                        else -> stringResource(R.string.zakat_below, money.format(result.assets), money.format(result.nisab))
                    },
                    style = MaterialTheme.typography.bodyMedium,
                    color = Cream,
                )
            }
        }

        ZCard {
            Text(stringResource(R.string.zakat_assets), style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(8.dp))
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                fields.take(7).forEach { (k, label) -> MoneyField(k, values[k].orEmpty(), stringResource(label)) { editField(k, it) } }
            }
        }

        ZCard {
            Text(stringResource(R.string.zakat_nisab), style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(8.dp))
            androidx.compose.foundation.layout.FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(selected = !bySilver, onClick = { bySilver = false; save() }, label = { Text(stringResource(R.string.zakat_by_gold)) })
                FilterChip(selected = bySilver, onClick = { bySilver = true; save() }, label = { Text(stringResource(R.string.zakat_by_silver)) })
            }
            Spacer(Modifier.height(10.dp))
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                fields.drop(7).forEach { (k, label) -> MoneyField(k, values[k].orEmpty(), stringResource(label)) { editField(k, it) } }
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    if (pricesDate == null) stringResource(R.string.zakat_price_entry)
                    else stringResource(R.string.zakat_prices_cbr) + " " + pricesDate.format(DateTimeFormatter.ofPattern("dd.MM.uuuu", Locale.ROOT)),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                )
                TextButton(onClick = { loadPrices() }, enabled = !loading) {
                    Text(stringResource(if (loading) R.string.zakat_loading else R.string.zakat_update_prices))
                }
            }
        }

        if (failed) StatePanel(stringResource(R.string.zakat_prices_failed), icon = R.drawable.ic_calc, action = stringResource(R.string.action_refresh), onAction = { loadPrices() }, error = true)
        Text(stringResource(R.string.zakat_note), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
@OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)
private fun MoneyField(key: String, value: String, label: String, onChange: (String) -> Unit) {
    val error = ZakatAmounts.amount(value) == null
    OutlinedTextField(
        value = value,
        onValueChange = { v -> if (v.length <= 128) onChange(v) else onChange(v.take(128)) },
        isError = error,
        supportingText = if (error) ({ Text(stringResource(R.string.zakat_invalid_value)) }) else null,
        label = { Text(label) },
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
        shape = RoundedCornerShape(14.dp),
        modifier = Modifier.fillMaxWidth().testTag("zakat_$key").semantics { testTagsAsResourceId = true },
    )
}
