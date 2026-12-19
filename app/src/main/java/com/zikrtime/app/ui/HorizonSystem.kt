package com.zikrtime.app.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.zikrtime.app.R
import com.zikrtime.app.data.Store
import com.zikrtime.app.ui.theme.LocalDarkTheme

/** One movement preference for page, sheet and reading transitions. No persistent animation loop. */
@Composable
fun motionEnabled(): Boolean {
    val context = LocalContext.current
    val resume = AppEvents.resumeCount
    return remember(resume) { android.provider.Settings.Global.getFloat(context.contentResolver,
        android.provider.Settings.Global.ANIMATOR_DURATION_SCALE, 1f) != 0f }
}

@Composable
fun StandardSystemBars() {
    val view = androidx.compose.ui.platform.LocalView.current
    val dark = LocalDarkTheme.current
    // An outgoing landscape is still composed while the new panel enters.
    // Re-apply once the destination has window focus, even on a wrapped context.
    val activity = remember(view) {
        generateSequence(view.context) { ctx -> (ctx as? android.content.ContextWrapper)?.baseContext }
            .filterIsInstance<android.app.Activity>().firstOrNull()
    } ?: return
    fun update() {
        androidx.core.view.WindowCompat.getInsetsController(activity.window, view).apply {
            isAppearanceLightStatusBars = !dark
            isAppearanceLightNavigationBars = !dark
        }
    }
    SideEffect { update() }
    DisposableEffect(view, dark) {
        val observer = view.viewTreeObserver
        val listener = android.view.ViewTreeObserver.OnWindowFocusChangeListener { focused -> if (focused) update() }
        observer.addOnWindowFocusChangeListener(listener)
        onDispose { if (observer.isAlive) observer.removeOnWindowFocusChangeListener(listener) }
    }
}

/** The approved home scene also connects onboarding, ringing and interruption screens. */
@Composable
fun SceneBackdrop(modifier: Modifier = Modifier, night: Boolean = LocalDarkTheme.current, controlBars: Boolean = true) {
    val view = androidx.compose.ui.platform.LocalView.current
    if (controlBars) SideEffect {
        (view.context as? android.app.Activity)?.let {
            androidx.core.view.WindowCompat.getInsetsController(it.window, view).isAppearanceLightStatusBars = false
        }
    }
    Box(modifier) {
        Image(painterResource(if (night) R.drawable.horizon_portrait_night else R.drawable.horizon_portrait_day),
            contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(
            Color(0xFF171B18).copy(alpha = .52f), Color(0xFF171B18).copy(alpha = .16f), Color(0xFF171B18).copy(alpha = .82f)))))
    }
}

