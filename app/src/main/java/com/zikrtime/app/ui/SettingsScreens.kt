@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)

package com.zikrtime.app.ui

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.ui.graphics.Color
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.vector.rememberVectorPainter
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.app.NotificationManagerCompat
import com.zikrtime.app.BuildConfig
import com.zikrtime.app.R
import com.zikrtime.app.alarm.FajrAlarm
import com.zikrtime.app.data.Cities
import com.zikrtime.app.data.City
import com.zikrtime.app.data.Store
import com.zikrtime.app.i18n.Lang
import com.zikrtime.app.prayer.AdhanSound
import com.zikrtime.app.prayer.AsrMadhab
import com.zikrtime.app.prayer.CalcMethod
import com.zikrtime.app.prayer.OnlineTimes
import com.zikrtime.app.prayer.Prayer
import com.zikrtime.app.prayer.PrayerAlarms
import com.zikrtime.app.prayer.PrayerSchedule
import kotlinx.coroutines.launch
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId
import com.zikrtime.app.prayer.RegionalTimes
import java.time.LocalDate

/** Вкладка «Ещё»: все настройки и дополнительные функции. */
@Composable
fun MoreScreen() {
    val nav = LocalNav.current
    val context = LocalContext.current
    // Ссылку «Поддержать проект» берём из списка мест (обновляется не чаще раза в минуту).
    androidx.compose.runtime.LaunchedEffect(Unit) { com.zikrtime.app.data.Places.refresh(context) }
    val current = Lang.saved(context)
    val languageName = Lang.supported.firstOrNull { it.code == current }?.nativeName ?: stringResource(R.string.language_system)

    HorizonSection(title = sectionCopy(SectionClarity.Settings),
        subtitle = sectionCopy(SectionClarity.SettingsIntro),
        image = if (com.zikrtime.app.ui.theme.LocalDarkTheme.current) R.drawable.horizon_portrait_night else R.drawable.horizon_portrait_day,
        heroHeight = 220.dp,
        hero = {
            Spacer(Modifier.height(8.dp))
            AppearanceSegments()
        }) {
        ZCard(padding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)) {
            Column(Modifier.testTag("settings_guide").semantics { testTagsAsResourceId = true }) {
                SettingRow(
                    title = stringResource(R.string.guide_title),
                    subtitle = stringResource(R.string.guide_settings_hint),
                    icon = rememberVectorPainter(Icons.Default.Info),
                    onClick = { nav.open(Screen.GUIDE) },
                )
            }
        }
        SectionLabel(uiCopy(UiCopy0823.PrayerSettings))
        ZCard(padding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)) {
            SettingRow(
                title = stringResource(R.string.settings_city),
                subtitle = Cities.displayName(context, Store.location),
                icon = rememberVectorPainter(Icons.Default.LocationOn),
                onClick = { nav.open(Screen.CITY) },
            )
            SettingRow(
                title = stringResource(R.string.settings_prayer_times),
                subtitle = uiCopy(UiCopy0823.PrayerSettingsHint),
                icon = painterResource(R.drawable.ic_calc),
                onClick = { nav.open(Screen.PRAYER_SETTINGS) },
            )
            SettingRow(
                title = stringResource(R.string.alarm_title),
                subtitle = if (Store.alarmEnabled) stringResource(R.string.alarm_status_on, Store.alarmOffsetMinutes)
                else stringResource(R.string.state_off),
                icon = painterResource(R.drawable.ic_alarm),
                onClick = { nav.open(Screen.ALARM) },
            )
        }
        ZCard(padding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)) {
            SettingRow(
                title = sectionCopy(SectionClarity.Limits),
                subtitle = uiCopy(UiCopy0823.FocusSettingsHint),
                icon = painterResource(R.drawable.ic_nav_focus),
                onClick = { nav.tab = Tab.FOCUS },
            )
        }
        SectionLabel(stringResource(R.string.group_application))
        ZCard(padding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)) {
            SettingRow(
                title = stringResource(R.string.settings_language),
                subtitle = languageName,
                icon = painterResource(R.drawable.ic_language),
                onClick = { nav.open(Screen.LANGUAGE) },
            )
        }
        ZCard(onClick = { nav.open(Screen.PROGRESS) },
            modifier = Modifier.testTag("settings_personal_progress").semantics { testTagsAsResourceId = true }) {
            PersonalProgressSetting()
            TextButton(onClick = { nav.open(Screen.PROGRESS) }) {
                Text(stringResource(R.string.progress_settings))
            }
        }
        SectionLabel(sectionCopy(SectionClarity.OtherSections))
        val destinations = listOf(
            Triple(R.string.quran_title, R.drawable.ic_nav_knowledge, Screen.QURAN),
            Triple(R.string.tasbih_title, R.drawable.ic_tasbih, Screen.TASBIH),
            Triple(R.string.qibla_title, R.drawable.ic_qibla, Screen.QIBLA),
            Triple(R.string.places_title, R.drawable.ic_mosque, Screen.PLACES),
            Triple(R.string.ramadan_title, R.drawable.ic_prayer_isha, Screen.RAMADAN),
            Triple(R.string.zakat_title, R.drawable.ic_calc, Screen.ZAKAT),
        )
        ZCard(padding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)) {
            destinations.forEach { (title, icon, screen) ->
                val hint = when (screen) {
                    Screen.QURAN -> SectionClarity.QuranHint
                    Screen.TASBIH -> SectionClarity.TasbihHint
                    Screen.QIBLA -> SectionClarity.QiblaHint
                    Screen.PLACES -> SectionClarity.PlacesHint
                    Screen.RAMADAN -> SectionClarity.RamadanHint
                    Screen.ZAKAT -> SectionClarity.ZakatHint
                    else -> SectionClarity.ProgressHint
                }
                DestinationRow(stringResource(title), icon, sectionCopy(hint)) { nav.open(screen) }
            }
        }
        SectionLabel(uiCopy(UiCopy0823.HelpAndSupport))
        FeedbackButton("app")
        DonateCard(prominent = true)
        ZCard(padding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)) {
            SettingRow(
                title = stringResource(R.string.about_title),
                subtitle = stringResource(R.string.about_version, BuildConfig.VERSION_NAME),
                icon = rememberVectorPainter(Icons.Default.Info),
                onClick = { nav.open(Screen.ABOUT) },
            )
        }
    }
}

