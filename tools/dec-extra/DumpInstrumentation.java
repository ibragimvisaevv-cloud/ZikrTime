package com.zikrtime.widgetprobe;
import android.app.Instrumentation;
import android.app.UiAutomation;
import android.os.Bundle;
import android.os.SystemClock;
import android.graphics.Rect;
import android.view.accessibility.AccessibilityNodeInfo;
import android.util.Xml;
import org.xmlpull.v1.XmlSerializer;
import java.io.FileOutputStream;
/** Isolated launcher scenario: snapshot a changing clock and use the launcher’s Remove menu item. */
public class DumpInstrumentation extends Instrumentation {
    private boolean remove;
    private static String action = "";
    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        remove = args != null && "compact".equals(args.getString("remove"));
        start();
    }
    private static boolean removeCompact(AccessibilityNodeInfo n, int depth) {
        if (depth > 50) return false;
        String description=s(n.getContentDescription());
        if (description.contains("2×1") && ("com.zikrtime.app".equals(s(n.getPackageName()))
             || description.contains("prayer") || description.contains("намаз"))) {
            AccessibilityNodeInfo owner=n;
            for (int i=0;i<5 && owner!=null;i++,owner=owner.getParent()) {
                String pkg=s(owner.getPackageName());
                if (!(pkg.equals("com.google.android.apps.nexuslauncher") || pkg.equals("com.android.launcher3"))) continue;
                for (AccessibilityNodeInfo.AccessibilityAction a : owner.getActionList()) {
                    String label=s(a.getLabel());
                    action += "["+label+"]";
                    if (label.equalsIgnoreCase("Remove") || label.equals("Удалить")) {
                        if (owner.performAction(a.getId())) return true;
                    }
                }
            }
        }
        for (int i=0;i<n.getChildCount();i++) {
            AccessibilityNodeInfo child=n.getChild(i);
            if (child!=null && child.isVisibleToUser() && removeCompact(child, depth+1)) return true;
        }
        return false;
    }
    @Override public void onStart() {
        Bundle result=new Bundle();
        try {
            UiAutomation automation=getUiAutomation(UiAutomation.FLAG_DONT_SUPPRESS_ACCESSIBILITY_SERVICES);
            AccessibilityNodeInfo root=null;
            for(int i=0;i<40 && root==null;i++) { root=automation.getRootInActiveWindow(); if(root==null)SystemClock.sleep(100); }
            if(root==null)throw new IllegalStateException("No active accessibility window");
            FileOutputStream file=new FileOutputStream(getTargetContext().getFilesDir()+"/window.xml");
            XmlSerializer xml=Xml.newSerializer();xml.setOutput(file,"UTF-8");xml.startDocument("UTF-8",true);xml.startTag(null,"hierarchy");
            node(xml,root,0); boolean removed=remove && removeCompact(root,0);xml.endTag(null,"hierarchy");xml.endDocument();file.close();root.recycle();
            result.putString("stream","snapshot saved; removed="+removed+" menu="+action);finish(-1,result);
        }catch(Exception e){result.putString("stream",e.toString());finish(1,result);}
    }
    private static String s(CharSequence text){return text==null?"":text.toString();}
    private static void node(XmlSerializer x,AccessibilityNodeInfo n,int depth)throws Exception {
        if(depth>60)return;
        Rect b=new Rect();n.getBoundsInScreen(b);
        x.startTag(null,"node");
        x.attribute(null,"text",s(n.getText()));x.attribute(null,"resource-id",s(n.getViewIdResourceName()));
        x.attribute(null,"class",s(n.getClassName()));x.attribute(null,"package",s(n.getPackageName()));
        x.attribute(null,"content-desc",s(n.getContentDescription()));
        x.attribute(null,"clickable",String.valueOf(n.isClickable()));x.attribute(null,"scrollable",String.valueOf(n.isScrollable()));
        x.attribute(null,"enabled",String.valueOf(n.isEnabled()));x.attribute(null,"selected",String.valueOf(n.isSelected()));
        x.attribute(null,"bounds","["+b.left+","+b.top+"]["+b.right+","+b.bottom+"]");
        for(int i=0;i<n.getChildCount();i++){AccessibilityNodeInfo child=n.getChild(i);if(child!=null){if(child.isVisibleToUser())node(x,child,depth+1);child.recycle();}}
        x.endTag(null,"node");
    }
}
