package com.zikrtime.adhanprobe;
import android.app.Instrumentation;
import android.os.Bundle;
import android.os.SystemClock;
import android.content.Context;
import android.content.Intent;
import java.lang.ref.WeakReference;
import java.io.File;
import java.io.FileOutputStream;
import java.io.PrintWriter;
import java.io.StringWriter;
import org.json.JSONObject;

/** Debug-only stand-in for a local recording. No network client and no receiver invocation. */
public final class PlaybackProbe extends Instrumentation {
    private volatile Object player;
    private volatile String issue;
    private Class<?> type(String name) throws Exception {
        return Class.forName(name,true,getTargetContext().getClassLoader());
    }
    private void error(Throwable e) {
        StringWriter w=new StringWriter();
        e.printStackTrace(new PrintWriter(w));
        issue=w.toString();
    }
    private void startFile() {
        try {
            Class<?> service=type("com.zikrtime.app.audio.QuranPlaybackService");
            java.lang.reflect.Field field=service.getDeclaredField("active");
            field.setAccessible(true);
            Object active=((WeakReference<?>)field.get(null)).get();
            if(active==null)return;
            field=service.getDeclaredField("player");field.setAccessible(true);
            Object p=field.get(active);
            if(p==null)return;
            File input=new File(getTargetContext().getFilesDir(),"synthetic.wav");
            if(input.length()<100000)throw new IllegalStateException("PCM fixture missing");
            Class<?> builderClass=type("androidx.media3.common.MediaItem$Builder");
            Object builder=builderClass.getConstructor().newInstance();
            builderClass.getMethod("setUri",android.net.Uri.class).invoke(builder,android.net.Uri.fromFile(input));
            builderClass.getMethod("setMediaId",String.class).invoke(builder,"1");
            Object media=builderClass.getMethod("build").invoke(builder);
            Object files=type("androidx.media3.datasource.FileDataSource$Factory").getConstructor().newInstance();
            Class<?> factoryClass=type("androidx.media3.exoplayer.source.ProgressiveMediaSource$Factory");
            Object factory=factoryClass.getConstructor(type("androidx.media3.datasource.DataSource$Factory")).newInstance(files);
            Object source=factoryClass.getMethod("createMediaSource",type("androidx.media3.common.MediaItem")).invoke(factory,media);
            type("androidx.media3.exoplayer.ExoPlayer").getMethod("setMediaSource",type("androidx.media3.exoplayer.source.MediaSource")).invoke(p,source);
            type("androidx.media3.common.Player").getMethod("prepare").invoke(p);
            type("androidx.media3.common.Player").getMethod("play").invoke(p);
            player=p;
        } catch(Throwable t){error(t);}
    }
    private void record() {
        try {
            Class<?> cl=type("androidx.media3.common.Player");
            JSONObject obj=new JSONObject();
            obj.put("ms",System.currentTimeMillis());
            for(String name:new String[]{"isPlaying","getPlayWhenReady","getCurrentPosition","getDuration","getPlaybackState"})
                obj.put(name,cl.getMethod(name).invoke(player));
            android.util.AtomicFile out=new android.util.AtomicFile(new File(getTargetContext().getFilesDir(),"player-measurement.json"));
            FileOutputStream stream=out.startWrite();stream.write(obj.toString().getBytes("UTF-8"));out.finishWrite(stream);
        } catch(Throwable t){error(t);}
    }
    @Override public void onCreate(Bundle b){super.onCreate(b);start();}
    @Override public void onStart(){
        try{
            Context c=getTargetContext();
            String pkg=c.getPackageName();
            c.startActivity(new Intent().setClassName(pkg,pkg+".MainActivity").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                .putExtra("qa_screen","quran_audio").putExtra("qa_onboarded",true).putExtra("qa_lang","en").putExtra("qa_surah",1));
            SystemClock.sleep(3500);
            c.startService(new Intent().setClassName(pkg,pkg+".audio.QuranPlaybackService"));
            for(int i=0;i<35 && player==null && issue==null;i++){SystemClock.sleep(350);runOnMainSync(this::startFile);}
            if(player==null && issue==null)issue="No media session";
            for(int i=0;i<180 && issue==null;i++){runOnMainSync(this::record);SystemClock.sleep(350);}
        }catch(Throwable t){error(t);}
        Bundle bundle=new Bundle();bundle.putString("stream",issue==null?"done":issue);finish(issue==null?-1:1,bundle);
    }
}
