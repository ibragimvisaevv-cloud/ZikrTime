package com.zikrtime.app.screentime

import android.content.Context
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.zikrtime.app.R
import com.zikrtime.app.data.Store
import com.zikrtime.app.i18n.Lang
import com.zikrtime.app.prayer.Prayer
import com.zikrtime.app.prayer.PrayerSchedule
import com.zikrtime.app.quiz.QuestionBank
import com.zikrtime.app.quiz.LearningStore
import com.zikrtime.app.ui.GhostButton
import com.zikrtime.app.ui.QuizRound
import com.zikrtime.app.ui.StarPattern
import com.zikrtime.app.ui.clock
import com.zikrtime.app.ui.durationText
import com.zikrtime.app.ui.prayerIconRes
import com.zikrtime.app.ui.prayerName
import com.zikrtime.app.ui.theme.Cream
import com.zikrtime.app.ui.theme.Emerald
import com.zikrtime.app.ui.theme.EmeraldDeep
import com.zikrtime.app.ui.theme.Gold
import com.zikrtime.app.ui.theme.Tabular
import com.zikrtime.app.ui.theme.ZikrTheme
import kotlinx.coroutines.delay
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZonedDateTime

/** Экран поверх соцсети: лимит исчерпан или наступило время намаза. */
class BlockActivity : ComponentActivity() {

    private var reason by mutableStateOf<BlockReason>(BlockReason.None)
    private var target by mutableStateOf<String?>(null)
    private var generation by mutableStateOf(0)
    private var showingReceipt = false

    private fun receive(incoming: Intent) {
        showingReceipt = false
        setIntent(incoming)
        target = incoming.getStringExtra(TARGET)
        reason = parse(incoming)
        generation++
    }

    private fun canGuard(pkg: String): Boolean =
        Store.blockingEnabled && pkg in Store.blockedPackages &&
            ScreenTime.hasUsageAccess(this) && ScreenTime.isSafeTarget(this, pkg) && !ScreenTime.hasActiveCall(this)

    /** Never reopen a selected app on the strength of the reason captured at launch. */
    private fun recheck(expected: BlockReason? = null) {
        val pkg = target
        if (pkg == null) { finish(); return } // A preview has no target or persistent effect.
        if (!canGuard(pkg)) { finish(); return }
        val fresh = ScreenTime.evaluate(this)
        if (expected != null && fresh == expected) {
            when (expected) {
                is BlockReason.PrayerTime -> {
                    Store.setPrayed(expected.date, expected.prayer, true)
                    Store.dismissLock(expected.date, expected.prayer)
                }
                is BlockReason.TestPause -> Store.testLockUntil = 0L
                else -> Unit
            }
        }
        showingReceipt = false
        generation++ // Discard any concurrent read from before the click.
        val current = if (expected != null && fresh == expected) ScreenTime.evaluate(this) else fresh
        if (current is BlockReason.None) {
            if (expected == null) finish() else closeToHome()
        } else reason = current
    }

