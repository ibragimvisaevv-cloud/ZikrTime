package com.zikrtime.app.ui

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.view.MotionEvent
import android.widget.FrameLayout
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import com.yandex.mapkit.MapKitFactory
import com.yandex.mapkit.geometry.Point
import com.yandex.mapkit.map.CameraPosition
import com.yandex.mapkit.map.CameraListener
import com.yandex.mapkit.map.MapObject
import com.yandex.mapkit.map.MapObjectTapListener
import com.yandex.mapkit.map.Cluster
import com.yandex.mapkit.map.ClusterListener
import com.yandex.mapkit.map.ClusterTapListener
import com.yandex.mapkit.map.PlacemarkMapObject
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.yandex.mapkit.mapview.MapView
import com.yandex.runtime.image.ImageProvider
import com.zikrtime.app.BuildConfig
import com.zikrtime.app.data.Places

/** Есть ли ключ Яндекс Карт (без него показываем список и ссылки в приложение Яндекс Карт). */
val hasYandexMap: Boolean get() = BuildConfig.MAPKIT_KEY.isNotBlank()

private var mapKitReady = false

/** Метка на карте: изумрудный кружок с золотой обводкой (выбранная — крупнее и золотая). */
private fun markerBitmap(selected: Boolean, density: Float): Bitmap {
    val size = ((if (selected) 40 else 30) * density).toInt()
    val bmp = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
    val c = Canvas(bmp)
    val p = Paint(Paint.ANTI_ALIAS_FLAG)
    val r = size / 2f
    p.color = 0x55000000
    c.drawCircle(r, r + density, r - density, p)
    p.color = 0xFFE2B659.toInt()
    c.drawCircle(r, r, r - 1.5f * density, p)
    p.color = if (selected) 0xFFFFE7A8.toInt() else 0xFF124C40.toInt()
    c.drawCircle(r, r, r - 4.5f * density, p)
    p.color = if (selected) 0xFF124C40.toInt() else 0xFFFFF6E0.toInt()
    c.drawCircle(r, r, r * 0.28f, p)
    return bmp
}

/** «Я здесь»: синяя точка с белой обводкой и мягким ореолом. */
private fun meBitmap(density: Float): Bitmap {
    val size = (34 * density).toInt()
    val bmp = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
    val c = Canvas(bmp)
    val p = Paint(Paint.ANTI_ALIAS_FLAG)
    val r = size / 2f
    p.color = 0x402F80ED
    c.drawCircle(r, r, r, p)
    p.color = 0xFFFFFFFF.toInt()
    c.drawCircle(r, r, 9 * density, p)
    p.color = 0xFF2F80ED.toInt()
    c.drawCircle(r, r, 6.5f * density, p)
    return bmp
}

/** Кластер: золотой круг с числом мест. */
private fun clusterBitmap(count: Int, density: Float): Bitmap {
    val text = if (count > 999) "999+" else count.toString()
    val size = ((if (count > 99) 46 else 38) * density).toInt()
    val bmp = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
    val c = Canvas(bmp)
    val p = Paint(Paint.ANTI_ALIAS_FLAG)
    val r = size / 2f
    p.color = 0xFFE2B659.toInt()
    c.drawCircle(r, r, r - density, p)
    p.color = 0xFF124C40.toInt()
    c.drawCircle(r, r, r - 3.5f * density, p)
    p.color = 0xFFFFF6E0.toInt()
    p.textSize = 13 * density
    p.isFakeBoldText = true
    p.textAlign = Paint.Align.CENTER
    c.drawText(text, r, r - (p.descent() + p.ascent()) / 2, p)
    return bmp
}

/** Retain the viewport across LazyColumn disposal, only in memory for the current page. */
internal class MapCameraMemory {
    var position: CameraPosition? = null
    var beforeSearch: CameraPosition? = null
    var lastQuery = ""
    var lastFocus = 0
}

