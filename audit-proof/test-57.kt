package com.zikrtime.app.prayer

import com.zikrtime.app.ui.CityZones
import java.time.*
import java.io.File
import org.junit.Test
import org.json.JSONObject

/** Two independent checkouts. Unit-test harness reads APK source assets from disk, with no preferences,
 * device network or downloaded rows. UI-device and source comparisons are separate layers. */
class AuditCalendarExport {
  data class Locality(val id:String, val g:String, val lat:Double,val lon:Double,val ru:String,val tz:String?,val labels:String)
  @Test fun exportDates() {
    val root = File("src/main/assets")
    val z = JSONObject(File(root, "cities.json").readText()).getJSONArray("cities")
    val ids=mutableListOf<Locality>()
    for(i in 0 until z.length()) {
      val c=z.getJSONObject(i)
      val n=c.getJSONObject("names")
      ids.add(Locality(c.getString("id"),c.getString("group"),c.getDouble("lat"),c.getDouble("lon"),n.getString("ru"),null,n.keys().asSequence().map{n.getString(it)}.distinct().sorted().joinToString(" | ")))
    }
    File(root,"cities_ru_regions.tsv").forEachLine { ln ->
      if (ln.isNotBlank() && !ln.startsWith("#")) {
        val c=ln.split('\t')
        if (ids.none{it.id==c[0]}) ids.add(Locality(c[0],"russia",c[2].toDouble(),c[3].toDouble(),c[5],c[4],c.drop(5).filter{it.isNotBlank()}.distinct().joinToString(" | ")))
      }
    }
    check(ids.size==146 && ids.map{it.id}.distinct().size==146)
    val d=File("build/audit")
    d.mkdirs()
    fun write(w:java.io.Writer, row:List<Any?>) {
      w.appendLine(row.joinToString(","){ "\""+(it?.toString()?:"").replace("\"","\"\"")+"\"" })
    }
    val start=LocalDate.of(2026,1,1)
    val dates=(0..729).map{start.plusDays(it.toLong())}+(0..2).map{LocalDate.of(2028,2,28).plusDays(it.toLong())}
    val keys=Prayer.entries.map{it.name.lowercase()}
    val a=File(d,"daily.csv").bufferedWriter()
    val b=File(d,"runtime.csv").bufferedWriter()
    val files=File(root,"prayer").listFiles()!!.filter{it.isFile&&it.name.endsWith(".tsv")}.sortedBy{it.name}
    val lines=files.associate{it.name to it.readLines().groupBy{r->r.substringBefore('\t')}}
    var pub=0
    var polar=0
    write(a,listOf("id","date","zone","lat","lon","method","madhab","source","polar")+keys+keys.map{it+"_shift"}+listOf("utc_offset_at_noon","url"))
    write(b,listOf("id","ru","region","lat","lon","zone","aliases","method","madhab","fajr_angle","isha_angle","isha_minutes","offsets","feed","feed_url"))
    for(c in ids.sortedBy{it.id}) {
      val id=c.id
      // Store persists Android locations with SharedPreferences.putFloat. The precision
      // determines which minute gets displayed for events right on the rounding boundary.
      val lat=c.lat.toFloat().toDouble()
      val lon=c.lon.toFloat().toDouble()
      val zone=c.tz?.let{ZoneId.of(it)}?:checkNotNull(CityZones.known(id)){id}
      val method=when {
        id=="cairo" -> CalcMethod.EGYPT
        id=="mecca"||id=="medina" -> CalcMethod.MAKKAH
        id=="new_york" -> CalcMethod.ISNA
        c.g=="turkey" -> CalcMethod.TURKEY
        c.g=="russia"||id=="moscow" -> CalcMethod.RUSSIA
        else -> CalcMethod.MWL
      }
      val madhab=AsrMadhab.STANDARD
      val provider=RegionalFeeds.source(id)
      write(b,listOf(id,c.ru,c.g,c.lat,c.lon,zone,c.labels,method,madhab,method.fajrAngle,method.ishaAngle,method.ishaMinutes,method.offsets.joinToString("|"),provider?.name,provider?.url))
      val tab=mutableMapOf<LocalDate,List<LocalTime>>()
      val conflict=mutableSetOf<LocalDate>()
      for ((f,rows) in lines) {
        val matches=rows[id]?:continue
        if (f in listOf("regional.tsv","published-2026.tsv")) for (r in matches) {
          val v=r.split('\t')
          if (v.size==8) {
             val times=v.drop(2).map{LocalTime.parse(it)}
             if(RegionalTimes.valid(times)) tab[LocalDate.parse(v[1])]=times
          }
        }
      }
      for(day in dates) {
        val civil=CityZones.civil(zone,day)
        val feed=provider
        val row=if(feed!=null)tab[day] else null
        val result=if(row!=null && feed!=null) {
          pub++
          PrayerSchedule.fromOnline(day,OnlineTimes.Day(feed.zone,Prayer.entries.zip(row).toMap()),civil)
        } else PrayerCalculator.calculate(day,lat,lon,method,madhab,civil)
        if(result.polarEstimate)polar++
        val stamp=day.atTime(12,0).atZone(civil).offset
        write(a,listOf(id,day,zone,lat,lon,method,madhab,if(row==null)"CALC" else feed!!.name,result.polarEstimate)+
          Prayer.entries.map{result[it].toLocalTime().toString().take(5)}+
          Prayer.entries.map{result[it].toLocalDate().toEpochDay()-day.toEpochDay()}+listOf(stamp,if(row==null)"" else feed!!.url))
      }
    }
    a.close()
    b.close()
    File(d,"counts.txt").writeText("catalog="+ids.size+" dates="+dates.size+" published="+pub+" polar="+polar+"\n")
  }
}
