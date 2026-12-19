package com.zikrtime.app.widget

import android.app.Activity
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.os.Bundle
import android.util.TypedValue
import android.view.View
import android.widget.FrameLayout
import android.widget.RemoteViews
import com.zikrtime.app.R
import com.zikrtime.app.data.Store
import com.zikrtime.app.prayer.PrayerSchedule
import java.io.File
import java.time.ZonedDateTime
import kotlin.math.roundToInt

/** Disposable debug fixture. Only the application's own resources and RemoteViews are rendered. */
class InventoryProbeActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Store.init(this)
        check(Store.onboarded)
        val night = resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES
        val mode = if (night) "dark" else "light"
        val proof = File(filesDir, "proofs104").also { it.mkdirs() }
        val ledger = File(proof, "$mode.tsv")
        ledger.writeText("kind\tfile\tsource\tresolved\twidth\theight\tvisible\n")
        fun dp(n:Int) = (n * resources.displayMetrics.density).roundToInt()
        fun record(kind:String, file:String, source:String, resolved:String, bmp:Bitmap) {
            val pixels = IntArray(bmp.width * bmp.height)
            bmp.getPixels(pixels,0,bmp.width,0,0,bmp.width,bmp.height)
            val visible = pixels.count { it ushr 24 != 0 }
            check(visible > 0) { "Empty $source" }
            File(proof, file).outputStream().use { check(bmp.compress(Bitmap.CompressFormat.PNG,100,it)) }
            ledger.appendText("$kind\t$file\t$source\t$resolved\t${bmp.width}\t${bmp.height}\t$visible\n")
        }
        fun drawXml(id:Int, source:String, w:Int, h:Int) {
            val item = checkNotNull(getDrawable(id))
            val resolved = TypedValue().also { resources.getValue(id,it,true) }.string.toString()
            val width = if (item.intrinsicWidth>0) item.intrinsicWidth else dp(w)
            val height = if (item.intrinsicHeight>0) item.intrinsicHeight else dp(h)
            val bmp = Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888)
            item.setBounds(0,0,width,height)
            item.level = 6000
            item.draw(Canvas(bmp))
            record("xml", "native-$mode-${resources.getResourceEntryName(id)}.png",source,resolved,bmp)
        }
        if (night == false) drawXml(R.drawable.ic_nav_focus, "res/drawable/ic_nav_focus.xml", 24, 24)
        if (night == false) drawXml(R.drawable.widget_arch_auto, "res/drawable/widget_arch_auto.xml", 160, 190)
        if (night == false) drawXml(R.drawable.widget_arch_dark, "res/drawable/widget_arch_dark.xml", 160, 190)
        if (night == false) drawXml(R.drawable.widget_arch_light, "res/drawable/widget_arch_light.xml", 160, 190)
        if (night == false) drawXml(R.drawable.widget_bg, "res/drawable/widget_bg.xml", 180, 90)
        if (night == false) drawXml(R.drawable.widget_chip, "res/drawable/widget_chip.xml", 48, 48)
        if (night == false) drawXml(R.drawable.widget_horizon_auto, "res/drawable/widget_horizon_auto.xml", 340, 90)
        if (night == false) drawXml(R.drawable.widget_horizon_dark, "res/drawable/widget_horizon_dark.xml", 340, 90)
        if (night == false) drawXml(R.drawable.widget_horizon_light, "res/drawable/widget_horizon_light.xml", 340, 90)
        if (night == false) drawXml(R.drawable.widget_pill, "res/drawable/widget_pill.xml", 96, 30)
        if (night == false) drawXml(R.drawable.widget_pill_gold, "res/drawable/widget_pill_gold.xml", 96, 30)
        if (night == false) drawXml(R.drawable.widget_progress, "res/drawable/widget_progress.xml", 180, 8)
        if (night == false) drawXml(R.drawable.widget_star, "res/drawable/widget_star.xml", 96, 96)
        if (night == false) drawXml(R.drawable.widget_surface_auto, "res/drawable/widget_surface_auto.xml", 340, 90)
        if (night == false) drawXml(R.drawable.widget_surface_dark, "res/drawable/widget_surface_dark.xml", 340, 90)
        if (night == false) drawXml(R.drawable.widget_surface_light, "res/drawable/widget_surface_light.xml", 340, 90)
        if (night == true) drawXml(R.drawable.widget_arch_auto, "res/drawable-night/widget_arch_auto.xml", 160, 190)
        if (night == true) drawXml(R.drawable.widget_horizon_auto, "res/drawable-night/widget_horizon_auto.xml", 340, 90)
        if (night == true) drawXml(R.drawable.widget_surface_auto, "res/drawable-night/widget_surface_auto.xml", 340, 90)
        fun render(rv:RemoteViews, size:Pair<Int,Int>, variant:String) {
            val width=dp(size.first); val height=dp(size.second)
            val view=rv.apply(this,FrameLayout(this))
            view.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(height,View.MeasureSpec.EXACTLY))
            view.layout(0,0,width,height)
            val bmp=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888)
            view.draw(Canvas(bmp))
            record("remote", "$variant-$mode.png",resources.getResourceEntryName(rv.layoutId),"${size.first}x${size.second}dp",bmp)
        }
        val now=ZonedDateTime.now(PrayerSchedule.zone())
        val fixture=9876543
        WidgetPreferences.save(this,fixture,"system",true)
        check(WidgetPreferences.followsSystem(this,fixture))
        for ((name, size) in mapOf("wide" to (340 to 90), "square" to (160 to 190))) {
            render(PrayerWidgetRenderer.render(this,fixture,size,now), size, "$name-auto")
            render(PrayerWidgetRenderer.render(this,fixture,size,now,night), size, "$name-fixed")
        }
        render(Widgets.preview(this,3,now, 200 to 210),200 to 210,"tasbih")
        render(Widgets.preview(this,2,now, 200 to 210),200 to 210,"focus")
        WidgetPreferences.remove(this,fixture)
        File(proof,"done-$mode.txt").writeText(mode)
        finish()
    }
}
