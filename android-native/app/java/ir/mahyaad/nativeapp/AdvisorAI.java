package ir.mahyaad.nativeapp;

import android.widget.Button;
import android.widget.LinearLayout;
import org.json.JSONArray;
import org.json.JSONObject;

import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.id;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

/** Same analysis records, chat turns and read receipts as the web advisor panel. */
final class AdvisorAI {
    static void students(MainActivity app) {
        app.layout("پیشنهادات هوش مصنوعی", "برای مشاهده یا درخواست تحلیل، دانش‌آموز را انتخاب کنید.", null);
        app.remote("/ai/students", data -> {
            JSONArray students = array(data);
            if (students.length() == 0) app.empty("دانش‌آموزی برای بررسی وجود ندارد.");
            for (JSONObject student : rows(students)) {
                int unread = student.optInt("unread_analyses");
                String label = string(student,"full_name") + (unread > 0 ? " · " + unread + " تحلیل تازه" : "");
                app.action(app.body(), label, unread > 0, () -> app.open(() -> reviews(app,student)));
            }
        });
    }

    private static void reviews(MainActivity app, JSONObject student) {
        String name = string(student,"full_name");
        String path = "/ai/students/" + id(string(student,"id"));
        app.layout("پیشنهادات هوش مصنوعی", name, null);
        Button run = app.action(app.body(),"بررسی جدید",true,null);
        run.setOnClickListener(v -> app.submit(run,
            () -> object(app.api().call("POST",path+"/analyze",json())),
            result -> app.open(() -> detail(app,path,result))));
        app.action(app.body(),"گفت‌وگو با مهیار",false,() -> app.open(() -> {
            app.layout("گفت‌وگو با مهیار",name,null);
            history(app,app.body(),path+"/chat");
        }));
        Button lock = app.action(app.body(),"وضعیت گفت‌وگو",false,null);
        configureLock(app,lock,path,obj(student,"usage"));
        app.action(app.body(),"به‌روزرسانی تحلیل‌ها",false,() -> app.replacePage(() -> reviews(app,student)));
        app.remote(path+"/analyses", data -> {
            if (array(data).length()==0) app.empty("هنوز تحلیلی ثبت نشده است.");
            for (JSONObject review : rows(array(data))) {
                LinearLayout card = app.card(app.body());
                String label = "weekly".equals(string(review,"kind")) ? "تحلیل هفتگی" : "تحلیل دستی";
                String stamp = string(review,"created_at").replace('T',' ');
                app.text(card,label+" · "+stamp.substring(0,Math.min(16,stamp.length())),15,INK,true);
                String status = string(review,"status");
                if ("completed".equals(status)) {
                    app.action(card, review.optBoolean("unread") ? "مشاهده تحلیل تازه" : "مشاهده تحلیل",
                        review.optBoolean("unread"), () -> app.open(() -> detail(app,path,review)));
                } else {
                    app.text(card,"pending".equals(status) ? "در حال بررسی…" : string(review,"error"),14,MUTED,false);
                }
            }
        });
    }

    private static void configureLock(MainActivity app, Button button, String path, JSONObject usage) {
        boolean locked = usage.optBoolean("locked");
        button.setText(locked ? "فعال کردن گفت‌وگو با مهیار" : "توقف گفت‌وگو با مهیار");
        button.setOnClickListener(v -> app.submit(button,
            () -> object(app.api().call("PUT",path+"/lock",json("locked",!locked))),
            updated -> {
                try { usage.put("locked",updated.optBoolean("locked")); }
                catch (org.json.JSONException invalid) { app.toast("وضعیت را دوباره بررسی کنید."); }
                configureLock(app,button,path,usage);
            }));
    }

    private static void detail(MainActivity app, String path, JSONObject review) {
        app.layout("تحلیل وضعیت",string(review,"student_name"),null);
        if (!"completed".equals(string(review,"status"))) {
            app.empty("تحلیل هنوز آماده نیست.");
            return;
        }
        if (review.optBoolean("unread",true)) {
            String read = path+"/analyses/"+id(string(review,"id"))+"/read";
            app.load(() -> app.api().call("PUT",read,json()), ignored -> {});
        }
        JSONObject result = obj(review,"result");
        LinearLayout summary = app.card(app.body());
        String risk = string(result,"risk"), quality = string(result,"data_quality");
        app.text(summary,"اولویت پیگیری · "+("high".equals(risk)?"بالا":"medium".equals(risk)?"متوسط":"عادی"),15,PURPLE,true);
        app.text(summary,"کفایت اطلاعات · "+("good".equals(quality)?"خوب":"moderate".equals(quality)?"متوسط":"محدود"),15,MUTED,false);
        app.text(summary,string(result,"summary"),16,INK,false);
        section(app,result,"strengths","نقاط قوت");
        section(app,result,"weaknesses","نقاط ضعف");
        section(app,result,"changes","تغییرات اخیر");
        section(app,result,"next_week_plan","پیشنهاد هفته آینده");
        section(app,result,"advisor_actions","اقدام‌های مشاور");
        section(app,result,"questions","پرسش‌های پیشنهادی");
        section(app,result,"data_gaps","کمبود اطلاعات");
    }

    private static void section(MainActivity app, JSONObject result, String key, String title) {
        JSONArray items = array(result.opt(key));
        if (items.length()==0) return;
        LinearLayout card = app.card(app.body());
        app.text(card,title,17,PURPLE,true);
        for (int i=0; i<items.length(); i++) {
            JSONObject item = items.optJSONObject(i);
            if (item==null) app.text(card,"• "+items.optString(i),15,INK,false);
            else if (item.has("day")) {
                app.text(card,string(item,"day")+" · "+item.optInt("minutes")+" دقیقه",15,INK,true);
                app.text(card,string(item,"focus")+"\n"+string(item,"reason"),15,MUTED,false);
            } else {
                app.text(card,string(item,"point"),15,INK,true);
                app.text(card,string(item,"evidence"),15,MUTED,false);
            }
        }
    }

    static void history(MainActivity app, LinearLayout parent, String path) {
        app.remote(path, data -> {
            JSONObject page = object(data);
            if (!path.contains("?")) {
                JSONObject usage = obj(page,"usage");
                String status = usage.optBoolean("locked") ? "گفت‌وگو متوقف است" :
                    !usage.optBoolean("enabled") ? "مهیار غیرفعال است" :
                    "پیام باقی‌مانده این هفته · "+persian(String.valueOf(usage.optInt("remaining")));
                app.text(parent,status,14,MUTED,true);
            }
            String cursor = string(page,"next_cursor");
            if (!cursor.isEmpty()) {
                LinearLayout older = app.column();
                parent.addView(older);
                Button more = app.action(parent,"پیام‌های قبلی",false,null);
                more.setOnClickListener(v -> {
                    more.setVisibility(android.view.View.GONE);
                    history(app,older,path.split("\\?")[0]+"?before="+id(cursor));
                });
            }
            for (JSONObject turn : rows(array(page.opt("turns")))) {
                app.text(app.card(parent),string(turn,"message"),16,INK,true);
                String reply = string(turn,"reply");
                if (reply.isEmpty()) reply = string(turn,"error");
                app.text(app.card(parent),reply.isEmpty()?"در انتظار پاسخ…":reply,16,INK,false);
            }
        });
    }
}
