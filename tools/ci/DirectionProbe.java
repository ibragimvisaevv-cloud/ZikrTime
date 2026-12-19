import android.app.Activity;
import android.content.Context;
import android.content.ContextWrapper;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** Android runtime probe. The supplied context only records intents and never dispatches them. */
public final class DirectionProbe {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }
    static final class FakeTarget extends ContextWrapper {
        final boolean installed;
        final List<String> seen = new ArrayList<>();
        FakeTarget(boolean present) { super(null); installed = present; }
        @Override public void startActivity(Intent action) {
            check(Intent.ACTION_VIEW.equals(action.getAction()), "expected ACTION_VIEW");
            String uri = action.getDataString();
            seen.add(uri);
            if (!installed && uri.startsWith("yandexmaps:")) throw new ActivityNotFoundException("test without client");
        }
    }
    public static void main(String[] args) throws Exception {
        Class<?> klass = Class.forName("com.zikrtime.app.prayer.QiblaProjectionKt");
        Method uncertain = klass.getMethod("uncertainHeading", int.class, Float.class);
        Method step = klass.getMethod("smoothHeading", Float.class, Float.class);
        Method top = klass.getMethod("screenTopBearing", float[].class, float.class);
        check((boolean)uncertain.invoke(null, 1, 0.02f), "low sensor confidence");
        check((boolean)uncertain.invoke(null, 3, 0.28f), "uncertain heading despite high status");
        check(!(boolean)uncertain.invoke(null, 3, 0.02f), "accurate heading");
        float a=(float)step.invoke(null, 359f, 1f), b=(float)step.invoke(null, 1f, 359f);
        check(Math.abs(a-359.5f)<0.001f && Math.abs(b-0.5f)<0.001f, "crossing north");
        check(top.invoke(null, new float[]{1,0,0, 0,0,-1, 0,1,0}, 5f)==null, "upright phone cannot determine screen-top bearing");
        System.out.println("PROBE compass: verified 3 confidence decisions, north crossing "+a+"/"+b+", vertical rejection");
        Class<?> screen = Class.forName("com.zikrtime.app.ui.PlacesScreenKt");
        Method route = screen.getMethod("openRoute", Context.class, double.class, double.class);
        String client="yandexmaps://maps.yandex.ru/?rtext=~43.331478,45.816439&rtt=pd";
        String web="https://yandex.ru/maps/?rtext=~43.331478,45.816439&rtt=pd";
        for (boolean hasApp : new boolean[]{true,false}) {
            FakeTarget fake = new FakeTarget(hasApp);
            route.invoke(null, fake, 43.331478,45.816439);
            check(fake.seen.equals(hasApp ? Arrays.asList(client) : Arrays.asList(client,web)), fake.seen.toString());
            System.out.println("PROBE route: captured in mock context, installed="+hasApp+" intents="+fake.seen);
        }
    }
}