/** Карта Яндекса с метками мест для намаза. */
@Composable
internal fun YandexPlacesMap(
    places: List<Places.Place>,
    selected: String?,
    search: String,
    cameraMemory: MapCameraMemory,
    centerLat: Double,
    centerLon: Double,
    dark: Boolean,
    onSelect: (String) -> Unit,
    modifier: Modifier = Modifier,
    /** Где сейчас человек (если известно) и счётчик нажатий «Где я» — по нему камера летит к нему. */
    me: Pair<Double, Double>? = null,
    focusMe: Int = 0,
    onLoaded: () -> Unit = {},
    onGestureActive: (Boolean) -> Unit = {},
) {
    val context = LocalContext.current
    val density = context.resources.displayMetrics.density
    val mapView = remember {
        if (!mapKitReady) {
            MapKitFactory.initialize(context)
            mapKitReady = true
        }
        MapView(context).also {
            it.mapWindow.map.move(cameraMemory.position ?: CameraPosition(Point(centerLat, centerLon), 11.5f, 0f, 0f))
        }
    }
    val currentOnLoaded = androidx.compose.runtime.rememberUpdatedState(onLoaded)
    val currentOnGestureActive = androidx.compose.runtime.rememberUpdatedState(onGestureActive)
    val currentOnSelect = androidx.compose.runtime.rememberUpdatedState(onSelect)
    val touchContainer = remember(mapView) {
        MapTouchContainer(context) { currentOnGestureActive.value(it) }.apply {
            addView(mapView, FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT))
        }
    }
    // Debug-only observability for real gesture tests; release accessibility does
    // not announce coordinates or attach a continuous camera listener.
    if (BuildConfig.DEBUG) {
        val cameraListener = remember(mapView) {
            CameraListener { _, position, _, finished ->
                if (finished) touchContainer.contentDescription = cameraDescription(position)
            }
        }
        DisposableEffect(mapView) {
            val listenerRef = java.lang.ref.WeakReference(cameraListener)
            touchContainer.contentDescription = cameraDescription(mapView.mapWindow.map.cameraPosition)
            mapView.mapWindow.map.addCameraListener(listenerRef)
            onDispose { mapView.mapWindow.map.removeCameraListener(listenerRef) }
        }
    }
    val loadedListener = remember { com.yandex.mapkit.map.MapLoadedListener { currentOnLoaded.value() } }
    DisposableEffect(mapView) {
        mapView.mapWindow.map.setMapLoadedListener(java.lang.ref.WeakReference(loadedListener))
        onDispose { mapView.mapWindow.map.setMapLoadedListener(null) }
    }
    // Слушатель нужно держать в памяти — MapKit хранит слабую ссылку.
    val tap = remember {
        MapObjectTapListener { obj: MapObject, _: Point ->
            (obj.userData as? String)?.let { currentOnSelect.value(it) }
            true
        }
    }
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    DisposableEffect(lifecycle, mapView) {
        var running = false
        fun startMap() {
            if (running) return
            MapKitFactory.getInstance().onStart()
            mapView.onStart()
            running = true
        }
        fun stopMap() {
            if (!running) return
            cameraMemory.position = mapView.mapWindow.map.cameraPosition
            mapView.onStop()
            MapKitFactory.getInstance().onStop()
            running = false
        }
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_START -> startMap()
                Lifecycle.Event.ON_STOP -> stopMap()
                else -> Unit
            }
        }
        lifecycle.addObserver(observer)
        // LifecycleRegistry immediately dispatches the current state on addObserver.
        if (lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) startMap()
        onDispose {
            lifecycle.removeObserver(observer)
            stopMap()
        }
    }
    // Метки (их по России тысячи) собираем в кластеры: на мелком масштабе — кружки с числом мест.
    val clusterTap = remember {
        ClusterTapListener { cluster: Cluster ->
            val map = mapView.mapWindow.map
            map.move(CameraPosition(cluster.appearance.geometry, map.cameraPosition.zoom + 2.5f, 0f, 0f))
            true
        }
    }
    val clusterListener = remember {
        ClusterListener { cluster: Cluster ->
            cluster.appearance.setIcon(ImageProvider.fromBitmap(clusterBitmap(cluster.size, density)))
            cluster.addClusterTapListener(java.lang.ref.WeakReference(clusterTap))
        }
    }
    val marks = remember { HashMap<String, PlacemarkMapObject>() }
    val meMark = remember { arrayOfNulls<PlacemarkMapObject>(1) }
    val icons = remember { arrayOfNulls<ImageProvider>(2) }
    LaunchedEffect(places, dark) {
        val map = mapView.mapWindow.map
        map.isNightModeEnabled = dark
        map.mapObjects.clear()
        marks.clear()
        val normal = ImageProvider.fromBitmap(markerBitmap(false, density))
        val big = ImageProvider.fromBitmap(markerBitmap(true, density))
        icons[0] = normal
        icons[1] = big
        val collection = map.mapObjects.addClusterizedPlacemarkCollection(java.lang.ref.WeakReference(clusterListener))
        places.forEach { p ->
            marks[p.id] = collection.addPlacemark().apply {
                geometry = Point(p.lat, p.lon)
                setIcon(if (p.id == selected) big else normal)
                userData = p.id
                addTapListener(java.lang.ref.WeakReference(tap))
            }
        }
        collection.clusterPlacemarks(55.0, 14)
        meMark[0] = null
        me?.let { meMark[0] = addMe(map, it, density) }
    }
    LaunchedEffect(me) {
        val map = mapView.mapWindow.map
        meMark[0]?.let { runCatching { map.mapObjects.remove(it) } }
        meMark[0] = me?.let { addMe(map, it, density) }
    }
    LaunchedEffect(focusMe, me) {
        if (focusMe > cameraMemory.lastFocus) {
            cameraMemory.lastFocus = focusMe
            cameraMemory.beforeSearch = null
            mapView.mapWindow.map.move(
                CameraPosition(Point(centerLat, centerLon), if (me != null) 13.5f else 11.5f, 0f, 0f),
                com.yandex.mapkit.Animation(com.yandex.mapkit.Animation.Type.SMOOTH, 0.8f),
                null,
            )
        }
    }
    LaunchedEffect(search, places) {
        if (search == cameraMemory.lastQuery) return@LaunchedEffect
        val map = mapView.mapWindow.map
        if (search.isEmpty()) {
            cameraMemory.beforeSearch?.let { map.move(it) }
            cameraMemory.beforeSearch = null
            cameraMemory.lastQuery = ""
        } else if (search.length >= 3 && places.size in 1..30 && selected == null) {
            // Search may identify a village far beyond the current viewport.
            // Delay until the user finishes typing and avoid auto-panning broad queries.
            kotlinx.coroutines.delay(360)
            val first = places.first()
            val extent = places.maxOf { Places.distanceKm(first.lat, first.lon, it.lat, it.lon) }
            if (extent > 20.0) return@LaunchedEffect
            if (cameraMemory.beforeSearch == null) cameraMemory.beforeSearch = map.cameraPosition
            val point = Point((places.minOf { it.lat } + places.maxOf { it.lat }) / 2,
                (places.minOf { it.lon } + places.maxOf { it.lon }) / 2)
            val zoom = when {
                places.size == 1 -> 15.5f
                extent < 1.8 -> 13f
                extent < 5 -> 11.5f
                else -> 9f
            }
            map.move(CameraPosition(point, zoom, 0f, 0f))
            cameraMemory.lastQuery = search
        }
    }
    var shown by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(selected) {
        val (normal, big) = icons[0] to icons[1]
        if (normal != null && big != null) {
            shown?.let { marks[it]?.setIcon(normal) }
            selected?.let { marks[it]?.setIcon(big) }
        }
        shown = selected
        places.firstOrNull { it.id == selected }?.let {
            mapView.mapWindow.map.move(CameraPosition(Point(it.lat, it.lon), 15.5f, 0f, 0f))
        }
    }
    AndroidView(factory = { touchContainer }, modifier = modifier)
}

