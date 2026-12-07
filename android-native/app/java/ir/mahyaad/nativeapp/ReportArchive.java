package ir.mahyaad.nativeapp;

import android.app.AlertDialog;
import android.graphics.drawable.GradientDrawable;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.id;

final class ReportArchive {
    private static final int PLUM = 0xff43265f, BORDER = 0xffe0d8ec;

    static void open(MainActivity app, JSONObject student) {
        open(app,student,"");
    }

    static void open(MainActivity app, JSONObject student, String preferred) {
        app.layout("گزارش کار", string(student,"full_name"), null);
        app.remote("/plans", data -> {
            List<JSONObject> plans = new ArrayList<>();
            for (JSONObject plan : rows(array(data))) {
                if (string(student,"id").equals(string(plan,"student_id")) && "published".equals(string(plan,"status")))
                    plans.add(plan);
            }
            plans.sort(Comparator.comparingInt((JSONObject plan) -> plan.optInt("publication_number")).reversed()
                .thenComparing(plan -> string(plan,"published_at"), Comparator.reverseOrder())
                .thenComparingInt(plan -> -plan.optInt("version")));
            if (plans.isEmpty()) app.empty("هنوز برنامه‌ای برای این دانش‌آموز ارسال نشده است.");
            else {
                int selected=0;
                for(int i=0;i<plans.size();i++) if(preferred.equals(string(plans.get(i),"id"))) {selected=i;break;}
                int index=selected;
                app.replacePage(() -> show(app,student,plans,index));
            }
        });
    }

    private static void show(MainActivity app, JSONObject student, List<JSONObject> plans, int selected) {
        app.layout("گزارش کار", string(student,"full_name"), null);
        LinearLayout selector = app.card(app.body());
        heading(app,selector,"plan","نسخهٔ برنامه",16);
        Button pick = app.action(selector, label(plans.get(selected)) + "  ▾", false, () -> {
            String[] options = new String[plans.size()];
            for (int i=0;i<plans.size();i++) options[i]=label(plans.get(i));
            new AppDialog(app).setTitle("انتخاب برنامهٔ ارسال‌شده")
                .setSingleChoiceItems(options,selected,(dialog,index) -> {
                    dialog.dismiss();
                    if (index!=selected) app.replacePage(() -> show(app,student,plans,index));
                }).setNegativeButton("بستن",null).show();
        });
        pick.setSingleLine(false);
        pick.setMaxLines(2);
        JSONObject plan = plans.get(selected);
        app.remote("/plans/"+id(string(plan,"id"))+"/study-reports", data -> {
            JSONObject reports=object(data);
            PlanDocuments.offer(app,selector,plan,reports,string(student,"full_name"));
            render(app,plan,reports);
        });
    }

    private static String label(JSONObject plan) {
        int number=plan.optInt("publication_number",plan.optInt("version"));
        String title=string(plan,"title"), week=string(plan,"week_label");
        return (number>0 ? "نسخهٔ "+persian(Integer.toString(number))+" · " : "")+title+(week.isEmpty()?"":" · "+persian(week));
    }

    private static void render(MainActivity app, JSONObject plan, JSONObject reports) {
        LinearLayout summary = app.card(app.body());
        summary.setBackground(app.shape(0xfff3eefb,14));
        heading(app,summary,"spark","مأموریت هفته",15);
        String mission=string(plan,"weekly_mission");
        app.text(summary,mission.isEmpty()?"ثبت نشده است.":mission,14,PLUM,false);
        List<JSONObject> activities=rows(array(plan.opt("activities")));
        activities.sort(Comparator.comparing(item -> string(item,"start_time")));
        for (JSONObject day : rows(array(plan.opt("days")))) {
            String label=string(day,"label"), key=day.optString("key",label);
            LinearLayout panel=app.card(app.body());
            stroke(app,panel,WHITE,16);
            heading(app,panel,"plan",label+"  "+persian(string(day,"date")),17);
            boolean present=false;
            for (JSONObject item : activities) {
                if (!key.equals(string(item,"day"))) continue;
                present=true;
                JSONObject values=obj(obj(obj(reports,"activities"),string(item,"id")),"values");
                activity(app,panel,plan,item,values);
            }
            if (!present) app.text(panel,"برای این روز فعالیتی ثبت نشده است.",13,MUTED,false);
            LinearLayout end=compactBox(app,panel);
            end.setBackground(app.shape(0xfff8f5fc,12));
            heading(app,end,"article","جمع‌بندی روز "+label,15);
            int before=end.getChildCount();
            JSONObject values=obj(obj(obj(reports,"days"),key),"values");
            metrics(app,end,values,"focus","تمرکز"," از ۵","energy","انرژی"," از ۵");
            metrics(app,end,values,"sleep_hours","خواب شب قبل"," ساعت","stress","استرس"," از ۵");
            field(app,end,values,"distractions","عوامل حواس‌پرتی","");
            field(app,end,values,"stress_source","منشأ استرس","");
            emptyIfNeeded(app,end,before);
        }
    }

