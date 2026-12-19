package com.zikrtime.widgetprobe;
import android.app.Instrumentation;
import android.app.UiAutomation;
import android.os.Bundle;
import android.os.SystemClock;
import android.graphics.Rect;
import android.view.InputDevice;
import android.view.MotionEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import java.io.PrintWriter;
import java.util.Random;
import java.util.HashSet;
import org.json.JSONObject;

/** Disposable fixture only. Count each down/move/up gesture once and stop at foreign windows. */
public class DumpInstrumentation extends Instrumentation {
    private static final String APP="com.zikrtime.app";
    private Bundle args;
    private UiAutomation bridge;
    private int nodes,labels,hash;
    private boolean storeScreen;
    private String reason="complete";
    private final HashSet<Integer> states=new HashSet<>();
    @Override public void onCreate(Bundle b) {super.onCreate(b);args=b;start();}
    private AccessibilityNodeInfo window(){
        for(int i=0;i<6;i++) {
            AccessibilityNodeInfo n=bridge.getRootInActiveWindow();
            if(n!=null)return n;
            SystemClock.sleep(60);
        }
        return null;
    }
    private void scan(AccessibilityNodeInfo n,int d){
        if(n==null || d>22 || nodes>=110)return;
        nodes++;
        CharSequence id=n.getViewIdResourceName(),text=n.getText(),desc=n.getContentDescription();
        if (id!=null && id.toString().startsWith("shop_"))storeScreen=true;
        if(id!=null)hash=31*hash+id.hashCode();
        if(text!=null && text.length()>0){hash=31*hash+text.toString().hashCode();labels++;}
        if(desc!=null && desc.length()>0){hash=31*hash+desc.toString().hashCode();labels++;}
        for(int i=0;i<n.getChildCount() && nodes<110;i++) {
            AccessibilityNodeInfo child=n.getChild(i);
            if(child!=null){if(child.isVisibleToUser())scan(child,d+1);child.recycle();}
        }
    }
    private boolean send(long start,int action,float x,float y) {
        MotionEvent e=MotionEvent.obtain(start,SystemClock.uptimeMillis(),action,x,y,0);
        e.setSource(InputDevice.SOURCE_TOUCHSCREEN);
        try{return bridge.injectInputEvent(e,false);}finally{e.recycle();}
    }
    @Override public void onStart(){
        Bundle out=new Bundle();
        try {
            bridge=getUiAutomation(UiAutomation.FLAG_DONT_SUPPRESS_ACCESSIBILITY_SERVICES);
            long seed=Long.parseLong(args.getString("seed"));
            Random rnd=new Random(seed);
            int budget=Integer.parseInt(args.getString("count"));
            if(budget<1 || budget>240)throw new IllegalArgumentException("Invalid burst");
            int done=0,taps=0,swipes=0,accepted=0,checked=0,foreground=0;
            long time=SystemClock.elapsedRealtime();
            try(PrintWriter trace=new PrintWriter(getTargetContext().getFilesDir()+"/trace.csv","UTF-8")){
                trace.println("step,elapsed_ms,kind,x,y,x2,y2,window,snapshot_hash,nodes,labels");
                while(done<budget) {
                    AccessibilityNodeInfo n=window();
                    if(n==null){reason="unavailable";break;}
                    if(!APP.contentEquals(String.valueOf(n.getPackageName()))) {
                        reason="window-"+String.valueOf(n.getPackageName());
                        n.recycle();break;
                    }
                    Rect area=new Rect();n.getBoundsInScreen(area);
                    if(area.width()<260 || area.height()<420){reason="small-window";n.recycle();break;}
                    if(done%20==0) {
                        nodes=0;labels=0;hash=11;
                        scan(n,0);
                        if(storeScreen){reason="store-excluded";n.recycle();break;}
                        checked++;
                        if(labels==0 || nodes<5){reason="no-readable-content";n.recycle();break;}
                        states.add(hash);
                        if(done>=100 && states.size()<2){reason="static";n.recycle();break;}
                    }
                    foreground++;
                    int window=n.getWindowId();n.recycle();
                    int w=area.width(),h=area.height();
                    int x=area.left+w/12+rnd.nextInt(w*5/6);
                    int y=area.top+h/9+rnd.nextInt(h*7/9);
                    boolean swipe=rnd.nextInt(10)<3;
                    int y2=swipe?Math.min(area.bottom-h/8,Math.max(area.top+h/8,y+(y<h/2?1:-1)*(h/8+rnd.nextInt(h/4)))):y;
                    long down=SystemClock.uptimeMillis();
                    boolean ok=send(down,MotionEvent.ACTION_DOWN,x,y);
                    if(swipe) {
                        for(int k=1;k<=4;k++){
                            SystemClock.sleep(14);
                            ok&=send(down,MotionEvent.ACTION_MOVE,x,y+(y2-y)*k/4f);
                        }
                    } else SystemClock.sleep(19);
                    ok&=send(down,MotionEvent.ACTION_UP,x,y2);
                    if(!ok){reason="input-rejected";break;}
                    accepted+=swipe?6:2;
                    if(swipe)swipes++;else taps++;
                    done++;
                    trace.println(done+","+(SystemClock.elapsedRealtime()-time)+","+(swipe?"swipe":"tap")+","+x+","+y+","+x+","+y2+","+window+","+hash+","+nodes+","+labels);
                    SystemClock.sleep(39);
                }
            }
            JSONObject report=new JSONObject();
            report.put("seed",seed).put("gestures",done).put("taps",taps).put("swipes",swipes)
              .put("sampled",checked).put("states",states.size()).put("foreground",foreground)
              .put("input_events",accepted).put("reason",reason);
            out.putString("stream","AUDIT="+report.toString()+"\n");
            finish(-1,out);
        }catch(Exception e){out.putString("stream","FIXTURE_ERROR="+e.toString());finish(1,out);}
    }
}