private fun cameraDescription(position: CameraPosition): String =
    "map-camera:${position.target.latitude},${position.target.longitude},${position.zoom}"

/** A map owns the whole touch stream, including vertical one-finger panning.
 * Asking on DOWN lets AndroidView's pointer interop dispatch MOVE before the
 * enclosing Compose scrollable. Do not consume or synthesize MapKit events.
 */
private class MapTouchContainer(
    context: android.content.Context,
    private val onGestureActive: (Boolean) -> Unit,
) : FrameLayout(context) {
    private var gestureActive = false

    override fun dispatchTouchEvent(event: MotionEvent): Boolean {
        if (event.actionMasked == MotionEvent.ACTION_DOWN) {
            gestureActive = true
            onGestureActive(true)
            parent?.requestDisallowInterceptTouchEvent(true)
        }
        return try {
            super.dispatchTouchEvent(event).also { handled ->
                if (!handled && event.actionMasked == MotionEvent.ACTION_DOWN) finishGesture()
            }
        } finally {
            if (event.actionMasked == MotionEvent.ACTION_UP || event.actionMasked == MotionEvent.ACTION_CANCEL) {
                finishGesture()
            }
        }
    }

    override fun requestDisallowInterceptTouchEvent(disallowIntercept: Boolean) {
        // A child surface must not give the outer LazyColumn half of a gesture.
        super.requestDisallowInterceptTouchEvent(gestureActive || disallowIntercept)
    }

    private fun finishGesture() {
        if (gestureActive) {
            gestureActive = false
            parent?.requestDisallowInterceptTouchEvent(false)
            onGestureActive(false)
        }
    }

    override fun onDetachedFromWindow() {
        finishGesture()
        super.onDetachedFromWindow()
    }
}

private fun addMe(map: com.yandex.mapkit.map.Map, me: Pair<Double, Double>, density: Float): PlacemarkMapObject =
    map.mapObjects.addPlacemark().apply {
        geometry = Point(me.first, me.second)
        setIcon(ImageProvider.fromBitmap(meBitmap(density)))
        zIndex = 100f
    }

/** Ключ задаём при запуске приложения. */
fun initYandexMapKey() {
    if (hasYandexMap) MapKitFactory.setApiKey(BuildConfig.MAPKIT_KEY)
}
