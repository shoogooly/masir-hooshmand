package ir.mahyaad.nativeapp;

import android.app.AlertDialog;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class OnlineExam {
    static void show(MainActivity app,JSONObject exam,String route) {
        app.layout(app.studentCopy("پاسخنامه آنلاین","پاسخنامهٔ آنلاین من"),string(exam,"title"),null);
        String key="online-exam:"+string(exam,"id");
        app.load(() -> {
            JSONObject sheet=object(app.api().call("GET",route,null));
            if(!app.advisor()&&!sheet.isNull("started_at")&&sheet.isNull("submitted_at")) {
                try {
                    String text=app.api().readPrivate(key);
                    JSONObject cached=text==null?new JSONObject():new JSONObject(text);
                    JSONArray saved=array(cached.opt("answers"));
                    if(cached.optInt("version",-1)==sheet.optInt("version") && saved.length()==array(sheet.opt("answers")).length()) {
                        sheet.put("device_answers",saved);
                    }
                } catch(Exception ignored) {}
            }
            return sheet;
        },sheet -> {
            JSONObject result=obj(sheet,"result");
            if(result.length()>0) {
                try {exam.put("answer_uploaded_at",string(sheet,"submitted_at"));}catch(Exception ignored){}
                renderResult(app,result);
            } else if(app.advisor()) renderKey(app,sheet);
            else if(sheet.isNull("started_at"))app.empty(app.studentCopy("برای شروع، ابتدا دفترچهٔ سؤال را باز یا دریافت کنید. زمان از اولین دریافت محاسبه می‌شود.","اول دفترچهٔ سؤال رو باز کن یا بگیر. با اولین دریافت، ساعت آزمون راه می‌افته!"));
            else new Editor(app,exam,route,key,sheet).render();
        });
    }

    private static void renderResult(MainActivity app,JSONObject result) {
        LinearLayout score=app.card(app.body());
        app.text(score,app.studentCopy("نتیجهٔ پاسخنامه آنلاین","ببین آزمونت چطور پیش رفت!"),19,PURPLE,true);
        app.showFields(score,result,"percentage","درصد کل","accuracy","دقت (٪)","correct","درست","wrong","غلط",
            "unanswered","بی‌پاسخ","total","تعداد سؤال","elapsed_minutes","دقایق اجرا",
            "average_seconds_per_question","میانگین ثانیه برای هر سؤال","overtime_seconds","ثانیه اضافه");
        app.text(score,result.optBoolean("negative_marking")?"نمره منفی اعمال شده است.":"نمره منفی اعمال نشده است.",13,MUTED,false);
        for(JSONObject section:rows(array(result.opt("sections")))) {
            LinearLayout row=app.card(app.body());
            app.text(row,string(section,"title"),16,PURPLE,true);
            app.showFields(row,section,"percentage","درصد","accuracy","دقت (٪)","total","تعداد","correct","درست","wrong","غلط","unanswered","بی‌پاسخ");
        }
        List<JSONObject> questions=rows(array(result.opt("questions")));
        if(!questions.isEmpty()) app.action(app.body(),"جزئیات تک‌تک سؤال‌ها",false,() -> app.open(() -> resultPage(app,questions,0)));
    }

    private static void resultPage(MainActivity app,List<JSONObject> questions,int first) {
        app.layout("جزئیات سؤال‌ها","نتیجه پاسخنامه آنلاین",null);
        int end=Math.min(first+20,questions.size());
        for(int i=first;i<end;i++) {
            JSONObject question=questions.get(i);
            LinearLayout row=app.card(app.body());
            String state=string(question,"status");
            String verdict="correct".equals(state)?"✓ درست":"wrong".equals(state)?"× غلط":"بی‌پاسخ";
            app.text(row,persian("سؤال "+string(question,"number"))+"  ·  "+string(question,"subject")+"  ·  "+verdict,15,PURPLE,true);
            app.showFields(row,question,"answer","پاسخ دانش‌آموز","correct_answer","گزینهٔ صحیح");
        }
        if(first>0)app.action(app.body(),app.studentCopy("سؤال‌های قبلی","بریم سؤال‌های قبلی"),false,() -> app.replacePage(() -> resultPage(app,questions,first-20)));
        if(end<questions.size())app.action(app.body(),app.studentCopy("سؤال‌های بعدی","بریم سؤال‌های بعدی"),true,() -> app.replacePage(() -> resultPage(app,questions,end)));
    }

    private static void renderKey(MainActivity app,JSONObject sheet) {
        app.empty("کلید ثبت‌شده · در انتظار اتمام آزمون توسط دانش‌آموز");
        JSONArray answers=array(sheet.opt("answer_key"));
        for(JSONObject section:rows(array(sheet.opt("sections")))) {
            LinearLayout row=app.card(app.body());
            app.text(row,string(section,"title"),16,PURPLE,true);
            int begin=section.optInt("start_number",1)-1, count=section.optInt("question_count");
            List<String> key=new ArrayList<>();
            for(int i=begin;i<begin+count;i++)key.add(persian((i+1)+" → "+answers.optInt(i)));
            app.text(row,String.join("    ·    ",key),14,INK,false);
        }
    }

    private static final class Editor {
        final MainActivity app;
        final JSONObject exam,sheet;
        final String route,key;
        final JSONArray answers;
        final List<JSONObject> sections;
        final Handler handler=new Handler(Looper.getMainLooper());
        final Runnable debounce=() -> save(false);
        int version, section, offset;
        String synced;
        boolean busy, attached, confirming;
        Button save,finish;
        LinearLayout questions;
        TextView state;

        Editor(MainActivity app,JSONObject exam,String route,String key,JSONObject sheet) {
            this.app=app;this.exam=exam;this.route=route;this.key=key;this.sheet=sheet;
            sections=rows(array(sheet.opt("sections")));
            JSONArray fromServer=array(sheet.opt("answers"));
            synced=fromServer.toString();
            JSONArray local=array(sheet.opt("device_answers"));
            answers=local.length()>0?local:fromServer;
            version=sheet.optInt("version");
        }

        void render() {
            LinearLayout banner=app.card(app.body());
            banner.setBackground(app.shape(0xffeee7f8,14));
            TextView time=app.text(banner,"",17,PURPLE,true);
            long start=Exams.timestamp(string(sheet,"started_at")), now=Exams.timestamp(string(sheet,"server_time"));
            long baseline=start>0&&now>=start?now-start:0, local=SystemClock.elapsedRealtime();
            Runnable timer=new Runnable(){
                @Override public void run(){
                    if(!attached)return;
                    long elapsed=(baseline+SystemClock.elapsedRealtime()-local)/1000;
                    time.setText("زمان سپری‌شده  ·  "+persian(String.format(Locale.ROOT,"%d:%02d",elapsed/60,elapsed%60)));
                    handler.postDelayed(this,1000);
                }
            };
            time.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener(){
                @Override public void onViewAttachedToWindow(View v){attached=true;timer.run();}
                @Override public void onViewDetachedFromWindow(View v){attached=false;handler.removeCallbacksAndMessages(null);}
            });
            if(time.isAttachedToWindow()){attached=true;timer.run();}
            app.text(banner,sheet.optBoolean("negative_marking")?"نمره منفی دارد: هر سه غلط، یک درست.":"این آزمون نمره منفی ندارد.",13,MUTED,false);
            if(sections.isEmpty()){app.empty(app.studentCopy("سؤالی برای این آزمون ثبت نشده است.","هنوز سؤالی برای این آزمون ثبت نشده."));return;}
            questions=app.card(app.body());
            state=app.text(app.body(),"",13,MUTED,false);
            save=app.action(app.body(),app.studentCopy("ذخیره پاسخ‌ها","جواب‌هام رو ذخیره کن"),false,() -> save(false));
            finish=app.action(app.body(),app.studentCopy("اتمام آزمون","تموم شد!"),true,this::confirm);
            updateControls();
            display();
        }

        void display() {
            questions.removeAllViews();
            JSONObject item=sections.get(section);
            app.text(questions,string(item,"title"),16,PURPLE,true);
            if(sections.size()>1)app.action(questions,"انتخاب درس ▾",false,() -> {
                String[] titles=new String[sections.size()];
                for(int i=0;i<titles.length;i++) titles[i]=string(sections.get(i),"title");
                new AppDialog(app).setTitle("درس").setItems(titles,(d,i) -> {section=i;offset=0;display();}).show();
            });
            int first=item.optInt("start_number",1)-1, count=item.optInt("question_count"), end=Math.min(offset+12,count);
            for(int i=offset;i<end;i++){
                int index=first+i;
                ExamForms.choices(app,questions,index+1,answers.optInt(index),choice -> {
                    try{answers.put(index,choice==0?JSONObject.NULL:choice);}catch(Exception invalid){return;}
                    checkpoint();updateControls();handler.removeCallbacks(debounce);handler.postDelayed(debounce,850);
                });
            }
            if(offset>0)app.action(questions,app.studentCopy("سؤال‌های قبلی","بریم سؤال‌های قبلی"),false,() -> {offset-=12;display();});
            if(end<count)app.action(questions,app.studentCopy("سؤال‌های بعدی","بریم سؤال‌های بعدی"),false,() -> {offset=end;display();});
        }

        void checkpoint() {
            String snapshot=json("version",version,"answers",answers).toString();
            app.cache(() -> {app.api().writePrivate(key,snapshot);return null;});
        }

        void updateControls() {
            boolean changed=!synced.equals(answers.toString());
            save.setEnabled(!busy&&!confirming&&changed);
            finish.setEnabled(!busy&&!confirming);
            state.setText(busy?app.studentCopy("در حال ذخیره…","دارم جواب‌هات رو توی دفتر می‌ذارم…"):changed?app.studentCopy("تغییرات ذخیره‌نشده در سرور","جواب‌های تازه‌ات هنوز ذخیره نشدن."):app.studentCopy("پاسخ‌ها ذخیره شده‌اند.","جواب‌هات توی دفتر جا گرفتن!"));
        }

        void confirm() {
            int blank=0;for(int i=0;i<answers.length();i++)if(answers.isNull(i))blank++;
            handler.removeCallbacks(debounce);
            confirming=true;updateControls();
            AlertDialog dialog=new AppDialog(app).setTitle(app.studentCopy("ثبت نهایی آزمون","آماده‌ای جواب‌هات رو تحویل بدی؟"))
                .setMessage(persian(blank+" سؤال بی‌پاسخ است. بعد از ثبت نهایی، امکان تغییر پاسخ‌ها وجود ندارد."))
                .setNegativeButton("ادامه آزمون",null).setPositiveButton("ثبت نهایی",(d,w) -> {confirming=false;save(true);}).create();
            dialog.setOnDismissListener(d -> {
                confirming=false;updateControls();
                if(!busy&&!synced.equals(answers.toString()))handler.postDelayed(debounce,850);
            });
            dialog.show();
        }

        void save(boolean finalSubmission) {
            if(!attached||busy||confirming||!finalSubmission&&synced.equals(answers.toString()))return;
            JSONArray copy=new JSONArray();
            for(int i=0;i<answers.length();i++)copy.put(answers.opt(i));
            JSONObject data=json("version",version,"answers",copy);
            busy=true;updateControls();
            app.load(() -> object(app.api().call(finalSubmission?"POST":"PUT",route+(finalSubmission?"/finish":""),data)), saved -> {
                busy=false;
                if(finalSubmission) {
                    app.cache(() -> {app.api().writePrivate(key,"{}");return null;});
                    app.replacePage(() -> show(app,exam,route));
                    return;
                }
                version=saved.optInt("version",version);
                synced=copy.toString();
                checkpoint();updateControls();
                if(!synced.equals(answers.toString()))handler.postDelayed(debounce,850);
            }, error -> {
                busy=false;updateControls();
                state.setText(error instanceof MahyaadApi.ApiError?error.getMessage():"ذخیره نشد. پاسخ‌های فعلی روی گوشی نگه داشته شد.");
                if(error instanceof MahyaadApi.ApiError&&((MahyaadApi.ApiError)error).status==409)
                    app.action(app.body(),"دریافت نسخهٔ ذخیره‌شده در سرور",false,() -> app.replacePage(() -> show(app,exam,route)));
            });
        }
    }
}