    override fun attachBaseContext(newBase: Context) {
        super.attachBaseContext(Lang.wrap(newBase))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Store.init(this)
        // Фон тёмно-зелёный, поэтому значки строки состояния всегда светлые.
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
        )
        receive(intent)
        // «Назад» тоже уводит на рабочий стол, а не обратно в соцсеть.
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() = closeToHome()
        })
        setContent {
            ZikrTheme {
                // The selected app no longer has focus. Recheck while this screen is visible,
                // including a prayer starting during a quiz and the device crossing midnight.
                val pkg = target
                val ticket = generation
                LaunchedEffect(ticket) {
                    if (pkg == null) return@LaunchedEffect
                    lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) {
                        while (ticket == generation && !isFinishing) {
                            if (!canGuard(pkg)) { finish(); break }
                            val now = ZonedDateTime.now()
                            val packages = Store.blockedPackages
                            val ms = now.toInstant().toEpochMilli()
                            val usage = withContext(Dispatchers.IO) {
                                ScreenTime.usageWindow(this@BlockActivity, UsageMath.dayStart(ms, now.zone), ms, packages)
                            }
                            if (generation != ticket) break
                            if (packages != Store.blockedPackages) continue
                            if (usage == null) { finish(); break }
                            val check = ScreenTime.evaluate(this@BlockActivity, usedMillis = usage.usedMillis)
                            // Leave the receipt visible after a successful award.
                            if (check is BlockReason.PrayerTime || check is BlockReason.TestPause) showingReceipt = false
                            if (!showingReceipt) reason = check
                            delay(if (check is BlockReason.LimitReached) 3000 else 1000)
                        }
                    }
                }
                androidx.compose.runtime.key(ticket) {
                    BlockScreen(reason = reason, onClose = { closeToHome() },
                        onBackToApp = { recheck() }, onAcknowledge = { recheck(it) },
                        onReceipt = { showingReceipt = true })
                }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        visible = true
        GuardService.hideOverlay(this)
    }

    override fun onPause() {
        visible = false
        super.onPause()
    }

    private fun closeToHome() {
        startActivity(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        finish()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        receive(intent)
    }

    companion object {
        /** Экран блокировки сейчас на экране — если нет, служба покажет запасной экран поверх приложений. */
        @Volatile
        var visible = false

        private const val TARGET = "package"
        private const val TYPE = "type"
        private const val USED = "used"
        private const val ALLOWED = "allowed"
        private const val PRAYER = "prayer"
        private const val DATE = "date"
        private const val ENDS = "ends"

        fun intent(context: Context, reason: BlockReason, target: String? = null): Intent =
            Intent(context, BlockActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
                putExtra(TARGET, target)
                when (reason) {
                    is BlockReason.TestPause -> {
                        putExtra(TYPE, "test")
                        putExtra(ENDS, reason.endsAt.toEpochMilli())
                    }
                    is BlockReason.LimitReached -> {
                        putExtra(TYPE, "limit")
                        putExtra(USED, reason.usedMinutes)
                        putExtra(ALLOWED, reason.allowedMinutes)
                    }
                    is BlockReason.PrayerTime -> {
                        putExtra(TYPE, "prayer")
                        putExtra(PRAYER, reason.prayer.name)
                        putExtra(DATE, reason.date.toString())
                        putExtra(ENDS, reason.endsAt.toEpochMilli())
                    }
                    BlockReason.None -> Unit
                }
            }

        private fun parse(intent: Intent?): BlockReason {
            intent ?: return BlockReason.None
            return when (intent.getStringExtra(TYPE)) {
                "test" -> BlockReason.TestPause(Instant.ofEpochMilli(intent.getLongExtra(ENDS, 0L)))
                "limit" -> BlockReason.LimitReached(intent.getIntExtra(USED, 0), intent.getIntExtra(ALLOWED, 0))
                "prayer" -> {
                    val prayer = runCatching { Prayer.valueOf(intent.getStringExtra(PRAYER) ?: "") }.getOrNull()
                    val date = runCatching { LocalDate.parse(intent.getStringExtra(DATE)) }.getOrNull()
                    if (prayer == null || date == null) BlockReason.None
                    else BlockReason.PrayerTime(prayer, date, Instant.ofEpochMilli(intent.getLongExtra(ENDS, 0L)))
                }
                else -> BlockReason.None
            }
        }
    }
}

private sealed class BlockMode {
    data object Info : BlockMode()
    data object Quiz : BlockMode()
    data class Earned(val minutes: Int) : BlockMode()
}

@Composable
@OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)
private fun BlockScreen(reason: BlockReason, onClose: () -> Unit, onBackToApp: () -> Unit,
                        onAcknowledge: (BlockReason) -> Unit, onReceipt: () -> Unit) {
    val context = LocalContext.current
    // Measured usage can tick into the next minute. Do not lose a quiz over this update.
    var mode by remember(reason::class) { mutableStateOf<BlockMode>(BlockMode.Info) }
    val scroll = rememberScrollState()
    val session = LearningStore.session("blocking")
    val sessionKey = "${LearningStore.selectedLevel?.id}-${session?.id}-${session?.index}"
    LaunchedEffect(mode, sessionKey, reason::class) { scroll.scrollTo(0) }

    Box(Modifier.fillMaxSize().semantics { testTagsAsResourceId = true }
        .background(Brush.verticalGradient(listOf(Emerald, EmeraldDeep)))) {
        com.zikrtime.app.ui.SceneBackdrop(Modifier.fillMaxSize(), night = true)
        Column(
            Modifier
                .fillMaxSize()
                .windowInsetsPadding(WindowInsets.safeDrawing)
                .verticalScroll(scroll)
                .padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            when (val m = mode) {
                BlockMode.Quiz -> {
                    Text(stringResource(R.string.block_quiz_title), style = MaterialTheme.typography.headlineSmall, color = Cream)
                    Surface(shape = RoundedCornerShape(28.dp), color = MaterialTheme.colorScheme.surface) {
                        QuizRound(
                            bank = remember { QuestionBank.load(context) },
                            category = null,
                            onFinished = {
                                val added = LearningStore.completeCurrent("blocking", expectedSessionId = session?.id)
                                onReceipt()
                                mode = BlockMode.Earned(added)
                            },
                            modifier = Modifier.padding(20.dp),
                        )
                    }
                    GhostButton(stringResource(R.string.action_close), onClick = onClose, color = Cream)
                }

                is BlockMode.Earned -> {
                    Spacer(Modifier.height(48.dp))
                    Title(stringResource(R.string.learning_complete))
                    val day = LocalDate.now()
                    val atCap = Store.bonusMinutes(day) >= Store.MAX_BONUS_MINUTES_PER_DAY
                    Body(when {
                        session != null && session.rewardDate != day.toString() ->
                            stringResource(R.string.focus_reward_different_day)
                        m.minutes > 0 -> stringResource(R.string.quiz_result_added, m.minutes)
                        atCap -> stringResource(R.string.quiz_result_no_bonus)
                        else -> stringResource(R.string.learning_no_bonus)
                    })
                    Spacer(Modifier.height(24.dp))
                    // The click re-evaluates both restrictions even after a successful quiz.
                    if (m.minutes <= 0 && !atCap) {
                        GoldButton(stringResource(R.string.quiz_again)) {
                            if (LearningStore.session("blocking")?.stage == "RESULT") {
                                LearningStore.clearSession("blocking")
                                mode = BlockMode.Quiz
                            }
                        }
                        GhostButton(stringResource(R.string.action_close), onClick = onClose, color = Cream)
                    } else GoldButton(stringResource(R.string.action_done), if (m.minutes > 0) onBackToApp else onClose)
                }

                BlockMode.Info -> when (reason) {
                    is BlockReason.LimitReached -> LimitInfo(reason, onQuiz = {
                        if (LearningStore.session("blocking")?.stage == "RESULT") LearningStore.clearSession("blocking")
                        mode = BlockMode.Quiz
                    }, onClose = onClose)
                    is BlockReason.PrayerTime -> PrayerInfo(reason, onClose, onAcknowledge)
                    is BlockReason.TestPause -> PrayerInfo(reason, onClose, onAcknowledge)
                    BlockReason.None -> {
                        Spacer(Modifier.height(48.dp))
                        Title(stringResource(R.string.block_prayer_open))
                        GoldButton(stringResource(R.string.action_close), onClose)
                    }
                }
            }
        }
    }
}

