package com.zikrtime.app

import android.app.Activity
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.os.Bundle
import android.widget.ImageView
import java.io.File

/**
 * Only for this branch's emulator. Decode the actual compiled Android resources.
 * The atlas is a diagnostic view, never an illustration for the product.
 */
class AssetProbeActivity : Activity() {
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val resIds = intArrayOf(
            R.drawable.ic_alarm,
            R.drawable.ic_calc,
            R.drawable.ic_camera,
            R.drawable.ic_chat,
            R.drawable.ic_check,
            R.drawable.ic_kaaba,
            R.drawable.ic_language,
            R.drawable.ic_mosque,
            R.drawable.ic_nav_knowledge,
            R.drawable.ic_nav_more,
            R.drawable.ic_nav_prayer,
            R.drawable.ic_nav_shop,
            R.drawable.ic_notification,
            R.drawable.ic_phone,
            R.drawable.ic_pin,
            R.drawable.ic_prayer_asr,
            R.drawable.ic_prayer_dhuhr,
            R.drawable.ic_prayer_fajr,
            R.drawable.ic_prayer_isha,
            R.drawable.ic_prayer_maghrib,
            R.drawable.ic_prayer_rug,
            R.drawable.ic_prayer_sunrise,
            R.drawable.ic_qibla,
            R.drawable.ic_quran_bookmark,
            R.drawable.ic_quran_bookmark_saved,
            R.drawable.ic_shop_book,
            R.drawable.ic_shop_car,
            R.drawable.ic_shop_clothes,
            R.drawable.ic_shop_food,
            R.drawable.ic_shop_gift,
            R.drawable.ic_shop_perfume,
            R.drawable.ic_shop_store,
            R.drawable.ic_tasbih,
            R.drawable.ic_telegram,
            R.drawable.ic_launcher_background,
            R.drawable.ic_launcher_foreground,
            R.drawable.ic_launcher_monochrome,
            R.mipmap.ic_launcher,
            R.mipmap.ic_launcher_round
        )
        val sheet = Bitmap.createBitmap(1900, 1700, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(sheet)
        canvas.drawColor(Color.rgb(245,245,240))
        val label = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            textAlign = Paint.Align.CENTER
            textSize = 21f
            color = Color.rgb(25,34,32)
        }
        val table=StringBuilder()
        resIds.forEachIndexed { index, id ->
            val name=resources.getResourceEntryName(id)
            val item=requireNotNull(getDrawable(id)).mutate()
            val brand=index>=34
            val x=if (brand) 190+380*(index-34) else 158+316*(index%6)
            val y=if (brand) 1440 else 96+208*(index/6)
            val width=item.intrinsicWidth
            val height=item.intrinsicHeight
            check(width>0 && height>0)
            val raster=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888)
            item.setBounds(0,0,width,height)
            item.draw(Canvas(raster))
            val pixels=IntArray(width*height)
            raster.getPixels(pixels,0,width,0,0,width,height)
            val ink=pixels.count { Color.alpha(it)>0 }
            check(ink>0)
            table.append("$name,$width,$height,$ink,").append(item.javaClass.simpleName).append("\n")
            if (!brand || index==36) item.setTint(Color.rgb(30,86,67))
            if (!brand) {
                item.setBounds(x-116,y-width/2,x-116+width,y+height/2)
                item.draw(canvas)
            }
            val large=if (brand) width.coerceAtMost(330) else 144
            val center=if (brand) x else x+41
            item.setBounds(center-large/2,y-large/2,center+large/2,y+large/2)
            item.draw(canvas)
            canvas.drawText(name,x.toFloat(),if (brand) 1650f else y+100f,label)
        }
        File(filesDir,"native.png").outputStream().use { sheet.compress(Bitmap.CompressFormat.PNG,100,it) }
        File(filesDir,"native.csv").writeText(table.toString())
        setContentView(ImageView(this).apply { setImageBitmap(sheet) })
    }
}
