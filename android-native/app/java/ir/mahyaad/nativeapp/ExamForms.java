package ir.mahyaad.nativeapp;

import android.app.AlertDialog;
import android.net.Uri;
import android.text.InputFilter;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.id;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class ExamForms {
    private static final int MULTILINE = TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE;

    static void create(MainActivity app,JSONObject student) {
        new Builder(app,student).show();
    }

    static void analysis(MainActivity app,JSONObject exam,String path) {
        app.layout("تحلیل آزمون و منابع",string(exam,"title"),null);
        LinearLayout form=app.card(app.body());
        app.text(form,"ثبت تحلیل، لینک منابع و فایل درسنامه اختیاری است.",14,MUTED,false);
        EditText analysis=input(app,form,"تحلیل و نقاط نیازمند مطالعه",string(exam,"analysis_text"),MULTILINE,10000);
        JSONArray links=array(exam.opt("resource_links"));
        List<String> previous=new ArrayList<>();
        for(int i=0;i<links.length();i++) previous.add(links.optString(i));
        EditText resources=input(app,form,"لینک‌های آموزشی، هر لینک در یک خط",String.join("\n",previous),MULTILINE,12000);
        ExamPdf[] lesson={null};
        file(app,form,"انتخاب درسنامهٔ PDF (اختیاری)",selected -> lesson[0]=selected);
        Button save=app.action(form,"ارسال تحلیل و منابع",true,null);
        save.setOnClickListener(v -> {
            JSONArray urls=new JSONArray();
            for(String raw:value(resources).split("\\R")) {
                String link=raw.trim();
                if(link.isEmpty()) continue;
                Uri uri=Uri.parse(link);
                if (!webLink(uri)||urls.length()>=20) {
                    app.toast("حداکثر ۲۰ لینک معتبر HTTP یا HTTPS، هر کدام در یک خط وارد کنید.");
                    return;
                }
                urls.put(link);
            }
            String text=value(analysis);
            ExamPdf attachment=lesson[0];
            app.submit(save,() -> object(app.api().call("PATCH",path+"/analysis",
                json("analysis_text",text,"resource_links",urls,"lesson_file",attachment==null?null:attachment.payload(app)))),
                updated -> {
                    Exams.update(exam,updated);
                    app.toast("تحلیل و منابع ارسال شد.");
                    app.onBackPressed();
                });
        });
    }

    static void answer(MainActivity app,JSONObject exam,String path) {
        app.layout("پاسخنامه‌ام را بفرستم (PDF)",string(exam,"title"),null);
        LinearLayout form=app.card(app.body());
        ExamPdf[] attachment={null};
        file(app,form,"PDF جواب‌هام رو انتخاب کن",selected -> attachment[0]=selected);
        EditText notes=input(app,form,"حرفی برای مشاورت داری؟","",MULTILINE,5000);
        Button send=app.action(form,"جواب‌هام رو بفرست",true,null);
        send.setOnClickListener(v -> {
            ExamPdf selected=attachment[0];
            if(selected==null){ app.toast("اول فایل PDF جواب‌هات رو بردار تا بفرستیم."); return; }
            String note=value(notes);
            app.submit(send,() -> app.api().call("POST",path+"/answer",json("notes",note,"answer_file",selected.payload(app))),ignored -> {
                Exams.update(exam,ignored);
                app.toast("بزن قدش! پاسخنامه‌ات برای مشاور فرستاده شد.");
                app.onBackPressed();
            });
        });
    }

    static boolean webLink(Uri uri) {
        return uri.getHost()!=null && !uri.getHost().isEmpty() && uri.getUserInfo()==null &&
            ("https".equalsIgnoreCase(uri.getScheme())||"http".equalsIgnoreCase(uri.getScheme()));
    }

    private static Button file(MainActivity app,LinearLayout form,String label,MainActivity.Result<ExamPdf> receive) {
        Button button=app.action(form,label,false,null);
        button.setOnClickListener(v -> app.pdfDocument(null,uri -> app.submit(button,() -> new ExamPdf(app,uri),file -> {
            button.setText("✓ "+file.name);
            receive.use(file);
        })));
        return button;
    }

    private static EditText input(MainActivity app, LinearLayout form, String label, String value, int type, int maxLength) {
        EditText edit=app.field(form,label,value,type);
        edit.setFilters(new InputFilter[]{new InputFilter.LengthFilter(maxLength)});
        return edit;
    }

    static void choices(MainActivity app,LinearLayout parent,int number,int selected,MainActivity.Result<Integer> choose) {
        LinearLayout row=new LinearLayout(app);
        row.setGravity(Gravity.CENTER_VERTICAL);
        parent.addView(row,new LinearLayout.LayoutParams(-1,-2));
        TextView label=app.text(row,"سؤال "+persian(Integer.toString(number)),12,INK,true);
        label.setLayoutParams(new LinearLayout.LayoutParams(app.dp(60),-2));
        Button[] options=new Button[4];
        int[] picked={selected};
        for(int i=0;i<4;i++) {
            int choice=i+1;
            Button option=app.action(row,persian(Integer.toString(choice)),false,null);
            option.setContentDescription("سؤال "+persian(Integer.toString(number))+"، گزینه "+persian(Integer.toString(choice)));
            option.setMinWidth(0);
            option.setPadding(0,0,0,0);
            LinearLayout.LayoutParams box=new LinearLayout.LayoutParams(0,app.dp(44),1);
            box.setMargins(app.dp(2),app.dp(2),app.dp(2),app.dp(2));
            option.setLayoutParams(box);
            options[i]=option;
            paintChoice(app,option,choice==selected);
            option.setOnClickListener(v -> {
                picked[0]=picked[0]==choice?0:choice;
                for(int n=0;n<options.length;n++) paintChoice(app,options[n],picked[0]==n+1);
                choose.use(picked[0]);
            });
        }
    }

    private static void paintChoice(MainActivity app,Button option,boolean selected) {
        option.setSelected(selected);
        option.setBackground(app.shape(selected?PURPLE:0xfff0e9fb,8));
        option.setTextColor(selected?WHITE:PURPLE);
    }

    private static final class Builder {
        private final MainActivity app;
        private final JSONObject student;
        private final List<Section> sections=new ArrayList<>();
        private final String batch=UUID.randomUUID().toString();
        private ExamPdf question;
        private LinearLayout key;
        private final List<JSONObject> eligible=new ArrayList<>();
        private final Set<String> recipients=new HashSet<>();
        private boolean negative;

        Builder(MainActivity app,JSONObject student) { this.app=app;this.student=student;sections.add(new Section()); }

        void show() {
            boolean group=student==null;
            app.layout(group?"طراحی آزمون گروهی":"ارسال آزمون جدید",group?"انتخاب دانش‌آموزان و ساخت آزمون":string(student,"full_name"),null);
            LinearLayout form=app.card(app.body());
            if(group) groupPicker(form);
            EditText title=input(app,form,"عنوان آزمون","",TEXT,180);
            EditText duration=input(app,form,"زمان پیشنهادی به دقیقه (اختیاری)","",NUMBER,4);
            EditText instructions=input(app,form,"توضیحات برای دانش‌آموز","",MULTILINE,5000);
            file(app,form,"انتخاب دفترچهٔ سؤال PDF",selected -> question=selected);
            Switch online=new Switch(app); online.setTypeface(app.font());
            online.setText("پاسخنامهٔ آنلاین چهارگزینه‌ای");online.setChecked(true);
            form.addView(online,new LinearLayout.LayoutParams(-1,app.dp(49)));
            LinearLayout onlineBox=app.card(app.body());
            onlineBox.setBackground(app.shape(0xfffcfaff,14));
            Switch penalty=new Switch(app); penalty.setTypeface(app.font());
            penalty.setText("نمره منفی (هر سه غلط، یک درست)");penalty.setChecked(negative);
            penalty.setOnCheckedChangeListener((v,checked) -> negative=checked);
            onlineBox.addView(penalty,new LinearLayout.LayoutParams(-1,app.dp(49)));
            key=app.column();onlineBox.addView(key);
            drawKey();
            online.setOnCheckedChangeListener((v,checked) -> onlineBox.setVisibility(checked?View.VISIBLE:View.GONE));
            Button send=app.action(app.body(),group?"ارسال آزمون گروهی":"ارسال آزمون برای دانش‌آموز",true,null);
            send.setOnClickListener(v -> {
                String name=value(title), notes=value(instructions);
                if(name.length()<2 || question==null || group && recipients.isEmpty()) {
                    app.toast("عنوان، دفترچهٔ PDF و گیرندهٔ آزمون را مشخص کنید.");
                    return;
                }
                if(group&&recipients.size()>500) {
                    app.toast("برای هر آزمون گروهی حداکثر ۵۰۰ دانش‌آموز انتخاب کنید.");
                    return;
                }
                Integer minutes=null;
                if(!value(duration).isEmpty()) {
                    try{minutes=Integer.parseInt(latin(value(duration)));}catch(NumberFormatException ignored){}
                    if(minutes==null||minutes<1||minutes>1440) {app.toast("مدت آزمون باید بین ۱ تا ۱۴۴۰ دقیقه باشد.");return;}
                }
                JSONObject sheet=online.isChecked()?definition():null;
                if(online.isChecked()&&sheet==null)return;
                ExamPdf attachment=question;
                Integer time=minutes;
                JSONArray targets=new JSONArray(recipients);
                String prompt=group?"آزمون برای "+persian(Integer.toString(targets.length()))+" دانش‌آموز ارسال شود؟":"آزمون برای دانش‌آموز ارسال شود؟";
                new AppDialog(app).setTitle(prompt).setNegativeButton("انصراف",null).setPositiveButton("ارسال",(dialog,choice) ->
                    app.submit(send,() -> {
                        JSONObject request=json("title",name,"duration_minutes",time,"instructions",notes,
                            "question_file",attachment.payload(app),"online_sheet",sheet);
                        if(group){request.put("student_ids",targets);request.put("batch_id",batch);}
                        return app.api().call("POST",group?"/advisors/group-exams":"/advisors/students/"+id(string(student,"id"))+"/assigned-exams",request);
                    },ignored -> {app.toast("آزمون ارسال شد.");app.onBackPressed();})).show();
            });
        }

        private void groupPicker(LinearLayout form) {
            Button pick=app.action(form,"انتخاب دانش‌آموزان",false,null);
            pick.setEnabled(false);
            app.remote("/advisors/group-exam-students",data -> {
                eligible.addAll(rows(array(data)));
                if(eligible.isEmpty()){app.text(form,"دانش‌آموز تأییدشده‌ای وجود ندارد.",13,MUTED,false);return;}
                pick.setEnabled(true);
                pick.setOnClickListener(v -> {
                    String[] names=new String[eligible.size()];
                    boolean[] checked=new boolean[eligible.size()];
                    for(int i=0;i<names.length;i++) {
                        names[i]=string(eligible.get(i),"full_name");
                        checked[i]=recipients.contains(string(eligible.get(i),"id"));
                    }
                    new AppDialog(app).setTitle("گیرندگان آزمون").setMultiChoiceItems(names,checked,(d,i,on) -> checked[i]=on)
                        .setNegativeButton("انصراف",null).setPositiveButton("تأیید",(d,w) -> {
                            recipients.clear();
                            for(int i=0;i<checked.length;i++)if(checked[i])recipients.add(string(eligible.get(i),"id"));
                            pick.setText(persian(Integer.toString(recipients.size()))+" دانش‌آموز انتخاب شده");
                        }).show();
                });
            });
        }

        private void drawKey() {
            key.removeAllViews();
            int offset=0, remaining=0;
            for(Section section:sections){
                LinearLayout card=app.card(key);
                app.text(card,section.title.isEmpty()?"درس "+persian(Integer.toString(sections.indexOf(section)+1)):section.title,15,PURPLE,true);
                int missing=0;
                for(int answer:section.answers)if(answer==0)missing++;
                app.text(card,persian(section.answers.size()+" سؤال · "+missing+" کلید ثبت‌نشده"),13,MUTED,false);
                int first=offset;
                app.action(card,"عنوان، تعداد سؤال و کلید",false,() -> editSection(section,first));
                if(sections.size()>1)app.action(card,"حذف درس",false,() -> new AppDialog(app).setTitle("این درس حذف شود؟")
                    .setNegativeButton("انصراف",null).setPositiveButton("حذف",(d,w) -> {sections.remove(section);drawKey();}).show());
                offset+=section.answers.size();remaining+=missing;
            }
            if(offset<1000&&sections.size()<50) app.action(key,"+ افزودن درس",false,() -> {sections.add(new Section());drawKey();});
            app.text(key,persian(offset+" سؤال · "+remaining+" کلید باقی‌مانده"),13,MUTED,false);
        }

        private void editSection(Section section,int offset) {
            LinearLayout page=app.column();
            page.setPadding(app.dp(12),0,app.dp(12),0);
            android.widget.ScrollView scroll=new EdgeStretch.Page(app);
            scroll.addView(page);
            EditText title=input(app,page,"عنوان درس",section.title,TEXT,120);
            EditText length=input(app,page,"تعداد سؤال",Integer.toString(section.answers.size()),NUMBER,4);
            List<Integer> working=new ArrayList<>(section.answers);
            int[] current={0};
            LinearLayout questions=app.column();
            Runnable display=new Runnable(){
                @Override public void run(){
                    questions.removeAllViews();
                    int from=current[0]*12,to=Math.min(from+12,working.size());
                    app.text(questions,persian("سؤال "+(offset+from+1)+" تا "+(offset+to)),13,PURPLE,true);
                    for(int i=from;i<to;i++){
                        int index=i;
                        choices(app,questions,offset+i+1,working.get(i),answer -> working.set(index,answer));
                    }
                    if(from>0)app.action(questions,"سؤال‌های قبلی",false,() -> {current[0]--;run();});
                    if(to<working.size())app.action(questions,"سؤال‌های بعدی",false,() -> {current[0]++;run();});
                }
            };
            app.action(page,"اعمال تعداد سؤال",false,() -> {
                int count;
                try{count=Integer.parseInt(latin(value(length)));}catch(NumberFormatException invalid){count=0;}
                int others=0;for(Section item:sections)if(item!=section)others+=item.answers.size();
                if(count<1||count>1000-others){app.toast("تعداد سؤال معتبر نیست.");return;}
                while(working.size()<count)working.add(0);
                while(working.size()>count)working.remove(working.size()-1);
                current[0]=0;display.run();
            });
            page.addView(questions);display.run();
            AlertDialog dialog=new AppDialog(app).setTitle("ویرایش کلید درس").setView(scroll).setNegativeButton("انصراف",null)
                .setPositiveButton("ذخیره درس",null).create();
            dialog.setOnShowListener(v -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(t -> {
                if(value(title).isEmpty()){app.toast("عنوان درس را بنویسید.");return;}
                try {if(Integer.parseInt(latin(value(length)))!=working.size()){app.toast("ابتدا تعداد سؤال را اعمال کنید.");return;}}
                catch(NumberFormatException invalid){app.toast("تعداد سؤال معتبر نیست.");return;}
                section.title=value(title);section.answers=working;dialog.dismiss();drawKey();
            }));
            dialog.show();
        }

        private JSONObject definition() {
            JSONArray data=new JSONArray();
            Set<String> names=new HashSet<>();
            for(Section section:sections){
                if(section.title.isEmpty()||section.answers.contains(0)){app.toast("عنوان درس‌ها و کلید همهٔ سؤال‌ها را وارد کنید.");return null;}
                if(!names.add(section.title)){app.toast("عنوان درس‌ها نباید تکراری باشد.");return null;}
                data.put(json("title",section.title,"correct_answers",new JSONArray(section.answers)));
            }
            return json("sections",data,"negative_marking",negative);
        }
    }

    private static final class Section {
        String title="";
        List<Integer> answers=new ArrayList<>();
        Section(){answers.add(0);}
    }
}
