package ir.mahyaad.nativeapp;

import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.text.InputType;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.id;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class StudentTools {
    static void profile(MainActivity app,JSONObject profile) {
        app.layout(app.studentCopy("ویرایش حساب","حساب من"),app.studentCopy("مشخصات و برنامه مدرسه","بیا مشخصات و ساعت‌های مدرسه‌ات رو مرتب کنیم"),null);
        LinearLayout form=app.card(app.body());
        String[] keys={"full_name","school","goal","national_code","birth_date","parent_name","parent_phone","address","strengths","weaknesses"};
        String[] labels={"نام و نام خانوادگی","مدرسه","هدف","کد ملی","تاریخ تولد شمسی","نام ولی","شماره ولی","نشانی","نقاط قوت","نقاط قابل بهبود"};
        EditText[] fields=new EditText[keys.length];
        for (int i=0;i<keys.length;i++) fields[i]=input(app,form,profile,keys[i],labels[i],i==3||i==6?NUMBER:TEXT);
        LinearLayout grades=app.card(app.body());
        app.text(grades,app.studentCopy("معدل پایه‌ها","معدل‌های هر پایه"),16,PURPLE,true);
        EditText[] averages=new EditText[6];
        for (int i=0;i<averages.length;i++) averages[i]=input(app,grades,profile,"average_grade"+(i+7),persian("پایه "+(i+7)),NUMBER|InputType.TYPE_NUMBER_FLAG_DECIMAL);
        String[] days={"شنبه","یکشنبه","دوشنبه","سه‌شنبه","چهارشنبه","پنجشنبه","جمعه"};
        EditText[] school=new EditText[days.length],extras=new EditText[days.length];
        JSONObject schedule=obj(profile,"school_schedule"), supplemental=obj(profile,"extra_classes");
        for (int i=0;i<days.length;i++) {
            LinearLayout day=app.card(app.body());
            app.text(day,days[i],16,PURPLE,true);
            JSONArray classes=array(schedule.opt(days[i]));
            List<String> periods=new ArrayList<>();
            for (int j=0;j<classes.length();j++) periods.add(classes.optString(j));
            school[i]=app.field(day,app.studentCopy("درس‌های مدرسه، هر مورد یک خط","درس‌های مدرسه رو هر کدوم توی یه خط بنویس"),String.join("\n",periods),TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE);
            extras[i]=input(app,day,supplemental,days[i],app.studentCopy("کلاس فوق‌برنامه","کلاس‌های اضافه‌ات چی‌ان؟"),TEXT);
        }
        Button save=app.action(app.body(),app.studentCopy("ذخیره مشخصات","مشخصاتم رو ذخیره کن"),true,null);
        save.setOnClickListener(v -> {
            JSONObject payload=new JSONObject();
            try {
                if (value(fields[0]).length()<2) throw new IllegalArgumentException();
                for (int i=0;i<keys.length;i++) payload.put(keys[i],i==3||i==4||i==6?latin(value(fields[i])):value(fields[i]));
                for (int i=0;i<averages.length;i++) {
                    String number=latin(value(averages[i]));
                    if (!number.isEmpty()) {
                        double grade=Double.parseDouble(number);
                        if (!Double.isFinite(grade)||grade<0||grade>20) throw new IllegalArgumentException();
                        payload.put("average_grade"+(i+7),grade);
                    }
                }
                JSONObject scheduleUpdate=new JSONObject(),extraUpdate=new JSONObject();
                for(int i=0;i<days.length;i++) {
                    JSONArray classes=new JSONArray();
                    for(String item:value(school[i]).split("\n")) if(!item.trim().isEmpty()) classes.put(item.trim());
                    scheduleUpdate.put(days[i],classes);
                    extraUpdate.put(days[i],value(extras[i]));
                }
                payload.put("school_schedule",scheduleUpdate);
                payload.put("extra_classes",extraUpdate);
            } catch (Exception invalid) { app.toast(app.studentCopy("مقادیر فرم را بررسی کنید.","یه نگاه دوباره به چیزهایی که نوشتی بنداز.")); return; }
            app.submit(save,() -> app.api().call("PATCH","/profile",payload),ignored -> {
                app.toast(app.studentCopy("مشخصات ذخیره شد.","مشخصاتت رفت توی دفتر!"));
                app.onBackPressed();
            });
        });
    }

    static void password(MainActivity app) {
        app.layout(app.studentCopy("تغییر رمز عبور","عوض کردن رمز عبور"),app.studentCopy("حساب مهیاد","یه کلید تازه برای حساب مهیادت"),null);
        LinearLayout form=app.card(app.body());
        int secret=InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD;
        EditText previous=app.field(form,"رمز فعلی","",secret), next=app.field(form,"رمز جدید","",secret);
        EditText repeat=app.field(form,"تکرار رمز جدید","",secret);
        Button save=app.action(form,"ذخیره رمز جدید",true,null);
        save.setOnClickListener(v -> {
            String update=next.getText().toString();
            if(previous.length()==0||update.length()<8||!update.equals(repeat.getText().toString())) {
                app.toast("برای رمز جدید دست‌کم ۸ نویسه وارد کنید و آن را تکرار کنید.");
                return;
            }
            JSONObject payload=json("old_password",previous.getText().toString(),"password",update,"password_confirm",update);
            app.submit(save,() -> app.api().call("POST","/auth/change-password",payload),ignored -> {
                app.toast(app.studentCopy("رمز عبور تغییر کرد.","کلید تازهٔ حسابت آماده‌ست!"));
                app.onBackPressed();
            });
        });
    }

    static void calendar(MainActivity app) {
        app.layout("تقویم آموزشی",app.studentCopy("سرفصل‌ها و موعدهای آموزشی","ببین هر درس کی توی تقویمت جا داره"),null);
        app.remote("/students/"+id(app.userId())+"/academic-calendar", data -> {
            List<JSONObject> calendars = rows(array(object(data).opt("calendars")));
            if (calendars.isEmpty()) app.empty(app.studentCopy("مشاور هنوز تقویم آموزشی انتخاب نکرده است.","مشاورت هنوز برای اینجا تقویمی انتخاب نکرده."));
            for (JSONObject calendar : calendars) {
                LinearLayout header = app.card(app.body());
                app.text(header,string(calendar,"title"),18,PURPLE,true);
                app.showFields(header,calendar,"grade","پایه","major","رشته","designer_name","طراح");
                for (JSONObject node : rows(array(calendar.opt("nodes")))) dateRow(app,node,"title");
                if (array(calendar.opt("nodes")).length()==0)
                    for (JSONObject item : rows(array(calendar.opt("items")))) dateRow(app,item,"topics");
            }
        });
    }

    private static void dateRow(MainActivity app,JSONObject row,String title) {
        LinearLayout box = app.card(app.body());
        app.text(box,string(row,title),15,INK,true);
        app.showFields(box,row,"subject","درس");
        if (row.optInt("month")>0) app.text(box,persian(row.optInt("month")+" / "+row.optInt("day")),13,MUTED,false);
    }

    static void books(MainActivity app) {
        app.layout(app.studentCopy("کتاب‌های من","قفسهٔ کتاب‌هام"),app.studentCopy("منابع مطالعاتی","کتاب‌های درسیت رو اینجا بچین"),null);
        app.remote("/books", data -> {
            int visible = 0;
            for (JSONObject book : rows(array(data))) {
                boolean owned = book.optBoolean("owned");
                if (!book.optBoolean("active",true) && !owned) continue;
                visible++;
                LinearLayout row = app.card(app.body());
                app.text(row,string(book,"title"),17,PURPLE,true);
                app.showFields(row,book,"publisher","ناشر","publication_year","سال چاپ","grade","پایه","subject","درس");
                JSONArray topics = array(book.opt("topics"));
                if (topics.length()>0) app.action(row,app.studentCopy("مباحث و پرسش‌ها","توی این کتاب چیه؟"),false,() -> app.open(() -> bookDetails(app,book,topics)));
                Button toggle = app.action(row,owned ? app.studentCopy("حذف از کتاب‌های من","حذف از کتاب‌هایم") : app.studentCopy("افزودن به کتاب‌های من","افزودن به کتاب‌هایم"),false,null);
                toggle.setOnClickListener(v -> app.submit(toggle,() -> app.api().call("PUT","/books/"+id(string(book,"id"))+"/ownership",json("owned",!owned)),
                    ignored -> app.replacePage(() -> books(app))));
            }
            if (visible==0) app.empty(app.studentCopy("کتابی برای نمایش وجود ندارد.","هنوز کتابی به فهرستت اضافه نکردی."));
        });
    }

    private static void bookDetails(MainActivity app, JSONObject book, JSONArray topics) {
        app.layout(string(book,"title"),app.studentCopy("مباحث کتاب","موضوع‌های توی کتاب"),null);
        for (JSONObject topic : rows(topics)) {
            LinearLayout row=app.card(app.body());
            app.text(row,string(topic,"title"),16,PURPLE,true);
            app.showFields(row,topic,"available","موجود","assigned_count","دفعات تخصیص","total_questions","تعداد پرسش");
        }
    }

    static void subscription(MainActivity app) {
        app.layout("اشتراک و پرداخت‌ها",app.studentCopy("وضعیت و سابقه اشتراک","اشتراکت تا کی همراهته؟"),null);
        app.remote("/students/subscription-overview", data -> {
            JSONObject overview = object(data), current = obj(overview,"current");
            if (current.length()==0) app.empty(app.studentCopy("اشتراک فعال ندارید.","الان اشتراک فعالی نداری."));
            else {
                LinearLayout card=app.card(app.body());
                app.text(card,string(current,"plan_name"),17,PURPLE,true);
                app.showFields(card,current,"remaining_days","روز باقی‌مانده");
                dates(app,card,current,"starts_at","شروع","expires_at","انقضا");
            }
            for (String section:new String[]{"payments","subscriptions"}) {
                app.text(app.body(),section.equals("payments")?"سابقه پرداخت":"دوره‌های اشتراک",16,INK,true);
                for (JSONObject item:rows(array(overview.opt(section)))) {
                    LinearLayout row=app.card(app.body());
                    app.text(row,string(item,"plan_name"),15,PURPLE,true);
                    app.showFields(row,item,"amount","مبلغ (تومان)");
                    app.text(row,stateLabel(string(item,"status")),13,MUTED,false);
                    dates(app,row,item,"created_at","ثبت","starts_at","شروع","expires_at","انقضا");
                }
            }
        });
        app.remote("/subscriptions/pending-offer", data -> {
            JSONObject offer=object(data);
            if (offer.length()==0) return;
            LinearLayout card=app.card(app.body());
            app.text(card,"درخواست تمدید",17,PURPLE,true);
            app.showFields(card,offer,"amount","مبلغ (تومان)");
            dates(app,card,offer,"expires_at","اعتبار تا");
            Button pay=app.action(card,"ادامه به درگاه پرداخت",true,null);
            pay.setOnClickListener(v -> new AppDialog(app).setTitle("پرداخت اشتراک")
                .setMessage(persian(string(offer,"amount"))+" تومان")
                .setNegativeButton("انصراف",null).setPositiveButton("ادامه",(d,w) ->
                    app.submit(pay,() -> object(app.api().call("POST","/payments/start",json("order_id",string(offer,"order_id")))),
                        result -> openPayment(app,string(result,"redirect_url")))).show());
        });
    }

    private static void openPayment(MainActivity app,String redirect) {
        Uri uri=Uri.parse(redirect);
        String host=uri.getHost();
        if (host==null || !"https".equals(uri.getScheme()) || !(host.equals("zarinpal.com")||host.endsWith(".zarinpal.com"))) {
            app.toast("آدرس درگاه پرداخت معتبر دریافت نشد.");
            return;
        }
        try { app.startActivity(new Intent(Intent.ACTION_VIEW,uri)); }
        catch (RuntimeException unavailable) { app.toast("مرورگر برای باز کردن درگاه در دسترس نیست."); }
    }

    private static void dates(MainActivity app,LinearLayout view,JSONObject item,String... columns) {
        for (int i=0;i<columns.length;i+=2) {
            String value=string(item,columns[i]);
            if (!value.isEmpty()) app.text(view,columns[i+1]+"  ·  "+persian(jalali(value)),13,MUTED,false);
        }
    }

    private static String jalali(String value) {
        try {
            java.time.LocalDate date=java.time.LocalDate.parse(value.substring(0,10));
            android.icu.util.Calendar calendar=android.icu.util.Calendar.getInstance(
                android.icu.util.TimeZone.getTimeZone("Asia/Tehran"),new android.icu.util.ULocale("fa_IR@calendar=persian"));
            calendar.setTimeInMillis(date.atStartOfDay(java.time.ZoneId.of("Asia/Tehran")).toInstant().toEpochMilli());
            return String.format(Locale.ROOT,"%04d/%02d/%02d",calendar.get(1),calendar.get(2)+1,calendar.get(5));
        } catch (RuntimeException invalid) { return value; }
    }

    private static String stateLabel(String value) {
        switch(value) {
            case "active": return "فعال";
            case "pending_activation": return "در انتظار تأیید";
            case "paid": return "پرداخت‌شده";
            case "pending": return "در انتظار پرداخت";
            case "failed": return "ناموفق";
            case "expired": return "پایان‌یافته";
            default: return value;
        }
    }

    static void external(MainActivity app) {
        app.layout(app.studentCopy("کارنامه آزمون‌های آزمایشی","دفتر کارنامه‌های آزمون‌های آزمایشی"),app.studentCopy("نتایج آزمون‌های خارج از مهیاد","کارنامهٔ آزمون‌هایی که بیرون از مهیاد دادی"),null);
        String path="/students/"+id(app.userId())+"/external-results";
        app.action(app.body(),app.studentCopy("ثبت کارنامه","ثبت کارنامه"),true,() -> app.open(() -> externalEditor(app,path,new JSONObject())));
        app.remote(path,data -> {
            List<JSONObject> results=rows(array(data));
            if (results.isEmpty()) app.empty(app.studentCopy("کارنامه‌ای ثبت نشده است.","هنوز کارنامه‌ای ثبت نکردی."));
            for (JSONObject result:results) {
                LinearLayout row=app.card(app.body());
                app.text(row,string(result,"title"),17,PURPLE,true);
                app.showFields(row,result,"exam_date","تاریخ","organizer","برگزارکننده","scaled_score","تراز","rank","رتبه");
                app.action(row,"مشاهده و ویرایش",false,() -> app.open(() -> externalEditor(app,path,result)));
            }
        });
    }

    private static void externalEditor(MainActivity app,String path,JSONObject result) {
        app.layout(result.length()>0 ? "ویرایش کارنامه" : app.studentCopy("ثبت کارنامه","ثبت کارنامه"),"آزمون آزمایشی",null);
        LinearLayout form=app.card(app.body());
        EditText title=input(app,form,result,"title","نام آزمون",TEXT);
        EditText date=input(app,form,result,"exam_date","تاریخ شمسی مانند ۱۴۰۵/۰۹/۱۰",TEXT);
        EditText organizer=input(app,form,result,"organizer","برگزارکننده",TEXT);
        Score total=new Score(app,form,result);
        List<Score> scores = new ArrayList<>();
        LinearLayout subjects=app.column();
        app.body().addView(subjects);
        for (JSONObject subject:rows(array(result.opt("subjects")))) addSubject(app,subjects,scores,subject);
        app.action(app.body(),app.studentCopy("افزودن نتیجه درس","نتیجهٔ یه درس دیگه"),false,() -> {
            if (scores.size()<50) addSubject(app,subjects,scores,new JSONObject());
        });
        EditText notes=input(app,app.card(app.body()),result,"notes","یادداشت",TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        Button save=app.action(app.body(),app.studentCopy("ذخیره کارنامه","کارنامه‌ام رو ذخیره کن"),true,null);
        String rid=string(result,"id");
        save.setOnClickListener(v -> {
            try {
                if (value(title).length()<2 || value(organizer).length()<2 ||
                    !latin(value(date)).matches("[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}")) throw new IllegalArgumentException();
                JSONObject payload=total.result();
                JSONArray lessons=new JSONArray();
                for (Score score:scores) lessons.put(score.result());
                payload.put("title",value(title));payload.put("organizer",value(organizer));payload.put("exam_date",latin(value(date)));
                payload.put("notes",value(notes));payload.put("subjects",lessons);payload.put("version",result.optInt("version",1));
                app.submit(save,() -> app.api().call(rid.isEmpty()?"POST":"PUT",rid.isEmpty()?path:path+"/"+id(rid),payload),
                    ignored -> app.onBackPressed());
            } catch (Exception invalid) { app.toast("تاریخ، اطلاعات آزمون و تعداد سؤال‌ها را بررسی کنید."); }
        });
        if (!rid.isEmpty()) {
            Button remove=app.action(app.body(),"حذف کارنامه",false,null);
            remove.setOnClickListener(v -> new AppDialog(app).setTitle("کارنامه حذف شود؟")
                .setNegativeButton("انصراف",null).setPositiveButton("حذف",(d,w) ->
                    app.submit(remove,() -> app.api().call("DELETE",path+"/"+id(rid)+"?version="+result.optInt("version",1),null),
                        ignored -> app.onBackPressed())).show());
        }
    }

    private static void addSubject(MainActivity app,LinearLayout subjects,List<Score> scores,JSONObject data) {
        LinearLayout block=app.card(subjects);
        app.text(block,"نتیجه درس",16,PURPLE,true);
        EditText name=input(app,block,data,"name","درس",TEXT), topic=input(app,block,data,"topic","مبحث",TEXT);
        Score score=new Score(app,block,data);
        score.name=name;score.topic=topic;
        scores.add(score);
        app.action(block,"برداشتن درس",false,() -> { scores.remove(score);subjects.removeView(block); });
    }

    private static EditText input(MainActivity app,LinearLayout view,JSONObject data,String key,String title,int type) {
        return app.field(view,title,string(data,key),type);
    }

    private static final class Score {
        EditText name,topic;
        final EditText rank,scale,correct,wrong,questions;
        Score(MainActivity app,LinearLayout form,JSONObject data) {
            rank=input(app,form,data,"rank","رتبه",NUMBER);
            scale=input(app,form,data,"scaled_score","تراز",NUMBER|InputType.TYPE_NUMBER_FLAG_DECIMAL);
            questions=input(app,form,data,"total_questions","تعداد سؤال",NUMBER);
            correct=input(app,form,data,"correct_count","درست",NUMBER);
            wrong=input(app,form,data,"wrong_count","غلط",NUMBER);
        }
        JSONObject result() throws Exception {
            double points=Double.parseDouble(latin(value(scale)));
            int r=Integer.parseInt(latin(value(rank))), q=Integer.parseInt(latin(value(questions)));
            int c=Integer.parseInt(latin(value(correct))), w=Integer.parseInt(latin(value(wrong)));
            if (r<1||q<1||c<0||w<0||c+w>q||!Double.isFinite(points)||points<0) throw new IllegalArgumentException();
            JSONObject data=json("rank",r,"scaled_score",points,"total_questions",q,"correct_count",c,"wrong_count",w);
            if (name!=null) {
                if (value(name).isEmpty()||value(topic).isEmpty()) throw new IllegalArgumentException();
                data.put("name",value(name));data.put("topic",value(topic));
            }
            return data;
        }
    }
}