    private static void activity(MainActivity app, LinearLayout panel, JSONObject plan, JSONObject item, JSONObject values) {
        LinearLayout block=compactBox(app,panel);
        stroke(app,block,WHITE,12);
        LinearLayout top=compactBox(app,block);
        top.setBackground(app.shape(0xffeee5fa,10));
        heading(app,top,"article",string(item,"title"),15);
        String times="volume".equals(string(plan,"plan_mode")) ? item.optInt("planned_minutes")+" دقیقه" :
            string(item,"start_time")+" تا "+string(item,"end_time");
        String subject=string(item,"subject");
        app.text(top,persian(times)+(subject.isEmpty()?"":"  ·  "+subject),13,PLUM,false);
        int before=block.getChildCount();
        String status=string(values,"status");
        if ("not_done".equals(status)) {
            app.text(block,"× انجام نشد",14,0xffa02e48,true);
            field(app,block,values,"not_done_reason","دلیل انجام نشدن","");
        } else {
            if ("done".equals(status)) app.text(block,"✓ انجام شد",14,0xff17634c,true);
            metrics(app,block,values,"actual_minutes","زمان انجام"," دقیقه","question_count","تعداد سؤال","");
            metrics(app,block,values,"correct","درست","","wrong","غلط","","unanswered","بی‌پاسخ","");
            field(app,block,values,"quality","ارزیابی کیفیت","");
        }
        emptyIfNeeded(app,block,before);
    }

    private static void heading(MainActivity app, LinearLayout box, String icon, String title, int size) {
        TextView text=app.text(box,title,size,PLUM,true);
        text.setCompoundDrawablesRelative(NativeDesign.icon(icon,PLUM,app.dp(19)),null,null,null);
        text.setCompoundDrawablePadding(app.dp(8));
    }
    private static LinearLayout compactBox(MainActivity app,LinearLayout parent) {
        LinearLayout box=app.column();
        box.setPadding(app.dp(9),app.dp(4),app.dp(9),app.dp(4));
        LinearLayout.LayoutParams size=new LinearLayout.LayoutParams(-1,-2);
        size.topMargin=app.dp(4);
        parent.addView(box,size);
        return box;
    }
    private static void metrics(MainActivity app,LinearLayout box,JSONObject values,String... columns) {
        List<String> data=new ArrayList<>();
        for(int i=0;i<columns.length;i+=3) {
            String value=string(values,columns[i]);
            if(!value.isEmpty())data.add(columns[i+1]+" "+persian(value)+columns[i+2]);
        }
        if(!data.isEmpty())app.text(box,String.join("   ·   ",data),13,INK,false);
    }
    private static void stroke(MainActivity app, LinearLayout panel, int color, int radius) {
        GradientDrawable shape=app.shape(color,radius);
        shape.setStroke(app.dp(1),BORDER);
        panel.setBackground(shape);
    }
    private static void field(MainActivity app, LinearLayout box, JSONObject values, String key, String label, String units) {
        String value=string(values,key);
        if (!value.isEmpty()) app.text(box,label+"  ·  "+persian(value)+units,14,INK,false);
    }
    private static void emptyIfNeeded(MainActivity app, LinearLayout box, int before) {
        if (box.getChildCount()==before) app.text(box,"هنوز گزارشی ثبت نشده است.",13,MUTED,false);
    }
}