@Composable
private fun LimitInfo(reason: BlockReason.LimitReached, onQuiz: () -> Unit, onClose: () -> Unit) {
    Spacer(Modifier.height(48.dp))
    Icon(painterResource(R.drawable.ic_nav_focus), contentDescription = null, tint = Gold, modifier = Modifier.size(48.dp))
    Title(stringResource(R.string.block_limit_title))
    Body(stringResource(R.string.block_limit_text, durationText(reason.usedMinutes.toLong()), durationText(reason.allowedMinutes.toLong())))
    Text(stringResource(R.string.slogan), style = MaterialTheme.typography.titleMedium, fontStyle = FontStyle.Italic, color = Gold)
    Spacer(Modifier.height(24.dp))
    if (Store.bonusMinutes() < Store.MAX_BONUS_MINUTES_PER_DAY) {
        GoldButton(stringResource(R.string.block_quiz_button, Store.CORRECT_ANSWERS_PER_ROUND, Store.BONUS_MINUTES_PER_ROUND), onQuiz)
    } else {
        Body(stringResource(R.string.block_bonus_used, Store.MAX_BONUS_MINUTES_PER_DAY))
    }
    GhostButton(stringResource(R.string.action_close), onClick = onClose, color = Cream)
}

@Composable
private fun PrayerInfo(reason: BlockReason, onClose: () -> Unit, onAcknowledge: (BlockReason) -> Unit) {
    val prayer = reason as? BlockReason.PrayerTime
    val until = prayer?.endsAt ?: (reason as BlockReason.TestPause).endsAt
    var now by remember(reason) { mutableStateOf(Instant.now()) }
    LaunchedEffect(reason) {
        while (now < until) {
            delay(1000)
            now = Instant.now()
        }
    }
    val left = Duration.between(now, until)
    Spacer(Modifier.height(32.dp))
    if (prayer == null) {
        Title(stringResource(R.string.focus_test_title))
    } else {
        Icon(painterResource(prayerIconRes(prayer.prayer)), contentDescription = null, tint = Gold, modifier = Modifier.size(48.dp))
        Text(stringResource(R.string.block_prayer_label), style = MaterialTheme.typography.titleMedium, color = Gold)
        Text(prayerName(prayer.prayer), color = Cream, style = MaterialTheme.typography.displaySmall)
        val local = until.atZone(PrayerSchedule.zone())
        val device = until.atZone(java.time.ZoneId.systemDefault())
        val timezone = if (local.offset != device.offset) " UTC" + local.offset.id.replace("Z", "+00:00") else ""
        Body(stringResource(R.string.focus_pause_until, clock(local) + timezone))
    }
    if (!left.isNegative && !left.isZero) {
        Text(
            String.format(Lang.locale(LocalContext.current), "%d:%02d", left.toMinutes(), left.seconds % 60),
            fontSize = 44.sp, color = Cream.copy(alpha = 0.9f), textAlign = TextAlign.Center,
            style = Tabular, modifier = Modifier.fillMaxWidth().testTag("block_countdown"),
        )
        GoldButton(stringResource(if (prayer != null) R.string.block_prayed else R.string.action_done)) {
            onAcknowledge(reason)
        }
    }
    GhostButton(stringResource(R.string.action_close), onClick = onClose, color = Cream)
}

@Composable
private fun Title(text: String) {
    Text(text, style = MaterialTheme.typography.headlineMedium, color = Cream)
}

@Composable
private fun Body(text: String) {
    Text(text, style = MaterialTheme.typography.bodyLarge, color = Cream.copy(alpha = 0.9f))
}

@Composable
private fun GoldButton(text: String, onClick: () -> Unit) {
    Button(
        onClick = onClick,
        colors = ButtonDefaults.buttonColors(containerColor = Gold, contentColor = Color(0xFF2B1E00)),
        shape = RoundedCornerShape(18.dp),
        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
    ) { Text(text, textAlign = TextAlign.Center) }
}
