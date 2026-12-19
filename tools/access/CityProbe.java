package com.zikrtime.cityprobe;

import android.app.Instrumentation;
import android.app.UiAutomation;
import android.appwidget.*;
import android.content.ComponentName;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Rect;
import android.net.LocalServerSocket;
import android.net.LocalSocket;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.TextView;
import java.io.*;
import java.util.ArrayList;
import org.json.*;

// Test-only instrumentation in its own package, never shipped with the application.
public class CityProbe extends Instrumentation {
    private UiAutomation ua;
    private AppWidgetHost host;
    private AppWidgetHostView widget;
    private String widgetStatus = "not bound";
    private ArrayList<AccessibilityNodeInfo> nodes = new ArrayList<>();
    @Override public void onCreate(Bundle args) {super.onCreate(args); start();}
    @Override public void onStart() {
        Bundle result=new Bundle();
        try(LocalServerSocket server=new LocalServerSocket("city-audit")) {
            ua=getUiAutomation(UiAutomation.FLAG_DONT_SUPPRESS_ACCESSIBILITY_SERVICES);

            while(true) try(LocalSocket client = server.accept()) {
                BufferedReader in=new BufferedReader(new InputStreamReader(client.getInputStream(),"UTF-8"));
                PrintWriter out=new PrintWriter(new OutputStreamWriter(client.getOutputStream(),"UTF-8"),true);
                String line;
                while((line=in.readLine())!=null) {
                    if(line.equals("end")){finish(-1,result);return;}
                    try {out.println(call(new JSONObject(line)).toString());}
                    catch(Exception ex){out.println(new JSONObject().put("error",ex.toString()).toString());}
                }
            } catch(IOException ex){android.util.Log.w("CityProbe","closed",ex);}
        }catch(Exception e){result.putString("stream",e.toString());finish(1,result);}
    }
    private static String s(CharSequence text){return text==null?"":text.toString();}
    private void walk(AccessibilityNodeInfo n,JSONArray rows,int depth)throws Exception{
        if(n==null || depth>70)return;
        Rect b=new Rect();n.getBoundsInScreen(b);
        int index=nodes.size();
        nodes.add(n);
        rows.put(new JSONArray().put(index).put(s(n.getViewIdResourceName())).put(s(n.getText()))
            .put(s(n.getClassName())).put(s(n.getContentDescription())).put(n.isClickable()).put(n.isScrollable())
            .put(b.left).put(b.top).put(b.right).put(b.bottom).put(n.isEditable()).put(n.isChecked())
            .put(n.isFocusable()).put(n.isFocused()).put(n.isHeading()).put(n.isSelected()).put(n.isAccessibilityFocused())
            .put(n.isScreenReaderFocusable()).put(s(n.getStateDescription())).put(s(n.getHintText())).put(s(n.getPaneTitle()))
            .put(depth).put(n.isEnabled()).put(n.isCheckable()).put(s(n.getExtras().getCharSequence("AccessibilityNodeInfo.roleDescription")))
            .put(n.isPassword()));
        for(int i=0;i<n.getChildCount();i++){
            AccessibilityNodeInfo c=n.getChild(i);
            if(c!=null && c.isVisibleToUser())walk(c,rows,depth+1);
        }
    }
    private JSONObject call(JSONObject req)throws Exception {
        JSONObject r=new JSONObject().put("epoch",System.currentTimeMillis());
        String action=req.getString("a");
        if("dump".equals(action)){
            for(AccessibilityNodeInfo n:nodes)n.recycle();
            nodes.clear();
            ua.clearCache();
            AccessibilityNodeInfo root=ua.getRootInActiveWindow();
            JSONArray rows=new JSONArray();
            walk(root,rows,0);
            r.put("rows",rows).put("pkg",root==null?"":s(root.getPackageName()));
        }else if("shot".equals(action)){
            Bitmap b=ua.takeScreenshot();
            if(b!=null){
                try(FileOutputStream dst=getTargetContext().openFileOutput("current.jpg",0)){
                    r.put("saved",b.compress(Bitmap.CompressFormat.JPEG,88,dst));
                } finally{ b.recycle(); }
            }
        }else if("time".equals(action)){
            r.put("up",SystemClock.uptimeMillis());
        }else{
            AccessibilityNodeInfo node=nodes.get(req.getInt("n"));
            if("afocus".equals(action)) {
                boolean ok=node.performAction(AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS);
                r.put("ok",ok);
                SystemClock.sleep(120);
                node.refresh();
                r.put("focused",node.isAccessibilityFocused());
            }else if("text".equals(action)){
                Bundle payload=new Bundle();payload.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,req.getString("v"));
                r.put("ok",node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT,payload));
            }else if("scroll".equals(action)) r.put("ok",node.performAction(req.optBoolean("back")?AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD:AccessibilityNodeInfo.ACTION_SCROLL_FORWARD));
            else r.put("ok",node.performAction(AccessibilityNodeInfo.ACTION_CLICK));
        }
        return r;
    }
}