@Composable
fun PageHeading(title: String, subtitle: String? = null, scene: Int? = null) {
    val type = (if (androidx.compose.ui.platform.LocalDensity.current.fontScale > 1.3f) MaterialTheme.typography.headlineMedium
        else MaterialTheme.typography.headlineLarge).copy(hyphens = androidx.compose.ui.text.style.Hyphens.Auto)
    if (scene == null) {
        Column(Modifier.fillMaxWidth().padding(top = 8.dp, bottom = 8.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Box(Modifier.width(30.dp).height(3.dp).background(MaterialTheme.colorScheme.secondary, RoundedCornerShape(4.dp)))
            Text(title, style = type)
            if (subtitle != null) Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    } else {
        LandscapePanel(scene) {
            Column(Modifier.fillMaxWidth().heightIn(min = 168.dp).padding(24.dp), verticalArrangement = Arrangement.Bottom) {
                Text(title, style = type, color = Porcelain)
                if (subtitle != null) Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = Porcelain.copy(alpha = .88f))
            }
        }
    }
}

/** Shared empty / permission / offline state; text is never embedded in artwork. */
@Composable
fun StatePanel(title: String, text: String? = null, icon: Int = R.drawable.ic_nav_knowledge,
    action: String? = null, onAction: (() -> Unit)? = null, error: Boolean = false) {
    Surface(shape = RoundedCornerShape(24.dp), color = if (error) MaterialTheme.colorScheme.errorContainer.copy(alpha = .45f)
        else MaterialTheme.colorScheme.surfaceContainerHigh, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            IconBadge(painterResource(icon), size = 44.dp)
            Text(title, style = MaterialTheme.typography.titleMedium)
            if (text != null) Text(text, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (action != null && onAction != null) TonalButton(action, onClick = onAction)
        }
    }
}

@Composable
fun HorizonDialog(onDismissRequest: () -> Unit, confirmButton: @Composable () -> Unit,
    title: @Composable (() -> Unit)? = null, text: @Composable (() -> Unit)? = null,
    dismissButton: @Composable (() -> Unit)? = null) {
    AlertDialog(onDismissRequest = onDismissRequest, confirmButton = confirmButton, dismissButton = dismissButton,
        title = title, text = text, shape = MaterialTheme.shapes.extraLarge,
        containerColor = MaterialTheme.colorScheme.surfaceContainerLow, tonalElevation = 0.dp)
}

@OptIn(ExperimentalMaterial3Api::class, androidx.compose.ui.ExperimentalComposeUiApi::class)
@Composable
fun HorizonSheet(title: String, onDismiss: () -> Unit, content: @Composable ColumnScope.() -> Unit) {
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = MaterialTheme.colorScheme.surfaceContainerLow, shape = RoundedCornerShape(topStart = 32.dp, topEnd = 32.dp)) {
        Column(Modifier.fillMaxWidth().semantics { testTagsAsResourceId = true }.imePadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp)
            .padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Text(title, style = MaterialTheme.typography.headlineSmall)
            content()
        }
    }
}

private val readingScaleState: MutableState<Float> by lazy {
    mutableStateOf(Store.getRaw("reader_scale")?.toFloatOrNull()?.coerceIn(.85f, 1.5f) ?: 1f)
}
@Composable
fun rememberReadingScale(): MutableState<Float> {
    LaunchedEffect(readingScaleState.value) { Store.putRaw("reader_scale", readingScaleState.value.toString()) }
    return readingScaleState
}

@Composable
fun ReadingTools(scale: Float, onScale: (Float) -> Unit) {
    var open by remember { mutableStateOf(false) }
    TextButton(onClick = { open = true }, modifier = Modifier.testTag("reader_options")) {
        Text("Aa", style = MaterialTheme.typography.titleMedium)
    }
    if (open) HorizonSheet(stringResource(R.string.reader_text_size), { open = false }) {
        Text("بِسْمِ اللَّهِ", style = com.zikrtime.app.ui.theme.ArabicStyle.copy(fontSize = (30 * scale).let { androidx.compose.ui.unit.TextUnit(it, androidx.compose.ui.unit.TextUnitType.Sp) }),
            modifier = Modifier.align(Alignment.CenterHorizontally))
        Slider(value = scale, onValueChange = onScale, valueRange = .85f..1.5f, steps = 12, modifier = Modifier.testTag("reader_scale"))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("85%", style = MaterialTheme.typography.labelMedium)
            Text("${(scale * 100).toInt()}%", style = MaterialTheme.typography.titleMedium)
            Text("150%", style = MaterialTheme.typography.labelMedium)
        }
        PrimaryButton(stringResource(R.string.action_done), onClick = { open = false })
    }
}

/** Compact status for content-heavy screens such as map and calculation settings. */
@Composable
fun StatusLine(text: String, error: Boolean = false) {
    Surface(shape = RoundedCornerShape(16.dp), color = if (error) MaterialTheme.colorScheme.errorContainer.copy(alpha = .5f)
        else MaterialTheme.colorScheme.secondaryContainer.copy(alpha = .5f), modifier = Modifier.fillMaxWidth()) {
        Row(Modifier.padding(14.dp), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(painterResource(R.drawable.ic_pin), null, tint = MaterialTheme.colorScheme.secondary, modifier = Modifier.size(20.dp))
            Text(text, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
        }
    }
}
