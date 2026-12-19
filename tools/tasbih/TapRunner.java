package com.zikrtime.audit.taps;
import android.app.Instrumentation;
import android.app.UiAutomation;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.InputDevice;
import android.view.MotionEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import java.util.Locale;
public class TapRunner extends Instrumentation {
    private Bundle args;
    private UiAutomation ua;
    public void onCreate(Bundle b) { super.onCreate(b); args=b; start(); }
    private void focus(){
        // A newly attached accessibility service often has no active root for the first frame.
        // On this empty test device only dispatch to the ZikrTime activity.
        for(int i=0;i<30;i++){
            AccessibilityNodeInfo n=ua.getRootInActiveWindow();
            if(n!=null && "com.zikrtime.app".equals(String.valueOf(n.getPackageName())))return;
            if(i%5==0) {
                try(java.io.BufferedReader reader=new java.io.BufferedReader(new java.io.InputStreamReader(
                    new android.os.ParcelFileDescriptor.AutoCloseInputStream(ua.executeShellCommand("dumpsys window windows"))))){
                    String line;
                    while((line=reader.readLine())!=null) {
                        if(line.contains("mCurrentFocus=Window{") && line.contains("com.zikrtime.app/"))return;
                    }
                }catch(java.io.IOException e){throw new IllegalStateException("Window diagnostic",e);}
            }
            SystemClock.sleep(120);
        }
        throw new IllegalStateException("No foreground window for ZikrTime");
    }
    private void ev(long start,int action,int points,int x,int y) {
        MotionEvent.PointerProperties[] a=new MotionEvent.PointerProperties[points];
        MotionEvent.PointerCoords[] b=new MotionEvent.PointerCoords[points];
        for(int p=0;p<points;p++){
            a[p]=new MotionEvent.PointerProperties();
            a[p].id=p;
            a[p].toolType=MotionEvent.TOOL_TYPE_FINGER;
            b[p]=new MotionEvent.PointerCoords();
            b[p].x=x+180*p;b[p].y=y+45*p;
            b[p].pressure=1;b[p].size=0.1f;
        }
        MotionEvent e=MotionEvent.obtain(start,SystemClock.uptimeMillis(),action,points,a,b,0,0,1.0f,1.0f,0,0,InputDevice.SOURCE_TOUCHSCREEN,0);
        try { if(!ua.injectInputEvent(e,false)) throw new IllegalStateException("dispatch failure"); } finally { e.recycle(); }
    }
    private boolean activate(AccessibilityNodeInfo root, String text){
        if(root == null || !"com.zikrtime.app".equals(String.valueOf(root.getPackageName())))return false;
        if(root.isClickable() && String.valueOf(root.getText()).startsWith(text)){
            return root.performAction(AccessibilityNodeInfo.ACTION_CLICK);
        }
        for(int i=0;i<root.getChildCount();i++){
            if(activate(root.getChild(i), text))return true;
        }
        return false;
    }
    public void onStart(){
        Bundle out=new Bundle();
        try {
            ua=getUiAutomation();
            focus();
            String mode=args.getString("mode","tap");
            int count=Integer.parseInt(args.getString("count","1"));
            if(count<1||count>100)throw new IllegalArgumentException();
            int gap=Integer.parseInt(args.getString("gap","20"));
            long t0=SystemClock.uptimeMillis();
            if(mode.startsWith("access")){
                String title = mode.equals("accessCount") ? "Коснитесь бусин" :
                   mode.equals("accessDial") ? "Открыть настройки, 1 / 33" : "Открыть настройки, Субханаллах";
                for (int k=0;k<32;k++){
                    if(activate(ua.getRootInActiveWindow(), title)){
                        out.putString("result","sent=1 duration="+(SystemClock.uptimeMillis()-t0));
                        finish(-1,out);
                        return;
                    }
                    SystemClock.sleep(130);
                }
                throw new IllegalStateException("No enabled accessibility action for "+title);
            }
            for(int i=0;i<count;i++){
                if(i%20==0) focus();
                int x=200+(i%6)*47,y=714+(i%3)*15;
                long t=SystemClock.uptimeMillis();
                ev(t,MotionEvent.ACTION_DOWN,1,x,y);
                SystemClock.sleep(10);
                if(mode.equals("multi")){
                    ev(t,MotionEvent.ACTION_POINTER_DOWN | (1 << MotionEvent.ACTION_POINTER_INDEX_SHIFT),2,x,y);
                    SystemClock.sleep(75);
                    ev(t,MotionEvent.ACTION_POINTER_UP | (1 << MotionEvent.ACTION_POINTER_INDEX_SHIFT),2,x,y);
                } else if(mode.equals("reverse")){
                    ev(t,MotionEvent.ACTION_MOVE,1,x,y+210);
                    SystemClock.sleep(90);
                    ev(t,MotionEvent.ACTION_MOVE,1,x,y);
                    SystemClock.sleep(75);
                } else if(mode.equals("side")){
                    ev(t,MotionEvent.ACTION_MOVE,1,x+265,y+125);
                    x+=265;y+=125;SystemClock.sleep(50);
                }
                ev(t,mode.equals("cancel")?MotionEvent.ACTION_CANCEL:MotionEvent.ACTION_UP,1,x,y);
                if(i+1<count) SystemClock.sleep(gap);
            }
            out.putString("result","sent="+count+" duration="+(SystemClock.uptimeMillis()-t0));
            finish(-1,out);
        } catch(Throwable t){out.putString("reason",android.util.Log.getStackTraceString(t));finish(0,out);}
    }
}