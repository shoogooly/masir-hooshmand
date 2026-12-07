package ir.mahyaad.nativeapp;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.BitmapFactory;
import android.os.Build;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;
import static ir.mahyaad.nativeapp.MainActivity.*;

public final class PhoneAlerts extends JobService {
    private static final String CHANNEL="mahyaad_announcements";
    private static final int JOB=4026;
    static final String OPEN_ALERT="ir.mahyaad.OPEN_ALERT";

    static void schedule(Context context) {
        JobScheduler scheduler=context.getSystemService(JobScheduler.class);
        if(scheduler.getPendingJob(JOB)!=null) return;
        int result=scheduler.schedule(new JobInfo.Builder(JOB,new ComponentName(context,PhoneAlerts.class))
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPeriodic(JobInfo.getMinPeriodMillis()).setPersisted(true).build());
        if(result!=JobScheduler.RESULT_SUCCESS) android.util.Log.w("MahyaadAlerts","Background job was not scheduled");
    }

    static synchronized void clear(Context context) {
        context.getSystemService(JobScheduler.class).cancel(JOB);
        context.getSystemService(NotificationManager.class).cancelAll();
        context.getSharedPreferences(CHANNEL,Context.MODE_PRIVATE).edit().clear().apply();
    }

    static synchronized void deliver(Context context,Object data,String account) {
        if(!MahyaadApi.shared(context).ownsSession(account)) return;
        if(Build.VERSION.SDK_INT>=33 && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
            !=PackageManager.PERMISSION_GRANTED) return;
        NotificationManager manager=context.getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL,"اعلان‌های مهیاد",NotificationManager.IMPORTANCE_DEFAULT));
        if(!manager.areNotificationsEnabled()) return;
        SharedPreferences store=context.getSharedPreferences(CHANNEL,Context.MODE_PRIVATE);
        Set<String> previous=store.getStringSet(account,Collections.emptySet());
        Set<String> unread=new HashSet<>();
        int logo=context.getResources().getIdentifier("mahyaad_notification","drawable",context.getPackageName());
        android.graphics.Bitmap brand=BitmapFactory.decodeResource(context.getResources(),logo);
        ArrayList<JSONObject> notices=new ArrayList<>(rows(array(data)));
        Collections.reverse(notices);
        for(JSONObject item:notices) {
            String id=string(item,"id");
            if(id.isEmpty() || !string(item,"read_at").isEmpty()) continue;
            unread.add(id);
            if(previous.contains(id)) continue;
            Intent open=new Intent(context,MainActivity.class).setFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP)
                .putExtra(OPEN_ALERT,id);
            PendingIntent tap=PendingIntent.getActivity(context,id.hashCode(),open,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
            manager.notify(id,1,new Notification.Builder(context,CHANNEL)
                .setSmallIcon(logo).setLargeIcon(brand)
                .setContentTitle(string(item,"title")).setContentText(string(item,"body"))
                .setStyle(new Notification.BigTextStyle().bigText(string(item,"body")))
                .setVisibility(Notification.VISIBILITY_PRIVATE).setContentIntent(tap).setAutoCancel(true).build());
        }
        for(String id:previous) if(!unread.contains(id)) manager.cancel(id,1);
        store.edit().putStringSet(account,unread).apply();
    }

    @Override public boolean onStartJob(JobParameters params) {
        new Thread(() -> {
            boolean retry=false;
            try {
                MahyaadApi api=MahyaadApi.shared(this);
                JSONObject identity=api.backgroundIdentity();
                if(identity!=null) {
                    String account=string(identity,"id");
                    Object notices=api.call("GET","/notifications",null);
                    deliver(this,notices,account);
                }
            } catch(java.io.IOException unavailable) {
                retry=true;
            } catch(Exception error) {
                android.util.Log.w("MahyaadAlerts","Background notification check failed");
            } finally { jobFinished(params,retry); }
        },"mahyaad-alerts").start();
        return true;
    }

    @Override public boolean onStopJob(JobParameters params) { return MahyaadApi.shared(this).hasSession(); }
}
