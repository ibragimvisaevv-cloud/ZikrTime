@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)
package com.zikrtime.app.ui

import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import java.time.LocalDate
import java.time.ZoneId
import kotlinx.coroutines.delay
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId
import androidx.compose.ui.semantics.Role
import androidx.core.graphics.drawable.toBitmap
import com.zikrtime.app.R
import com.zikrtime.app.data.Store
import com.zikrtime.app.screentime.AppInfo
import com.zikrtime.app.screentime.FocusPause
import com.zikrtime.app.screentime.BlockerService
import com.zikrtime.app.screentime.GuardService
import com.zikrtime.app.screentime.ScreenTime
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** Загруженный список приложений (общий для вкладки и экрана выбора). */
object AppsCache {
    var apps by mutableStateOf<List<AppInfo>?>(null)
}

@Composable
private fun ReloadLaunchableApps() {
    val context = LocalContext.current
    LaunchedEffect(AppEvents.resumeCount, context) {
        // App labels and installed launchers may change while this app was backgrounded.
        val loaded = withContext(Dispatchers.IO) { ScreenTime.launchableApps(context) }
        ScreenTime.ensureDefaultSelection(loaded)
        AppsCache.apps = loaded
    }
}

@Composable
fun FocusScreen() {
    val nav = LocalNav.current
    val context = LocalContext.current
    val resume = AppEvents.resumeCount
    val hasUsage = remember(resume) { ScreenTime.hasUsageAccess(context) }
    val hasService = remember(resume) { ScreenTime.isAccessibilityEnabled(context) }
    val hasOverlay = remember(resume) { GuardService.canDrawOverlays(context) }
    val canBlock = hasService || hasOverlay
    val pauseRevision = FocusPause.version
    val hasPauseNotifications = remember(resume,pauseRevision) { FocusPause.notificationsAvailable(context) }
    val pauseEnabled = remember(pauseRevision) { FocusPause.enabled(context) }
    val pauseStrict = remember(pauseRevision) { FocusPause.strict(context) }
    val pausePhrase = remember(pauseRevision) { FocusPause.phrase(context) }
    val running = BlockerService.running || GuardService.running
    val protectionUnavailable = (Store.blockingEnabled || pauseEnabled) && (!running || (pauseEnabled && FocusPause.deliveryFailed))
    var showDisclosure by rememberSaveable { mutableStateOf(false) }
    var showSettings by rememberSaveable { mutableStateOf(false) }
    var showPermissions by rememberSaveable { mutableStateOf(false) }

    LaunchedEffect(resume, pauseEnabled) { GuardService.sync(context) }
    ReloadLaunchableApps()
    var usedMillis by remember { mutableStateOf<Long?>(null) }
    var day by remember { mutableStateOf(LocalDate.now()) }
    LaunchedEffect(resume, Store.blockedPackages) {
        while (true) {
            val zone = ZoneId.systemDefault()
            day = LocalDate.now(zone)
            usedMillis = withContext(Dispatchers.IO) { ScreenTime.usedTodayMillis(context) }
            val midnight = day.plusDays(1).atStartOfDay(zone).toInstant().toEpochMilli()
            delay((midnight - System.currentTimeMillis()).coerceIn(1_000L, 60_000L))
        }
    }
    fun setLimits(enabled: Boolean) {
        Store.blockingEnabled = enabled
        if (!enabled) Store.testLockUntil = 0L
        GuardService.sync(context)
        BlockerService.recheck()
    }

    val used = (usedMillis ?: 0L) / 60_000
    val allowed = Store.allowedMinutes(day)
    val remaining = (allowed - used).coerceAtLeast(0)
    HorizonSection(title = clarityCopy(UiClarity0825.Limits), subtitle = sectionCopy(SectionClarity.LimitsIntro),
        image = R.drawable.focus_courtyard, heroHeight = 270.dp,
        hero = {
            Spacer(Modifier.height(8.dp))
            if (hasUsage) ProgressRing(progress = if (usedMillis == null) 0f else remaining.toFloat() / allowed.coerceAtLeast(1),
                modifier = Modifier.align(Alignment.CenterHorizontally).size(if (androidx.compose.ui.platform.LocalDensity.current.fontScale > 1.3f) 210.dp else 158.dp),
                stroke = 3.dp, color = Sand, track = Porcelain.copy(alpha = .24f)) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(if (usedMillis == null) "—" else remaining.toString(), color = Porcelain,
                        style = MaterialTheme.typography.displayLarge, fontSize = 64.sp)
                    Text(stringResource(R.string.unit_min), color = Sand, style = MaterialTheme.typography.titleMedium)
                }
            }
            Text(if (!hasUsage || usedMillis == null) stringResource(R.string.focus_no_access) else stringResource(R.string.focus_remaining),
                style = MaterialTheme.typography.titleMedium, color = Porcelain,
                textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
            if (!hasUsage) GoldButton(sectionCopy(SectionClarity.SetPhoneAccess), onClick = { showPermissions = true },
                modifier = Modifier.testTag("focus_setup").semantics { testTagsAsResourceId = true })
        }) {
        ZCard {
            Text(sectionCopy(SectionClarity.LimitMeaning), style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(12.dp))
            PrimaryButton(uiCopy(UiCopy0823.ChooseApps), onClick = { nav.open(Screen.APPS) },
                modifier = Modifier.testTag("focus_choose_apps").semantics { testTagsAsResourceId = true })
            Spacer(Modifier.height(8.dp))
            TonalButton(uiCopy(UiCopy0823.ConfigureLimits), onClick = { showSettings = true },
                modifier = Modifier.testTag("focus_settings_open").semantics { testTagsAsResourceId = true })
            Spacer(Modifier.height(12.dp))
            Text(when {
                Store.blockedPackages.isEmpty() -> uiCopy(UiCopy0823.NeedApps)
                !hasUsage || !canBlock -> uiCopy(UiCopy0823.NeedAccess)
                !Store.blockingEnabled && !pauseEnabled -> uiCopy(UiCopy0823.FocusOff)
                protectionUnavailable -> sectionCopy(SectionClarity.ProtectionInactive)
                else -> uiCopy(UiCopy0823.FocusReady)
            }, style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.primary,
                modifier = Modifier.testTag("focus_setup_status").semantics { testTagsAsResourceId = true })
            Text("${uiCopy(UiCopy0823.SelectedApps)} · ${Store.blockedPackages.size}",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            val selectedNames = AppsCache.apps.orEmpty().filter { it.packageName in Store.blockedPackages }.map { it.label }
            if (selectedNames.isNotEmpty()) Text(selectedNames.take(3).joinToString() + (if (selectedNames.size > 3) "…" else ""),
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (hasUsage && (!canBlock || protectionUnavailable)) {
                Spacer(Modifier.height(8.dp))
                TonalButton(sectionCopy(SectionClarity.SetPhoneAccess), onClick = { showPermissions = true },
                    modifier = Modifier.testTag("focus_permissions_open").semantics { testTagsAsResourceId = true })
            }
        }
        ZCard {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Column(Modifier.weight(1f)) {
                    Text(sectionCopy(SectionClarity.DailyTime), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(durationText(Store.dailyLimitMinutes.toLong()), style = MaterialTheme.typography.headlineSmall)
                }
                Column(Modifier.weight(1f)) {
                    Text(stringResource(R.string.focus_today), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(if (usedMillis == null) "—" else durationText(used), style = MaterialTheme.typography.headlineSmall)
                }
            }
            if (Store.bonusMinutes(day) > 0) Text(
                stringResource(R.string.focus_limit_bonus, durationText(Store.dailyLimitMinutes.toLong()), Store.bonusMinutes(day)),
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            HorizontalDivider(Modifier.padding(vertical = 12.dp), color = MaterialTheme.colorScheme.outlineVariant)
            SwitchRow(title = sectionCopy(SectionClarity.PauseSwitch),
                subtitle = stringResource(if (pauseStrict) R.string.pause_strict else R.string.pause_soft),
                checked = pauseEnabled, onChange = { FocusPause.setEnabled(context, it) })
            SwitchRow(title = sectionCopy(SectionClarity.LimitSwitch), subtitle = stringResource(R.string.focus_enable_hint),
                checked = Store.blockingEnabled, onChange = ::setLimits)
            if ((Store.blockingEnabled || pauseEnabled) && (!hasUsage || !canBlock)) {
                Text(stringResource(R.string.focus_need_permissions), style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error)
            }
        }
        if (Store.bonusMinutes(day) < Store.MAX_BONUS_MINUTES_PER_DAY) {
            TonalButton(stringResource(R.string.focus_earn_button, Store.BONUS_MINUTES_PER_ROUND), onClick = { nav.startQuiz(null) })
        }
    }
    if (showSettings) HorizonSheet(uiCopy(UiCopy0823.ConfigureLimits), { showSettings = false }) {
        Text(uiCopy(UiCopy0823.SetupIntro), style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
        SectionLabel("1. ${uiCopy(UiCopy0823.ChooseApps)}")
        ZCard {
            DestinationRow(uiCopy(UiCopy0823.ChooseApps), R.drawable.ic_nav_more,
                "${uiCopy(UiCopy0823.SelectedApps)} · ${Store.blockedPackages.size}") {
                showSettings = false
                nav.open(Screen.APPS)
            }
        }
        SectionLabel("2. ${sectionCopy(SectionClarity.DailyTime)}")
        ZCard {
            SliderRow(
                title = sectionCopy(SectionClarity.DailyTime),
                valueText = durationText(Store.dailyLimitMinutes.toLong()),
                value = Store.dailyLimitMinutes,
                range = 10..180,
                step = 5,
                onChange = { Store.dailyLimitMinutes = it },
            )
            Text(
                stringResource(R.string.focus_daily_limit_hint, Store.MAX_BONUS_MINUTES_PER_DAY),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        SectionLabel("3. ${sectionCopy(SectionClarity.PhoneAccess)}")
        ZCard {
            Text(sectionCopy(SectionClarity.AccessReason), style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(10.dp))
            TonalButton(sectionCopy(SectionClarity.SetPhoneAccess), onClick = {
                showSettings = false
                showPermissions = true
            }, modifier = Modifier.testTag("focus_permissions_open").semantics { testTagsAsResourceId = true })
        }
        ZCard {
            SwitchRow(
                title = sectionCopy(SectionClarity.LimitSwitch),
                subtitle = stringResource(R.string.focus_enable_hint),
                checked = Store.blockingEnabled,
                onChange = ::setLimits,
            )
            if (Store.blockingEnabled && !(hasUsage && canBlock)) {
                Text(
                    stringResource(R.string.focus_need_permissions),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                    modifier = Modifier.padding(start = 4.dp, top = 4.dp),
                )
            }
        }

        SectionLabel(sectionCopy(SectionClarity.Optional))
        ZCard {
            SwitchRow(
                title = stringResource(R.string.focus_prayer_lock),
                subtitle = stringResource(R.string.focus_prayer_lock_hint),
                checked = Store.prayerLockEnabled,
                onChange = { Store.prayerLockEnabled = it },
            )
            if (Store.prayerLockEnabled) {
                SliderRow(
                    title = stringResource(R.string.focus_prayer_lock_duration),
                    valueText = durationText(Store.prayerLockMinutes.toLong()),
                    value = Store.prayerLockMinutes,
                    range = 5..30,
                    step = 5,
                    onChange = { Store.prayerLockMinutes = it },
                )
            }
        }

        SectionLabel(uiCopy(UiCopy0823.PauseOptional))
        ZCard {
            SwitchRow(
                title = sectionCopy(SectionClarity.PauseSwitch),
                subtitle = stringResource(R.string.pause_enable_hint),
                checked = pauseEnabled,
                onChange = { FocusPause.setEnabled(context,it) },
            )
            // Both modes are explained before opt-in, not after intercepting another app.
            Text(stringResource(R.string.pause_soft_hint),style=MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(8.dp))
            Text(stringResource(R.string.pause_strict_hint),style=MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(8.dp))
            Text(
                stringResource(when {
                    !pauseEnabled -> R.string.pause_inactive
                    !hasUsage || !running || FocusPause.deliveryFailed -> R.string.pause_unavailable
                    else -> R.string.pause_running
                }),
                style=MaterialTheme.typography.bodySmall,
                color=if(pauseEnabled && (!hasUsage || !running || FocusPause.deliveryFailed)) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (pauseEnabled) {
                FilterChip(selected=!pauseStrict,onClick={FocusPause.setStrict(context,false)},label={Text(stringResource(R.string.pause_soft))})
                FilterChip(selected=pauseStrict,onClick={FocusPause.setStrict(context,true)},label={Text(stringResource(R.string.pause_strict))})
                Text(stringResource(R.string.pause_zikr),style=MaterialTheme.typography.titleSmall)
                listOf(R.string.zikr_1_name,R.string.zikr_2_name,R.string.zikr_3_name).forEachIndexed { index,label ->
                    FilterChip(selected=pausePhrase==index,onClick={FocusPause.setPhrase(context,index)},label={Text(stringResource(label))})
                }
                Text(stringResource(R.string.pause_foreground),style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.onSurfaceVariant)
                if (!hasPauseNotifications) {
                    Text(stringResource(R.string.perm_notifications_off),style=MaterialTheme.typography.bodySmall,color=MaterialTheme.colorScheme.error)
                    TextButton(onClick={ScreenTime.openSettings(context, Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE,context.packageName))}) { Text(stringResource(R.string.pause_settings)) }
                }
            }
        }

        // Проверка: на минуту соцсети закрываются, как во время намаза.
        if (Store.blockingEnabled) {
            val testEnd = Store.testLockUntil
            var testStarted by remember(testEnd, resume) {
                mutableStateOf(testEnd - System.currentTimeMillis() in 1L..60_000L)
            }
            LaunchedEffect(testEnd, resume) {
                if (testStarted) {
                    delay((testEnd - System.currentTimeMillis()).coerceIn(0L, 60_000L))
                    testStarted = false
                }
            }
            ZCard {
                Text(stringResource(R.string.focus_test_title), style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(4.dp))
                Text(
                    stringResource(if (testStarted) R.string.focus_test_running else R.string.focus_test_text),
                    style = MaterialTheme.typography.bodySmall,
                    color = if (testStarted) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(12.dp))
                TonalButton(stringResource(if (testStarted) R.string.action_done else R.string.focus_test_button), onClick = {
                    when {
                        testStarted -> Store.testLockUntil = 0L
                        Store.blockedPackages.isEmpty() -> {
                            showSettings = false
                            nav.open(Screen.APPS)
                        }
                        !hasUsage || !canBlock -> {
                            showSettings = false
                            showPermissions = true
                        }
                        else -> {
                            Store.testLockUntil = System.currentTimeMillis() + 60_000
                            GuardService.sync(context, checkNow = true)
                            BlockerService.recheck()
                        }
                    }
                }, modifier = Modifier.testTag("focus_test_toggle"))
            }
        }
    }

    if (showPermissions) HorizonSheet(sectionCopy(SectionClarity.PhoneAccess), { showPermissions = false }) {
        Text(sectionCopy(SectionClarity.AccessReason), style = MaterialTheme.typography.bodyMedium)
        ZCard {
            Text(uiCopy(UiCopy0823.PermissionHint), style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(12.dp))
            PermissionRow(
                title = stringResource(R.string.perm_usage_title),
                text = stringResource(R.string.perm_usage_text),
                granted = hasUsage,
                onGrant = { ScreenTime.openUsageAccessSettings(context) },
            )
            HorizontalDivider(Modifier.padding(vertical = 14.dp), color = MaterialTheme.colorScheme.outlineVariant)
            Text(stringResource(R.string.perm_block_ways), style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
            Spacer(Modifier.height(10.dp))
            PermissionRow(
                title = stringResource(R.string.perm_overlay_title),
                text = stringResource(R.string.perm_overlay_text),
                granted = hasOverlay,
                onGrant = {
                    ScreenTime.openSettings(context,
                        Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:${context.packageName}"))
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                    )
                },
            )
            Spacer(Modifier.height(14.dp))
            PermissionRow(
                title = stringResource(R.string.perm_service_title),
                text = stringResource(R.string.perm_service_text),
                granted = hasService,
                onGrant = { showDisclosure = true },
                actionTag = "focus_accessibility_disclosure",
            )
            HorizontalDivider(Modifier.padding(vertical = 14.dp), color = MaterialTheme.colorScheme.outlineVariant)
            // Экономия батареи останавливает защиту — просим разрешить работу в фоне.
            val power = context.getSystemService(android.os.PowerManager::class.java)
            val hasBattery = remember(resume) { power.isIgnoringBatteryOptimizations(context.packageName) }
            PermissionRow(
                title = stringResource(R.string.perm_battery_title),
                text = stringResource(R.string.perm_battery_text),
                granted = hasBattery,
                onGrant = {
                    ScreenTime.openSettings(context,
                        Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:${context.packageName}")))
                },
            )
            // Xiaomi / Redmi / POCO: отдельное разрешение «Всплывающие окна в фоне» и автозапуск.
            if (android.os.Build.MANUFACTURER.lowercase() in setOf("xiaomi", "redmi", "poco")) {
                Spacer(Modifier.height(12.dp))
                PermissionRow(
                    title = stringResource(R.string.perm_xiaomi_title),
                    text = stringResource(R.string.perm_xiaomi_text),
                    granted = false,
                    onGrant = {
                        val miui = Intent("miui.intent.action.APP_PERM_EDITOR")
                            .putExtra("extra_pkgname", context.packageName).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                        val details = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:${context.packageName}"))
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                        runCatching { context.startActivity(miui) }.onFailure { runCatching { context.startActivity(details) } }
                    },
                )
            }
        }

        PrimaryButton(stringResource(R.string.action_done), onClick = { showPermissions = false },
            modifier = Modifier.testTag("focus_permissions_done"))
    }

    if (showDisclosure) {
        HorizonDialog(
            onDismissRequest = { showDisclosure = false },
            title = { Text(stringResource(R.string.disclosure_title)) },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(stringResource(R.string.disclosure_text_1))
                    Text(stringResource(R.string.disclosure_text_2))
                    Text(stringResource(R.string.disclosure_text_3), style = MaterialTheme.typography.bodySmall)
                }
            },
            confirmButton = {
                Button(onClick = {
                    showDisclosure = false
                    ScreenTime.openAccessibilitySettings(context)
                }) { Text(stringResource(R.string.action_open_settings)) }
            },
            dismissButton = {
                TextButton(onClick = {
                    showDisclosure = false
                    ScreenTime.openSettings(context,
                        Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:${context.packageName}"))
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                    )
                }) { Text(stringResource(R.string.action_app_info)) }
            },
        )
    }
}

@Composable
fun PermissionRow(title: String, text: String, granted: Boolean, actionTag: String = "permission_grant", onGrant: () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
            if (granted) Icon(Icons.Default.CheckCircle, contentDescription = stringResource(R.string.state_granted), tint = MaterialTheme.colorScheme.primary)
        }
        Text(text, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (!granted) FilledTonalButton(onClick = onGrant, modifier = Modifier.heightIn(min = 48.dp).testTag(actionTag)) { Text(stringResource(R.string.action_open_settings)) }
    }
}

/** Выбор соцсетей для ограничения. */
@Composable
fun AppsScreen() {
    val nav = LocalNav.current
    val context = LocalContext.current
    var query by androidx.compose.runtime.saveable.rememberSaveable { mutableStateOf("") }
    ReloadLaunchableApps()
    ScreenScaffold(title = uiCopy(UiCopy0823.ChooseApps), onBack = { nav.back() },
        actions = {
            TextButton(onClick = { nav.back() }, modifier = Modifier.testTag("focus_apps_done")) {
                Text(stringResource(R.string.action_done))
            }
        }) {
        Text(uiCopy(UiCopy0823.SelectionSaved), style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text("${uiCopy(UiCopy0823.SelectedApps)} · ${Store.blockedPackages.size}",
            style = MaterialTheme.typography.titleMedium)
        OutlinedTextField(
            value = query,
            onValueChange = { query = it },
            leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
            placeholder = { Text(stringResource(R.string.action_search)) },
            singleLine = true,
            shape = RoundedCornerShape(16.dp),
            modifier = Modifier.fillMaxWidth(),
        )
        val apps = AppsCache.apps
        if (apps == null) {
            CircularProgressIndicator(Modifier.padding(20.dp))
        } else {
            val filtered = apps.filter { query.isBlank() || it.label.contains(query.trim(), ignoreCase = true) }
            if (filtered.isEmpty()) {
                StatePanel(stringResource(R.string.search_nothing), icon = R.drawable.ic_nav_focus, action = stringResource(R.string.action_reset), onAction = { query = "" })
            }
            ZCard(padding = androidx.compose.foundation.layout.PaddingValues(vertical = 6.dp, horizontal = 8.dp)) {
                filtered.forEach { app -> AppRow(app) }
            }
        }
    }
}

@Composable
private fun AppRow(app: AppInfo) {
    val context = LocalContext.current
    val checked = app.packageName in Store.blockedPackages
    val icon = remember(app.packageName) {
        runCatching { context.packageManager.getApplicationIcon(app.packageName).toBitmap(96, 96).asImageBitmap() }.getOrNull()
    }
    Row(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .toggleable(value = checked, role = Role.Checkbox, onValueChange = { selected ->
                Store.blockedPackages = Store.blockedPackages.let { if (selected) it + app.packageName else it - app.packageName }
                FocusPause.selectionChanged(context)
                GuardService.sync(context)
                BlockerService.recheck()
            })
            .heightIn(min = 64.dp)
            .testTag("focus_app_${app.packageName}").semantics { testTagsAsResourceId = true }
            .padding(horizontal = 8.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) {
            Image(icon, contentDescription = null, modifier = Modifier.size(40.dp).clip(RoundedCornerShape(10.dp)))
        } else {
            Surface(Modifier.size(40.dp), shape = RoundedCornerShape(10.dp), color = MaterialTheme.colorScheme.surfaceVariant) {}
        }
        Spacer(Modifier.width(14.dp))
        Column(Modifier.weight(1f)) {
            Text(app.label, style = MaterialTheme.typography.bodyLarge)
            if (app.packageName in ScreenTime.KNOWN_SOCIAL) {
                Text(stringResource(R.string.focus_social_label), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.secondary)
            }
        }
        Checkbox(checked = checked, onCheckedChange = null)
    }
}
