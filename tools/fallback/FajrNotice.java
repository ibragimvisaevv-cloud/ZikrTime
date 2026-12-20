package com.zikrtime.cityprobe;
import android.app.Notification;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;
import org.json.JSONObject;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

/** Temporary, networkless test observer in an otherwise empty Android emulator. */
public final class FajrNotice extends NotificationListenerService {
    @Override public void onListenerConnected() { save("ready", null); }
    @Override public void onListenerDisconnected() { save("disconnected", null); }
    @Override public void onNotificationPosted(StatusBarNotification sbn) { save("posted", sbn); }
    @Override public void onNotificationRemoved(StatusBarNotification sbn) { save("removed", sbn); }
    private synchronized void save(String event, StatusBarNotification sbn) {
        if (sbn != null && !"com.zikrtime.app".equals(sbn.getPackageName())) return;
        try {
            JSONObject data = new JSONObject().put("event",event).put("at",System.currentTimeMillis());
            if (sbn != null) {
                Notification n = sbn.getNotification();
                data.put("key",sbn.getKey()).put("id",sbn.getId()).put("channel",n.getChannelId());
                data.put("tag",sbn.getTag()).put("postTime",sbn.getPostTime());
                data.put("category",n.category).put("flags",n.flags);
                data.put("fgs",(n.flags & Notification.FLAG_FOREGROUND_SERVICE) != 0);
                data.put("title",String.valueOf(n.extras.getCharSequence(Notification.EXTRA_TITLE)));
                data.put("text",String.valueOf(n.extras.getCharSequence(Notification.EXTRA_TEXT)));
                data.put("bigText",String.valueOf(n.extras.getCharSequence(Notification.EXTRA_BIG_TEXT)));
                data.put("actionCount",n.actions == null ? 0 : n.actions.length);
                data.put("canOpen",n.contentIntent != null).put("fullScreen",n.fullScreenIntent != null);
            }
            try (FileOutputStream stream = openFileOutput("fajr.jsonl", MODE_APPEND)) {
                stream.write((data.toString()+"\n").getBytes(StandardCharsets.UTF_8));
            }
        } catch(Exception e) { throw new IllegalStateException(e); }
    }
}