// ---------------- Язык ----------------

@Composable
fun LanguageScreen() {
    val nav = LocalNav.current
    val context = LocalContext.current
    val activity = context as? Activity
    val current = Lang.saved(context)
    ScreenScaffold(title = stringResource(R.string.settings_language), onBack = { nav.back() }) {
        ZCard(padding = PaddingValues(vertical = 6.dp, horizontal = 8.dp)) {
            LanguageList(current = current, onPick = { code -> activity?.let { Lang.set(it, code) } })
        }
        Text(
            stringResource(R.string.language_note),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
fun LanguageList(current: String, onPick: (String) -> Unit, includeSystem: Boolean = true) {
    val options = buildList {
        if (includeSystem) add("" to stringResource(R.string.language_system))
        Lang.supported.forEach { add(it.code to it.nativeName) }
    }
    options.forEach { (code, name) ->
        RadioLine(text = name, selected = current == code, onClick = { onPick(code) })
    }
}

@Composable
fun RadioLine(text: String, selected: Boolean, subtitle: String? = null, onClick: () -> Unit) {
    val choice = stringResource(if (selected) R.string.a11y_choice_selected else R.string.a11y_choice_unselected)
    Row(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(if (selected) MaterialTheme.colorScheme.primaryContainer.copy(alpha = .7f) else Color.Transparent)
            .semantics { stateDescription = choice }
            .selectable(selected = selected, role = Role.RadioButton, onClick = onClick)
            .heightIn(min = 52.dp).padding(vertical = 6.dp, horizontal = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RadioButton(selected = selected, onClick = null)
        Spacer(Modifier.width(4.dp))
        Column(Modifier.weight(1f)) {
            Text(text, style = MaterialTheme.typography.bodyLarge)
            if (subtitle != null) Text(subtitle, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

// ---------------- Город ----------------

@Composable
fun CityScreen() {
    val nav = LocalNav.current
    val context = LocalContext.current
    var picked by androidx.compose.runtime.saveable.rememberSaveable { mutableStateOf(false) }
    androidx.activity.compose.BackHandler(enabled = picked) { picked = false }
    ScreenScaffold(title = stringResource(R.string.settings_city), onBack = {
        if (picked) picked = false else nav.back()
    }, scene = if (picked) null else R.drawable.horizon_dawn, scrollKey = picked) {
        if (picked) {
            CityScheduleCard()
            PrimaryButton(stringResource(R.string.action_done), onClick = { nav.back() },
                modifier = Modifier.testTag("city_schedule_done").semantics { testTagsAsResourceId = true })
            return@ScreenScaffold
        }
        CityPicker(onPicked = { city ->
            Store.setLocation(city)
            PrayerAlarms.scheduleNext(context)
            FajrAlarm.schedule(context)
            com.zikrtime.app.widget.Widgets.updateAll(context)
            OnlineTimes.refreshSchedule(context)
            picked = true
        })
    }
}

/** Выбор города: геолокация, поиск и список по странам. Используется и при первом запуске. */
@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
@Composable
fun CityPicker(onPicked: (City) -> Unit) {
    val context = LocalContext.current
    val lang = Lang.content(context)
    val (groups, cities) = remember { Cities.load(context) }
    var query by androidx.compose.runtime.saveable.rememberSaveable { mutableStateOf("") }
    var locating by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val noLocation = stringResource(R.string.city_locate_failed)
    val noPermission = stringResource(R.string.city_locate_denied)
    val myLocation = stringResource(R.string.city_my_location)
    val focusManager = LocalFocusManager.current
    val searchKeyboard = LocalSoftwareKeyboardController.current
    val firstResult = remember { BringIntoViewRequester() }
    var editing by remember { mutableStateOf(false) }
    val keyboardHeight = WindowInsets.ime.getBottom(LocalDensity.current)

    // A slow reverse geocoder must never overwrite a later manual selection.
    var alive by remember { mutableStateOf(true) }
    androidx.compose.runtime.DisposableEffect(Unit) { onDispose { alive = false } }
    fun locate() {
        if (!alive) return
        locating = true
        error = null
        LocationHelper.requestOnce(context) { loc ->
            if (!alive || !locating) return@requestOnce
            if (loc == null) {
                locating = false
                error = noLocation
            } else {
                LocationHelper.placeName(context, loc) { name ->
                    if (!alive || !locating) return@placeName
                    locating = false
                    onPicked(City(null, name ?: myLocation, loc.latitude, loc.longitude))
                }
            }
        }
    }

    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) locate() else error = noPermission
    }

    TonalButton(
        text = if (locating) stringResource(R.string.city_locating) else stringResource(R.string.city_locate),
        enabled = !locating,
        onClick = {
            if (LocationHelper.hasPermission(context)) locate() else permission.launch(Manifest.permission.ACCESS_COARSE_LOCATION)
        },
    )
    error?.let { StatePanel(it, icon = R.drawable.ic_pin, error = true) }

    OutlinedTextField(
        value = query,
        onValueChange = { query = it },
        leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
        label = { Text(stringResource(R.string.city_search)) },
        singleLine = true,
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
        // Keep the search field focused until Enter is released. Transferring focus on
        // key-down can route the key-up click to the geolocation permission button.
        keyboardActions = KeyboardActions(onSearch = { searchKeyboard?.hide() }),
        shape = RoundedCornerShape(16.dp),
        modifier = Modifier.fillMaxWidth().testTag("city_search")
            .onFocusChanged { editing = it.isFocused }
            .onPreviewKeyEvent { event ->
                val key = event.nativeKeyEvent
                if (key.keyCode == android.view.KeyEvent.KEYCODE_ENTER ||
                    key.keyCode == android.view.KeyEvent.KEYCODE_NUMPAD_ENTER) {
                    if (key.action == android.view.KeyEvent.ACTION_UP) searchKeyboard?.hide()
                    true
                } else false
            },
    )

    val q = query.trim()
    val matches = remember(cities, q) {
        cities.filter { c -> q.isEmpty() || c.names.values.any { it.contains(q, ignoreCase = true) } }
    }
    val firstId = groups.firstNotNullOfOrNull { group -> matches.firstOrNull { it.group == group.id }?.id }
    // TextField keeps the caret in view. Also reveal the first match above the open IME.
    LaunchedEffect(q, editing, keyboardHeight) {
        if (editing && q.isNotEmpty() && keyboardHeight > 0) {
            withFrameNanos { }
            firstResult.bringIntoView()
        }
    }
    if (q.isNotEmpty() && matches.isEmpty()) {
        Box(Modifier.bringIntoViewRequester(firstResult)) {
            StatePanel(stringResource(R.string.search_nothing), icon = R.drawable.ic_pin,
                action = stringResource(R.string.action_reset), onAction = { query = "" })
        }
    }
    val currentId = Store.location.id
    val selectedLabel = stringResource(R.string.a11y_choice_selected)
    val unselectedLabel = stringResource(R.string.a11y_choice_unselected)
    groups.forEach { group ->
        val list = matches.filter { it.group == group.id }
        if (list.isNotEmpty()) {
            SectionLabel(group.names[lang] ?: group.names.getValue("en"))
            ZCard(padding = PaddingValues(vertical = 4.dp, horizontal = 8.dp)) {
                list.forEachIndexed { i, c ->
                    if (i > 0) HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f))
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .then(if (c.id == firstId) Modifier.bringIntoViewRequester(firstResult) else Modifier)
                            .testTag("choose_city_${c.id}").semantics {
                                testTagsAsResourceId = true
                                stateDescription = if (c.id == currentId) selectedLabel else unselectedLabel
                            }
                            .selectable(selected = c.id == currentId, role = Role.RadioButton) {
                                locating = false
                                focusManager.clearFocus()
                                onPicked(c.toCity(lang))
                            }
                            .heightIn(min = 52.dp)
                            .padding(horizontal = 12.dp, vertical = 14.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(c.names[lang] ?: c.names.getValue("en"), style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
                        if (c.id == currentId) {
                            Icon(painterResource(R.drawable.ic_check), contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(20.dp))
                        }
                    }
                }
            }
        }
    }
}

// ---------------- Время намаза ----------------

@Composable
fun PrayerSettingsScreen() {
    val nav = LocalNav.current
    val context = LocalContext.current
    val resume = AppEvents.resumeCount
    val notificationsAllowed = remember(resume) { NotificationManagerCompat.from(context).areNotificationsEnabled() }
    val exactAllowed = remember(resume) { PrayerAlarms.canScheduleExact(context) }
    val notifPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { AppEvents.resumeCount++ }

    fun reload() {
        PrayerAlarms.scheduleNext(context)
        FajrAlarm.schedule(context)
        com.zikrtime.app.widget.Widgets.updateAll(context)
        OnlineTimes.refreshSchedule(context)
    }

    ScreenScaffold(title = stringResource(R.string.settings_prayer_times), onBack = { nav.back() }) {
        CityScheduleCard()
        if (RegionalTimes.cityId() == null) {
            var input by remember(Store.location, OnlineTimes.manualZone()) {
                mutableStateOf(OnlineTimes.manualZone()?.id.orEmpty())
            }
            val parsed = remember(input) { runCatching { java.time.ZoneId.of(input.trim()) }.getOrNull() }
            ZCard {
                OutlinedTextField(value = input, onValueChange = { input = it },
                    label = { Text(stringResource(R.string.regional_gps_zone)) },
                    placeholder = { Text(PrayerSchedule.zone().id) }, singleLine = true,
                    isError = input.isNotBlank() && parsed == null, modifier = Modifier.fillMaxWidth())
                Row {
                    TextButton(onClick = { OnlineTimes.setManualZone(parsed); reload() },
                        enabled = parsed != null && parsed != OnlineTimes.manualZone()) { Text(stringResource(R.string.action_done)) }
                    if (OnlineTimes.manualZone() != null) TextButton(onClick = { OnlineTimes.setManualZone(null); reload() }) {
                        Text(stringResource(R.string.action_reset))
                    }
                }
            }
        }
        ZCard {
            SwitchRow(
                title = stringResource(R.string.prayer_source_online),
                subtitle = stringResource(R.string.regional_network_hint),
                checked = Store.onlineTimes,
                onChange = {
                    Store.onlineTimes = it
                    reload()
                },
            )
        }

        SectionLabel(stringResource(R.string.prayer_notifications))
        ZCard {
            SwitchRow(
                title = stringResource(R.string.prayer_notify),
                checked = Store.prayerNotifications,
                icon = rememberVectorPainter(Icons.Default.Notifications),
                onChange = {
                    Store.prayerNotifications = it
                    PrayerAlarms.scheduleNext(context)
                },
            )
            if (Store.prayerNotifications && AdhanSound.available(context)) {
                SwitchRow(
                    title = stringResource(R.string.prayer_notify_adhan),
                    subtitle = stringResource(R.string.prayer_notify_adhan_hint),
                    checked = Store.notificationAdhan,
                    onChange = { Store.notificationAdhan = it },
                )
                if (Store.notificationAdhan) {
                    Text(
                        stringResource(R.string.prayer_notify_voice),
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.padding(start = 4.dp, top = 6.dp),
                    )
                    AdhanVoiceList(selected = Store.notificationVoice, onSelect = { Store.notificationVoice = it }, includeSystem = false)
                }
            }
            SwitchRow(
                title = stringResource(R.string.reading_other_friday),
                subtitle = stringResource(R.string.reading_other_friday_hint),
                checked = Store.fridayReminders,
                onChange = {
                    Store.fridayReminders = it
                    com.zikrtime.app.prayer.FridayReminders.schedule(context)
                },
            )
            PrayerSignalSettings()
            if (Store.prayerNotifications && !notificationsAllowed) {
                Text(stringResource(R.string.perm_notifications_off), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                TextButton(onClick = {
                    if (Build.VERSION.SDK_INT >= 33) notifPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
                    else context.startActivity(
                        Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, context.packageName)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                    )
                }) { Text(stringResource(R.string.action_allow)) }
            }
            if (!exactAllowed && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                Text(stringResource(R.string.perm_exact_text), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                TextButton(onClick = {
                    context.startActivity(
                        Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM, Uri.parse("package:${context.packageName}"))
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                    )
                }) { Text(stringResource(R.string.action_allow)) }
            }
        }

        PrayerCheckReminderSettingsCard()
    }
}

internal fun fmtAngle(a: Double): String = if (a % 1.0 == 0.0) a.toInt().toString() else a.toString()

// ---------------- О приложении ----------------

@Composable
fun AboutScreen() {
    val nav = LocalNav.current
    ScreenScaffold(title = stringResource(R.string.about_title), onBack = { nav.back() }, scene = R.drawable.azkar_morning) {
        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
            AppIconImage(Modifier.size(96.dp))
            Spacer(Modifier.height(12.dp))
            Text(stringResource(R.string.app_name), style = MaterialTheme.typography.headlineSmall)
            Text(stringResource(R.string.slogan), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.secondary)
            Text(stringResource(R.string.about_version, BuildConfig.VERSION_NAME), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        AboutBlock(stringResource(R.string.about_privacy_title), stringResource(R.string.about_privacy_text))
        AboutBlock(stringResource(R.string.about_times_title), stringResource(R.string.about_schedule_sources))
        AboutBlock(stringResource(R.string.about_quiz_title), stringResource(R.string.about_quiz_text))
        AboutBlock(stringResource(R.string.about_licenses_title), stringResource(R.string.about_current_audio_licenses))
    }
}

@Composable
private fun AboutBlock(title: String, text: String) {
    Column(Modifier.padding(vertical = 10.dp)) {
        Text(title, style = MaterialTheme.typography.titleMedium)
        Spacer(Modifier.height(6.dp))
        Text(text, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
fun LoadingBox() {
    Row(Modifier.fillMaxWidth().padding(24.dp), horizontalArrangement = Arrangement.Center) { CircularProgressIndicator() }
}

/** Иконка приложения из двух слоёв (фон и рисунок) — painterResource не умеет адаптивные иконки. */
@Composable
fun AppIconImage(modifier: Modifier = Modifier) {
    androidx.compose.foundation.layout.Box(
        modifier.clip(RoundedCornerShape(24.dp)),
        contentAlignment = Alignment.Center,
    ) {
        // Слои 108×108, видимая часть — центральные 72×72, поэтому увеличиваем в 1,5 раза.
        Image(painterResource(R.drawable.ic_launcher_background), contentDescription = null, modifier = Modifier.fillMaxSize().scale(1.5f))
        Image(painterResource(R.drawable.ic_launcher_foreground), contentDescription = null, modifier = Modifier.fillMaxSize().scale(1.5f))
    }
}
