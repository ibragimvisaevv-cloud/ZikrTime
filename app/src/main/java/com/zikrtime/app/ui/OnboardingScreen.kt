package com.zikrtime.app.ui

import android.app.Activity
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.focusable
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.zikrtime.app.R
import com.zikrtime.app.data.City
import com.zikrtime.app.data.Store
import com.zikrtime.app.i18n.Lang

/** One scene, a readable foreground and five short steps. Permissions always remain optional. */
@Composable
fun OnboardingScreen(onCityChosen: (City) -> Unit) {
    val nav = LocalNav.current
    var step by rememberSaveable { mutableIntStateOf(nav.onboardingStep) }
    val context = LocalContext.current
    val activity = context as? Activity
    val current = Lang.saved(context)
    val motion = motionEnabled()
    // A previous page can stay composed during a transition. Ignore stale callbacks.
    val shownStep = step
    val previous: () -> Unit = {
        if (shownStep > 0 && step == shownStep) step = shownStep - 1
    }
    BackHandler(enabled = shownStep > 0, onBack = previous)
    val titles = listOf(R.string.app_name, R.string.onboarding_language_title, R.string.onboarding_city_title,
        R.string.settings_prayer_times, R.string.onboarding_perms_title)
    val spokenPage = stringResource(titles[shownStep])
    BoxWithConstraints(Modifier.fillMaxSize().testTag("onboarding_step_$shownStep")
        .semantics { paneTitle = spokenPage }) {
        val narrowHeight = maxHeight < 420.dp ||
            (shownStep == 2 && WindowInsets.ime.getBottom(LocalDensity.current) > 0)
        val reveal = if (LocalDensity.current.fontScale > 1.3f) 80.dp else if (step == 0) maxHeight * .40f else 112.dp
        SceneBackdrop(Modifier.fillMaxWidth().height(reveal + 200.dp))
        Column(Modifier.fillMaxSize().windowInsetsPadding(
            WindowInsets.safeDrawing.only(WindowInsetsSides.Top + WindowInsetsSides.Horizontal))) {
            // Reserve the available height for the field and the results while typing.
            if (!narrowHeight) {
                Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text("ZikrTime", style = MaterialTheme.typography.titleLarge, color = Porcelain, modifier = Modifier.weight(1f))
                    ThemeQuickButton(compact = true, onLandscape = true)
                }
                Spacer(Modifier.height((reveal - 72.dp).coerceAtLeast(8.dp)))
            }
            Column(Modifier.weight(1f).fillMaxWidth().clip(RoundedCornerShape(topStart = 34.dp, topEnd = 34.dp))
                .background(MaterialTheme.colorScheme.background).imePadding()) {
                Row(Modifier.fillMaxWidth().padding(start = 24.dp, end = 12.dp, top = 14.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(R.string.onboarding_steps, step + 1, 5), style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.secondary, modifier = Modifier.weight(1f))
                    if (shownStep > 0) TextButton(onClick = previous, modifier = Modifier.testTag("onboarding_back")) { Text(stringResource(R.string.action_back)) }
                }
                if (!narrowHeight) Row(Modifier.padding(horizontal = 24.dp, vertical = 10.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    repeat(5) { i -> Box(Modifier.weight(1f).height(3.dp).clip(CircleShape)
                        .background(if (i <= step) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant)) }
                }
                AnimatedContent(targetState = step, transitionSpec = {
                    fadeIn(tween(if (motion) 240 else 0)) togetherWith fadeOut(tween(if (motion) 120 else 0))
                }, modifier = Modifier.weight(1f), label = "onboarding") { page ->
                    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
                        verticalArrangement = Arrangement.spacedBy(20.dp)) {
                        val explore = remember(page, AppEvents.resumeCount) {
                            context.getSystemService(android.view.accessibility.AccessibilityManager::class.java)
                                ?.isTouchExplorationEnabled == true
                        }
                        val pageTitle = remember(page) { FocusRequester() }
                        LaunchedEffect(page, explore) {
                            if (explore) {
                                withFrameNanos { }
                                if (step == page) pageTitle.requestFocus()
                            }
                        }
                        Text(stringResource(titles[page]), style = MaterialTheme.typography.headlineLarge,
                            modifier = Modifier.semantics { heading() }.then(
                                if (explore) Modifier.focusRequester(pageTitle).focusable() else Modifier
                            ))
                        when (page) {
                            0 -> {
                                Text(stringResource(R.string.slogan), style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.secondary)
                                ZCard(color = MaterialTheme.colorScheme.secondaryContainer, padding = PaddingValues(16.dp)) {
                                    Text(clarityCopy(UiClarity0825.AppLimits), style = MaterialTheme.typography.titleMedium,
                                        color = MaterialTheme.colorScheme.onSecondaryContainer)
                                    Spacer(Modifier.height(4.dp))
                                    Text(focusLimitExplanation(), style = MaterialTheme.typography.bodyMedium,
                                        color = MaterialTheme.colorScheme.onSecondaryContainer)
                                }
                                listOf(R.drawable.ic_nav_prayer to R.string.onboarding_feature_times,
                                    R.drawable.ic_alarm to R.string.onboarding_feature_alarm,
                                    R.drawable.ic_nav_knowledge to R.string.onboarding_feature_quiz,
                                    R.drawable.ic_qibla to R.string.onboarding_feature_tools).forEach { (icon, label) ->
                                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                        IconBadge(painterResource(icon)); Text(stringResource(label), style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
                                    }
                                }
                            }
                            1 -> Column(Modifier.selectableGroup()) {
                                LanguageList(current, onPick = { code ->
                                    if (step == page && code != current) activity?.let { Lang.set(it, code) }
                                })
                            }
                            2 -> {
                                Text(stringResource(R.string.onboarding_city_text), color = MaterialTheme.colorScheme.onSurfaceVariant)
                                CityPicker { city ->
                                    if (step != page) return@CityPicker
                                    Store.setLocation(city)
                                    com.zikrtime.app.prayer.OnlineTimes.refreshSchedule(context)
                                    step = 3
                                }
                            }
                            3 -> {
                                CityScheduleCard()
                                AppearancePicker()
                            }
                            4 -> {
                                Text(stringResource(R.string.onboarding_perms_text), color = MaterialTheme.colorScheme.onSurfaceVariant)
                                EssentialPermissions()
                            }
                        }
                    }
                }
                if (step != 2) PrimaryButton(stringResource(when (step) {
                    0 -> R.string.action_start
                    4 -> if (Perms.allGranted(context).also { AppEvents.resumeCount }) R.string.action_start else R.string.onboarding_perms_later
                    else -> R.string.action_continue
                }), onClick = {
                    if (step == shownStep) {
                        if (shownStep == 4) onCityChosen(Store.location) else step = shownStep + 1
                    }
                },
                    modifier = Modifier.padding(horizontal = 24.dp, vertical = 12.dp).testTag("onboarding_next"))
                Spacer(Modifier.windowInsetsBottomHeight(WindowInsets.navigationBars))
            }
        }
    }
}
