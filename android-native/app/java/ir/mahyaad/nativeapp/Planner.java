package ir.mahyaad.nativeapp;

import android.app.AlertDialog;
import android.app.TimePickerDialog;
import android.icu.util.Calendar;
import android.icu.util.TimeZone;
import android.icu.util.ULocale;
import android.text.InputType;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.UUID;

import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.id;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class Planner {
    private static final String[] WEEKDAYS = {"", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه"};
    private final MainActivity app;
    private final String student;
    private String activeId, title, week, mission, start, end, mode;
    private JSONObject startDate;
    private final List<JSONObject> items;
    private int count;
    private List<JSONObject> clipboard;
    private boolean copyingDay;
    private boolean publishedPlan;
    private int scrollPosition;
    private EditText titleInput, weekInput, missionInput;
    private JSONArray topicCache, bookCache, exams;
    private String number = "", suggested = "";
    private EditText numberInput;
    private final java.util.Map<String,LinearLayout> examSlots = new java.util.HashMap<>();

    static void start(MainActivity app, JSONObject student) {
        String person = string(student, "id");
        app.layout("برنامه‌ساز", string(student, "full_name"), null);
        app.load(() -> app.api().readPrivate("planner:" + person), saved -> {
            JSONObject state = new JSONObject();
            if (saved != null) {
                try { state = new JSONObject(saved); } catch (Exception ignored) {}
            }
            Planner planner = new Planner(app, person, string(state, "activeId"), state);
            app.replacePage(planner::render);
        });
    }

    static void resume(MainActivity app, JSONObject plan) {
        JSONObject state = obj(plan, "draft_state");
        if (state.length() == 0) state = archivedState(plan);
        Planner planner = new Planner(app, string(plan, "student_id"), string(plan, "id"), state);
        app.replacePage(planner::render);
    }

    private Planner(MainActivity app, String student, String activeId, JSONObject state) {
        this.app = app;
        this.student = student;
        this.activeId = activeId;
        title = state.optString("title", "برنامه مطالعاتی");
        week = state.optString("week", "");
        mission = state.optString("mission", "");
        start = state.optString("rangeStart", "08:00");
        end = state.optString("rangeEnd", "24:00");
        mode = state.optString("mode", "timed");
        publishedPlan = state.optBoolean("publishedPlan");
        number = string(state,"manualNumber");
        count = Math.max(1, Math.min(14, state.optInt("dayCount", 7)));
        startDate = obj(state, "startDate");
        if (startDate.length() == 0) startDate = date(calendar());
        items = rows(array(state.opt("items")));
    }

    private void importSchool(){
        if(!timed()){app.toast("نوع برنامه را زمانی انتخاب کنید");return;}
        app.load(()->app.api().call("GET","/advisors/students/"+student+"/report",null),report->{
            JSONObject profile=obj((JSONObject)report,"profile"),schedule=obj(profile,"school_schedule"),extras=obj(profile,"extra_classes");
            List<JSONObject> added=new ArrayList<>();
            for(int d=0;d<count;d++){
                String name=WEEKDAYS[offset(d).get(Calendar.DAY_OF_WEEK)];JSONObject detail=SchoolEditor.details(extras,name);
                JSONArray lessons=array(schedule.opt(name)),ranges=new JSONArray();List<String> names=new ArrayList<>();
                for(int l=0;l<lessons.length();l++)if(!lessons.optString(l).trim().isEmpty())names.add(lessons.optString(l));
                if(!names.isEmpty())ranges.put(json("title","مدرسه\n"+String.join("، ",names)+"\n"+extras.optString(name).replace("\n"," "),"start",detail.optString("start"),"end",detail.optString("end")));
                JSONArray classes=array(detail.opt("classes"));for(int c=0;c<classes.length();c++)if(!classes.optJSONObject(c).optString("title").trim().isEmpty())ranges.put(classes.optJSONObject(c));
                for(int r=0;r<ranges.length();r++){
                    JSONObject range=ranges.optJSONObject(r);String a=range.optString("start"),b=range.optString("end");
                    try{SchoolEditor.validate(a,b);}catch(Exception e){app.toast("ساعت مدرسه و کلاس را اصلاح کنید");return;}
                    List<JSONObject> all=new ArrayList<>(items);all.addAll(added);
                    for(JSONObject item:all)if(dayIndex(item)==d&&a.compareTo(item.optString("end"))<0&&b.compareTo(item.optString("start"))>0){app.toast("بازه‌های مدرسه با برنامه هم‌پوشانی دارند");return;}
                    added.add(json("id",UUID.randomUUID().toString(),"dayId","day-"+d,"start",a,"end",b,"title",range.optString("title")));
                }
            }
            for(JSONObject block:added){if(block.optString("start").compareTo(start)<0)start=block.optString("start");if(block.optString("end").compareTo(end)>0)end=block.optString("end");}items.addAll(added);refresh();app.toast("بازه‌ها اضافه شدند");
        });
    }
    private void render() {
        app.layout("برنامه‌ساز", publishedPlan ? "ویرایش برنامه منتشرشده" : activeId.isEmpty() ? "برنامه جدید" : "ویرایش پیش‌نویس", null);
        LinearLayout form = app.card(app.body());
        titleInput = app.field(form, "عنوان برنامه", title, TEXT);
        weekInput = app.field(form, "بازه هفته", weekLabel(), TEXT);
        weekInput.setEnabled(false);
        numberInput = app.field(form, "شماره برنامه", number.isEmpty()?suggested:number, NUMBER);
        if (!publishedPlan && suggested.isEmpty() && number.isEmpty()) {
            app.load(() -> object(app.api().call("GET","/advisors/students/"+id(student)+"/next-plan-number",null)), result -> {
                suggested=string(result,"number");
                if(value(numberInput).isEmpty()) numberInput.setText(suggested);
            });
        }
        missionInput = app.field(form, "مأموریت برنامه", mission, TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        app.action(form, "تاریخ شروع  ·  " + persian(formatted(startDate)), false, this::datePicker);
        app.action(form, "تعداد روزها  ·  " + persian(Integer.toString(count)), false, () -> {
            String[] options = new String[14];
            for (int i = 0; i < options.length; ++i) options[i] = persian((i + 1) + " روز");
            choose("تعداد روزهای برنامه", options, index -> {
                int next = index + 1;
                boolean losesBlocks = items.stream().anyMatch(item -> dayIndex(item) >= next);
                Runnable change = () -> {
                    items.removeIf(item -> dayIndex(item) >= next);
                    count = next;
                    refresh();
                };
                if (losesBlocks) confirm("بازه‌های روزهای حذف‌شده پاک شوند؟", change); else change.run();
            });
        });
        app.action(form, "نوع برنامه  ·  " + (timed() ? "زمانی" : "حجمی"), false, () ->
            choose("نوع برنامه", new String[]{"زمانی", "حجمی"}, index -> {
                String next = index == 0 ? "timed" : "volume";
                if (next.equals(mode)) return;
                mode = next;
                refresh();
            }));
        if (timed()) {
            app.action(form, "شروع کل روز  ·  " + persian(start), false, () -> clock(start, value -> { start = value; refresh(); }));
            app.action(form, "پایان کل روز  ·  " + persian(end), false, () -> endClock(end, value -> { end = value; refresh(); }));
        }

        app.action(form, "✦ طراحی برنامه با هوش مصنوعی", false, () -> {
            sync();
            app.open(this::ai);
        });
        app.action(form,"ویرایش برنامه مدرسه",false,()->app.open(()->SchoolEditor.advisor(app,student)));
        app.action(form,"وارد کردن مدرسه و کلاس تقویتی",false,this::importSchool);
        Button previous = app.action(form, "کپی برنامه هفته قبل", false, null);
        previous.setOnClickListener(v -> copyPrevious(previous));
        examSlots.clear();
        for (int i = 0; i < count; ++i) renderDay(i);
        if (exams == null) app.load(() -> array(app.api().call("GET",SchoolExams.path(student),null)), data -> {
            exams=data;
            showExams();
        });
        else showExams();
        Button local = app.action(app.body(), "ذخیره روی گوشی", false, null);
        local.setOnClickListener(v -> {
            sync();
            JSONObject snapshot = state();
            app.submit(local, () -> { app.api().writePrivate(localKey(), snapshot.toString()); return null; },
                ignored -> app.toast("پیش‌نویس روی این گوشی ذخیره شد."));
        });
        if (!publishedPlan) {
            Button save = app.action(app.body(), "ذخیره در حساب مهیاد", false, null);
            save.setOnClickListener(v -> submit(save, false));
        }
        Button publish = app.action(app.body(), publishedPlan ? "ذخیره و ارسال ویرایش" : "انتشار برای دانش‌آموز", true, null);
        publish.setOnClickListener(v -> confirm(publishedPlan ? "ویرایش برای دانش‌آموز ارسال شود؟" : "برنامه برای دانش‌آموز منتشر شود؟", () -> submit(publish, true)));
        app.scrollTo(scrollPosition);
    }

    private void showExams() {
        for (JSONObject exam : rows(exams)) {
            LinearLayout slot=examSlots.get(string(exam,"exam_date"));
            if(slot!=null) app.text(slot,"امتحان "+string(exam,"subject"),14,PURPLE,true);
        }
    }

    private void renderDay(int day) {
        LinearLayout schedule = app.card(app.body());
        LinearLayout header = new LinearLayout(app);
        header.setGravity(android.view.Gravity.CENTER_VERTICAL);
        schedule.addView(header);
        app.text(header, dayLabel(day), 15, PURPLE, true)
            .setLayoutParams(new LinearLayout.LayoutParams(0, -2, 1));
        Button add = app.action(header, "+ افزودن بازه", true, () -> add(day));
        add.setLayoutParams(new LinearLayout.LayoutParams(app.dp(107), app.dp(45)));
        add.setTextSize(11);
        add.setPadding(0,0,0,0);
        List<JSONObject> blocks = dayItems(day);
        tools(schedule, new String[]{"کپی روز", "جای‌گذاری"}, () -> {
            if (blocks.isEmpty()) { app.toast("بازه‌ای برای کپی وجود ندارد."); return; }
            clipboard = blocks;
            copyingDay = true;
            app.toast("روز کپی شد. «جای‌گذاری» را در روز مقصد بزنید.");
        }, () -> paste(day));
        LinearLayout examsForDay=app.column();
        schedule.addView(examsForDay);
        examSlots.put(formatted(date(offset(day))), examsForDay);
        for (JSONObject item : blocks) {
            LinearLayout block = app.card(schedule);
            decorate(app, block, item);
            String range = timed() ? string(item, "start") + " تا " + string(item, "end") : item.optInt("duration", 60) + " دقیقه";
            app.text(block, persian(range), 13, taskInk(item), true);
            app.text(block, string(item, "title"), 15, taskInk(item), true);
            tools(block, new String[]{"ویرایش", "مبحث", "کتاب"},
                () -> openEditor(item), () -> quickTopics(item), () -> quickBook(item));
            tools(block, new String[]{"رنگ", "کپی", "حذف"}, () -> BlockColorPicker.show(app,item,color -> applyBlock(item,"color",color)),
                () -> {
                    clipboard = java.util.Collections.singletonList(item);
                    copyingDay = false;
                    app.toast("بازه کپی شد. «جای‌گذاری» را در روز مقصد بزنید.");
                }, () -> confirm("این بازه حذف شود؟", () -> {
                    items.remove(item);
                    refresh();
                }));
        }
    }

    private void tools(LinearLayout parent, String[] labels, Runnable... actions) {
        LinearLayout row = new LinearLayout(app);
        parent.addView(row);
        for (int i = 0; i < labels.length; i++) {
            Button tool = app.action(row, labels[i], false, actions[i]);
            LinearLayout.LayoutParams size = new LinearLayout.LayoutParams(0, app.dp(45), 1);
            size.setMargins(app.dp(2), app.dp(3), app.dp(2), app.dp(3));
            tool.setLayoutParams(size);
            tool.setPadding(0, 0, 0, 0);
            tool.setTextSize(11);
        }
    }

    private void openEditor(JSONObject item) {
        sync();
        scrollPosition = app.scrollPosition();
        app.open(() -> edit(item));
    }

    private void add(int day) {
        int first = minutes(start), last = minutes(end);
        if (timed()) {
            int next = first;
            for (JSONObject item : dayItems(day)) {
                if (minutes(string(item, "start")) > next) break;
                next = Math.max(next, minutes(string(item, "end")));
            }
            first = next;
            for (JSONObject item : dayItems(day)) {
                int begin = minutes(string(item, "start"));
                if (begin >= first) last = Math.min(last, begin);
            }
            if (first >= last) { app.toast("در محدودهٔ روز جایی برای بازهٔ جدید نیست."); return; }
        }
        openEditor(json("id", UUID.randomUUID().toString(), "dayId", "day-" + day, "start", time(first),
            "end", time(Math.min(last, first + 60)), "duration", 60, "calendar_topic_ids", new JSONArray()));
    }

    private List<JSONObject> dayItems(int day) {
        List<JSONObject> blocks = new ArrayList<>();
        for (JSONObject item : items) if (dayIndex(item) == day) blocks.add(item);
        if (timed()) blocks.sort(Comparator.comparing(item -> string(item, "start")));
        return blocks;
    }

    private String dayLabel(int day) {
        Calendar value = offset(day);
        return WEEKDAYS[value.get(Calendar.DAY_OF_WEEK)] + "  " + persian(formatted(date(value)));
    }

    private void paste(int day) {
        if (clipboard == null) { app.toast("ابتدا یک روز یا بازه را کپی کنید."); return; }
        List<JSONObject> copies = new ArrayList<>();
        for (JSONObject item : clipboard) copies.add(toDraft(item, day));
        if (!copyingDay && timed()) {
            JSONObject item = copies.get(0);
            try { validateTime(item, new String[]{string(item, "start"), string(item, "end")}); }
            catch (IllegalArgumentException collision) { app.toast("بازه با برنامهٔ روز مقصد هم‌پوشانی دارد."); return; }
        }
        Runnable apply = () -> {
            if (copyingDay) items.removeIf(item -> dayIndex(item) == day);
            items.addAll(copies);
            refresh();
        };
        if (copyingDay && !dayItems(day).isEmpty()) confirm("بازه‌های روز مقصد جایگزین شوند؟", apply); else apply.run();
    }

    private void copyPrevious(Button trigger) {
        sync();
        app.submit(trigger, () -> {
            for (JSONObject plan : rows(array(app.api().call("GET", "/plans", null)))) {
                if (student.equals(string(plan, "student_id")) && "published".equals(string(plan, "status"))) return plan;
            }
            return new JSONObject();
        }, plan -> {
            if (plan.length() == 0) { app.toast("برنامهٔ منتشرشده‌ای برای کپی وجود ندارد."); return; }
            Runnable apply = () -> {
                activeId = "";
                publishedPlan = false;
                title = string(plan, "title");
                mission = string(plan, "weekly_mission");
                mode = plan.optString("plan_mode", "timed");
                start = plan.optString("day_start_time", "08:00");
                end = plan.optString("day_end_time", "24:00");
                week = "";
                List<JSONObject> sourceDays = rows(array(plan.opt("days")));
                count = sourceDays.isEmpty() ? 7 : Math.min(14, sourceDays.size());
                items.clear();
                for (JSONObject activity : rows(array(plan.opt("activities")))) {
                    for (int i = 0; i < sourceDays.size(); i++) {
                        JSONObject sourceDay = sourceDays.get(i);
                        if (!sourceDay.optString("key", string(sourceDay,"label")).equals(string(activity,"day"))) continue;
                        int target = i;
                        int base = (i / 7) * 7;
                        if (base + 7 <= count) for (int d = base; d < base + 7; d++) {
                            if (WEEKDAYS[offset(d).get(Calendar.DAY_OF_WEEK)].equals(string(sourceDay,"label"))) { target = d; break; }
                        }
                        if (target < count) items.add(toDraft(activity,target));
                        break;
                    }
                }
                render();
            };
            if (items.isEmpty()) apply.run(); else confirm("بازه‌های فعلی با برنامه قبلی جایگزین شوند؟", apply);
        });
    }

    private static JSONObject toDraft(JSONObject item, int day) {
        return toDraft(item,day,UUID.randomUUID().toString());
    }

    private static JSONObject toDraft(JSONObject item, int day, String activityId) {
        String first = item.optString("start", string(item,"start_time"));
        String last = item.optString("end", string(item,"end_time"));
        return json("id", activityId, "dayId", "day-" + day,
            "title", string(item,"title"), "subject", string(item,"subject"), "color", string(item,"color"),
            "start", first, "end", last, "duration", item.optInt("duration",item.optInt("planned_minutes",minutes(last)-minutes(first))),
            "calendar_topic_ids", array(item.opt("calendar_topic_ids")), "book_topic_id", string(item,"book_topic_id"),
            "book_question_count", item.optInt("book_question_count"));
    }

    private static JSONObject archivedState(JSONObject plan) {
        List<JSONObject> days = rows(array(plan.opt("days")));
        JSONArray blocks = new JSONArray();
        JSONObject firstDay = new JSONObject();
        if (!days.isEmpty()) {
            String[] parts = latin(string(days.get(0),"date")).split("/");
            try {
                if (parts.length == 3) firstDay = json("year",Integer.parseInt(parts[0]),"month",Integer.parseInt(parts[1]),"day",Integer.parseInt(parts[2]));
            } catch (NumberFormatException ignored) { /* Legacy undated plan uses today's date. */ }
        }
        for (JSONObject activity : rows(array(plan.opt("activities")))) {
            for (int i=0; i<days.size(); i++) {
                JSONObject day = days.get(i);
                if (day.optString("key",string(day,"label")).equals(string(activity,"day"))) {
                    blocks.put(toDraft(activity,i,string(activity,"id")));
                    break;
                }
            }
        }
        return json("title", string(plan,"title"), "week", string(plan,"week_label"), "mission", string(plan,"weekly_mission"),
            "mode",plan.optString("plan_mode","timed"),"startDate",firstDay,"rangeStart",plan.optString("day_start_time","08:00"),
            "rangeEnd",plan.optString("day_end_time","24:00"),"dayCount",days.isEmpty()?7:days.size(),"items",blocks,
            "manualNumber",string(plan,"publication_number"),"publishedPlan","published".equals(string(plan,"status")));
    }

    static JSONObject draftPreview(MainActivity app, JSONObject plan) {
        JSONObject state = obj(plan,"draft_state");
        if (state.length()==0) return plan;
        Planner editor = new Planner(app,string(plan,"student_id"),string(plan,"id"),state);
        JSONArray days = new JSONArray(), blocks = new JSONArray();
        for (int i=0; i<editor.count; i++) {
            Calendar current = editor.offset(i);
            days.put(json("key","day-"+i,"label",WEEKDAYS[current.get(Calendar.DAY_OF_WEEK)],
                "date",formatted(date(current))));
            for (JSONObject item : editor.dayItems(i)) {
                blocks.put(json("day","day-"+i,"title",string(item,"title"),"subject",string(item,"subject"),
                    "color",string(item,"color"),"start_time",string(item,"start"),"end_time",string(item,"end"),
                    "planned_minutes",item.optInt("duration")));
            }
        }
        return json("id", string(plan,"id"),"title",editor.title,"weekly_mission",editor.mission,
            "status","draft","plan_mode",editor.mode,"days",days,"activities",blocks,
            "week_label",editor.week,"day_start_time",editor.start,"day_end_time",editor.end);
    }

    private void ai() {
        app.layout("طراحی برنامه با هوش مصنوعی", dayLabel(0), null);
        LinearLayout form = app.card(app.body());
        app.text(form, "اولویت درس‌ها، زمان‌های استراحت یا محدودیت‌های دانش‌آموز را بنویسید.", 14, MUTED, false);
        if (count != 7) app.text(form, "هوش مصنوعی سایت هفت روز طراحی می‌کند. بازه‌ها تا روز هفتم وارد برنامه می‌شوند.", 13, MUTED, false);
        EditText hints = app.field(form, "توضیحات مشاور (اختیاری)", "", TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        hints.setMinLines(4);
        hints.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(1500)});
        Button generate = app.action(form, "ساخت پیش‌نویس", true, null);
        LinearLayout preview = app.card(app.body());
        preview.setVisibility(LinearLayout.GONE);
        generate.setOnClickListener(v -> {
            JSONObject request = json("start_date", formatted(startDate), "day_start_time", timed() ? start : "08:00",
                "day_end_time", timed() ? end : "24:00", "instructions", value(hints));
            app.submit(generate, () -> object(app.api().call("POST", "/ai/students/" + id(student) + "/plan-draft", request)), result -> {
                preview.setVisibility(LinearLayout.VISIBLE);
                preview.removeAllViews();
                app.text(preview, string(result,"title"), 18, PURPLE,true);
                app.showFields(preview,result,"weekly_mission","مأموریت","rationale","دلیل انتخاب بازه‌ها");
                JSONArray cautions = array(result.opt("cautions"));
                for (int i = 0; i < cautions.length(); i++) app.text(preview, cautions.optString(i), 13, MUTED, false);
                List<JSONObject> generated = new ArrayList<>();
                for (JSONObject activity : rows(array(result.opt("activities")))) {
                    for (int i=0; i<Math.min(7,count); i++) {
                        if (!WEEKDAYS[offset(i).get(Calendar.DAY_OF_WEEK)].equals(string(activity,"day"))) continue;
                        JSONObject block = toDraft(activity,i);
                        generated.add(block);
                        app.text(preview, dayLabel(i) + "  ·  " + string(block,"title"), 13, INK, false);
                        break;
                    }
                }
                if (generated.isEmpty()) { app.toast("بازه‌ای برای روزهای انتخاب‌شده پیشنهاد نشد."); return; }
                app.action(preview,"اعمال در برنامه",true,() -> {
                    Runnable apply = () -> {
                        title = string(result,"title");
                        mission = string(result,"weekly_mission");
                        items.removeIf(item -> dayIndex(item) < 7);
                        items.addAll(generated);
                        app.onBackPressed();
                    };
                    if (items.stream().anyMatch(item -> dayIndex(item) < 7)) confirm("بازه‌های هفت روز اول جایگزین شوند؟",apply);
                    else apply.run();
                });
            });
        });
    }

    private void edit(JSONObject item) {
        app.layout("ویرایش بازه", WEEKDAYS[offset(dayIndex(item)).get(Calendar.DAY_OF_WEEK)], null);
        LinearLayout form = app.card(app.body());
        EditText subject = app.field(form, "درس", string(item, "subject"), TEXT);
        EditText description = app.field(form, "توضیحات بازه", string(item, "title"), TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        description.setMinLines(3);
        description.setMaxLines(3);
        description.setFilters(new android.text.InputFilter[]{(source, from, to, dest, first, last) ->
            (dest.subSequence(0, first).toString() + source.subSequence(from, to) + dest.subSequence(last, dest.length()))
                .split("\\n",-1).length > 3 ? dest.subSequence(first,last) : null});
        EditText duration = timed() ? null : app.field(form, "مدت به دقیقه", Integer.toString(item.optInt("duration", 60)), NUMBER);
        String[] bounds = {string(item, "start"), string(item, "end")};
        if (timed()) {
            Button from = app.action(form, "شروع  ·  " + persian(bounds[0]), false, null);
            from.setOnClickListener(v -> clock(bounds[0], value -> { bounds[0] = value; from.setText("شروع  ·  " + persian(value)); }));
            Button to = app.action(form, "پایان  ·  " + persian(bounds[1]), false, null);
            to.setOnClickListener(v -> endClock(bounds[1], value -> { bounds[1] = value; to.setText("پایان  ·  " + persian(value)); }));
        }
        JSONArray[] selected = {array(item.opt("calendar_topic_ids"))};
        String[] bookId = {string(item, "book_topic_id")};
        Button topicButton = app.action(form, topicLabel(selected[0]), false, null);
        topicButton.setOnClickListener(v -> topics(selected[0], (ids, lesson, choices) -> {
            selected[0]=ids;
            topicButton.setText(topicLabel(ids));
            if(value(subject).isEmpty()) subject.setText(lesson);
            if(value(description).isEmpty()) description.setText(choices);
        }));
        Button bookButton = app.action(form, bookId[0].isEmpty() ? "انتخاب کتاب و مبحث کتاب" : "تغییر کتاب انتخاب‌شده", false, null);
        EditText questions = app.field(form, "تعداد سؤال از کتاب", item.optInt("book_question_count") == 0 ? "" :
            Integer.toString(item.optInt("book_question_count")), NUMBER);
        questions.setEnabled(!bookId[0].isEmpty());
        bookButton.setOnClickListener(v -> books((key,title) -> setBook(bookButton,bookId,questions,key,title)));
        String[] color = {string(item,"color")};
        Button colorButton = app.action(form, "رنگ بازه", false, null);
        colorButton.setOnClickListener(v -> BlockColorPicker.show(app,
            json("title",value(description),"subject",value(subject),"color",color[0]), selectedColor -> {
                color[0]=selectedColor;
                colorButton.setText(selectedColor.isEmpty() ? "رنگ بازه" : "رنگ بازه ✓");
            }));
        app.action(form, "ثبت بازه", true, () -> {
            String task = value(description);
            if (task.isEmpty() || task.split("\\n", -1).length > 3) {
                app.toast("توضیحات بازه را در یک تا سه خط بنویسید.");
                return;
            }
            int amount, length;
            try {
                amount = bookId[0].isEmpty() ? 0 : Integer.parseInt(latin(value(questions)));
                if (!bookId[0].isEmpty() && (amount < 1 || amount > 10000)) throw new IllegalArgumentException();
                length = timed() ? minutes(bounds[1]) - minutes(bounds[0]) : Integer.parseInt(latin(value(duration)));
                if (length < 1 || length > 1440) throw new IllegalArgumentException();
                if (timed()) validateTime(item, bounds);
            } catch (IllegalArgumentException invalid) {
                app.toast("مدت، ساعت و تعداد سؤال را بررسی کنید. بازه‌ها نباید هم‌پوشانی داشته باشند.");
                return;
            }
            JSONObject change = json("id", string(item, "id"), "dayId", string(item, "dayId"), "start", bounds[0],
                "end", bounds[1], "duration", length, "title", task, "subject", SubjectPalette.name(task,value(subject)), "color", color[0],
                "calendar_topic_ids", selected[0], "book_topic_id", bookId[0], "book_question_count", amount);
            int index = items.indexOf(item);
            if (index >= 0) items.set(index, change); else items.add(change);
            app.onBackPressed();
        });
        if (items.contains(item)) app.action(form, "حذف بازه", false, () -> confirm("این بازه حذف شود؟", () -> {
            items.remove(item);
            app.onBackPressed();
        }));
    }

    static int taskInk(JSONObject block) { return SubjectPalette.ink(block); }
    static void decorate(MainActivity app, LinearLayout view, JSONObject block) { SubjectPalette.decorate(app,view,block); }

    private interface TopicChoice { void use(JSONArray ids,String lesson,String labels); }
    private interface BookChoice { void use(String key,String title); }

    private void quickTopics(JSONObject item) {
        topics(array(item.opt("calendar_topic_ids")), (ids,lesson,labels) ->
            applyBlock(item,"calendar_topic_ids",ids));
    }

    private void quickBook(JSONObject item) {
        books((key,title) -> {
            if(key.isEmpty()) {
                applyBlock(item,"book_topic_id","","book_question_count",0);
                return;
            }
            LinearLayout form=app.column();
            int previous=key.equals(string(item,"book_topic_id")) ? item.optInt("book_question_count") : 0;
            EditText amount=app.field(form,"تعداد سؤال از کتاب",previous>0 ? Integer.toString(previous) : "",NUMBER);
            android.app.AlertDialog dialog=new AppDialog(app).setTitle(title).setView(form)
                .setNegativeButton("انصراف",null).setPositiveButton("ثبت",null).create();
            dialog.setOnShowListener(v -> dialog.getButton(android.app.AlertDialog.BUTTON_POSITIVE).setOnClickListener(button -> {
                int count;
                try { count=Integer.parseInt(latin(value(amount))); }
                catch(NumberFormatException invalid) { count=0; }
                if(count<1 || count>10000) { amount.setError("تعداد سؤال را از ۱ تا ۱۰۰۰۰ وارد کنید."); return; }
                dialog.dismiss();
                applyBlock(item,"book_topic_id",key,"book_question_count",count);
            }));
            dialog.show();
        });
    }

    private void applyBlock(JSONObject item,Object... changes) {
        int index=items.indexOf(item);
        if(index<0) return;
        JSONObject updated;
        try { updated=new JSONObject(item.toString()); }
        catch(org.json.JSONException impossible) { throw new IllegalStateException(impossible); }
        JSONObject fields=json(changes);
        for(java.util.Iterator<String> names=fields.keys(); names.hasNext();) {
            String name=names.next();
            try { updated.put(name,fields.get(name)); }
            catch(org.json.JSONException impossible) { throw new IllegalStateException(impossible); }
        }
        items.set(index,updated);
        refresh();
    }

    private void topics(JSONArray selected, TopicChoice apply) {
        MainActivity.Result<JSONArray> picker = data -> {
            if (data.length() == 0) { app.toast("مبحثی برای این دانش‌آموز ثبت نشده است."); return; }
            List<JSONObject> all = rows(data);
            List<String> grades = new ArrayList<>();
            for (JSONObject item : all) {
                String grade = string(item, "grade");
                if (!grades.contains(grade)) grades.add(grade);
            }
            choose("پایه تحصیلی", grades.toArray(new String[0]), grade -> {
                List<String> subjects = new ArrayList<>();
                for (JSONObject item : all) {
                    String lesson = string(item, "subject");
                    if (grades.get(grade).equals(string(item, "grade")) && !subjects.contains(lesson)) subjects.add(lesson);
                }
                choose("درس", subjects.toArray(new String[0]), lesson -> {
                    List<JSONObject> matches = new ArrayList<>();
                    for (JSONObject item : all) {
                        if (grades.get(grade).equals(string(item, "grade")) && subjects.get(lesson).equals(string(item, "subject")))
                            matches.add(item);
                    }
                    pickTopics(matches, selected, subjects.get(lesson), apply);
                });
            });
        };
        if (topicCache != null) picker.use(topicCache);
        else app.load(() -> array(app.api().call("GET", "/students/" + id(student) + "/planner-topics", null)), data -> {
            topicCache = data;
            picker.use(data);
        });
    }

    private void pickTopics(List<JSONObject> matches, JSONArray selected, String lesson, TopicChoice apply) {
        List<String> picked = new ArrayList<>();
        for (int i = 0; i < selected.length(); i++) picked.add(selected.optString(i));
        boolean[] checked = new boolean[matches.size()];
        String[] labels = new String[matches.size()];
        for (int i = 0; i < matches.size(); i++) {
            JSONObject item = matches.get(i);
            checked[i] = picked.contains(string(item, "id"));
            labels[i] = item.optString("path", string(item, "title"));
        }
        new AppDialog(app).setTitle("مبحث‌های " + lesson).setMultiChoiceItems(labels, checked, (dialog, index, enabled) -> checked[index] = enabled)
            .setNegativeButton("انصراف", null).setPositiveButton("اعمال", (dialog, ignored) -> {
                List<String> labelsPicked = new ArrayList<>();
                for (int i = 0; i < matches.size(); ++i) {
                    String key = string(matches.get(i), "id");
                    picked.remove(key);
                    if (checked[i]) { picked.add(key); labelsPicked.add(string(matches.get(i), "title")); }
                }
                apply.use(new JSONArray(picked),lesson,String.join("، ",labelsPicked));
            }).show();
    }

    private void books(BookChoice apply) {
        MainActivity.Result<JSONArray> picker = data -> {
            List<JSONObject> books = new ArrayList<>();
            List<String> labels = new ArrayList<>();
            labels.add("بدون کتاب");
            for (JSONObject item : rows(data)) {
                if (!item.optBoolean("active", true) || array(item.opt("topics")).length() == 0) continue;
                books.add(item);
                labels.add(string(item, "title"));
            }
            choose("کتاب", labels.toArray(new String[0]), index -> {
                if (index == 0) { apply.use("", "انتخاب کتاب و مبحث کتاب"); return; }
                JSONObject book = books.get(index - 1);
                List<JSONObject> topics = rows(array(book.opt("topics")));
                String[] choices = new String[topics.size()];
                for (int i = 0; i < choices.length; i++) {
                    JSONObject topic = topics.get(i);
                    choices[i] = string(topic, "title") + "  ·  " + persian(topic.optInt("available") + " سؤال باقی‌مانده");
                }
                choose(string(book, "title"), choices, topic -> apply.use(
                    string(topics.get(topic), "id"), string(book, "title") + "  ·  " + string(topics.get(topic), "title")));
            });
        };
        if (bookCache != null) picker.use(bookCache);
        else app.load(() -> array(app.api().call("GET", "/advisors/students/" + id(student) + "/books", null)), data -> {
            bookCache = data;
            picker.use(data);
        });
    }

    private static void setBook(Button button, String[] selection, EditText questions, String key, String title) {
        if (!key.equals(selection[0])) questions.setText("");
        selection[0] = key;
        button.setText(title);
        questions.setEnabled(!key.isEmpty());
    }

    private void submit(Button trigger, boolean publish) {
        sync();
        JSONObject payload;
        try {
            payload = publish ? published() : null;
        } catch (IllegalArgumentException invalid) {
            app.toast("عنوان برنامه، محدوده روز و ساعت بازه‌ها را بررسی کنید.");
            return;
        }
        JSONObject state = state();
        final String requested=number;
        if(publish && !requested.isEmpty()){
            try{
                int n=Integer.parseInt(requested);
                if(n<1)throw new NumberFormatException();
                if(publishedPlan) payload.put("publication_number",n);
            }catch(Exception invalid){app.toast("شماره برنامه باید عدد مثبت باشد.");return;}
        }
        JSONObject draft = json("student_id", student, "title", title.isEmpty() ? "برنامه مطالعاتی" : title,
            "week_label", weekLabel(), "plan_mode", mode, "draft_state", state);
        String existing = activeId;
        boolean alreadyPublished = publishedPlan;
        app.submit(trigger, () -> {
            String target = existing;
            if (target.isEmpty()) {
                JSONObject created = object(app.api().call("POST", "/plan-drafts", draft));
                target = string(created, "id");
                if (target.isEmpty()) throw new IllegalStateException("Draft ID missing");
            } else if (!publish) {
                app.api().call("PUT", "/plan-drafts/" + id(target), draft);
            }
            try {
                if (publish) {
                    app.api().call("PUT", "/plans/" + id(target), payload);
                    if (!alreadyPublished) app.api().call("POST", "/plans/" + id(target) + "/publish" + (requested.isEmpty()?"":"?publication_number="+requested), null);
                }
                return json("id", target, "error", "");
            } catch (Exception error) {
                return json("id", target, "error", error instanceof MahyaadApi.ApiError ? error.getMessage() :
                    "وضعیت انتشار را در فهرست برنامه‌ها بررسی کنید.");
            }
        }, result -> {
            activeId = string(result, "id");
            String error = string(result, "error");
            if (!error.isEmpty()) { app.toast(error); return; }
            if (publish) {
                app.load(() -> {
                    app.api().writePrivate(localKey(), "{}");
                    return null;
                }, ignored -> {});
                app.toast(alreadyPublished ? "ویرایش برنامه ارسال شد." : "برنامه منتشر شد.");
                app.onBackPressed();
            } else {
                app.toast("پیش‌نویس در حساب مهیاد ذخیره شد.");
            }
        });
    }

    private JSONObject state() {
        return json("title", title, "week", week, "mission", mission, "mode", mode, "startDate", startDate,
            "rangeStart", start, "rangeEnd", end, "dayCount", count, "items", new JSONArray(items), "activeId", activeId,
            "publishedPlan", publishedPlan, "manualNumber", number);
    }

    private JSONObject published() {
        if (title.length() < 2 || items.isEmpty() || timed() && minutes(start) >= minutes(end)) throw new IllegalArgumentException();
        JSONArray days = new JSONArray(), activities = new JSONArray();
        List<String> keys = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            Calendar day = offset(i);
            String label = WEEKDAYS[day.get(Calendar.DAY_OF_WEEK)];
            String date = persian(formatted(date(day)));
            String key = "day-" + i;
            keys.add(i < 7 ? label : key);
            days.put(i < 7 ? json("label", label, "date", date) : json("label", label, "date", date, "key", key));
        }
        int[] durationByDay = new int[count];
        for (JSONObject item : items) {
            int day = dayIndex(item);
            if (day < 0 || day >= count) throw new IllegalArgumentException();
            String first = string(item, "start"), last = string(item, "end");
            int duration = item.optInt("duration", 60);
            if (timed()) {
                validateTime(item, new String[]{first, last});
                duration = minutes(last) - minutes(first);
            } else {
                first = time(durationByDay[day]);
                durationByDay[day] += duration;
                if (duration < 1 || durationByDay[day] > 1440) throw new IllegalArgumentException();
                last = time(durationByDay[day]);
            }
            activities.put(json("id", string(item, "id"), "day", keys.get(day), "subject", string(item, "subject"),
                "title", string(item, "title"), "start_time", first, "end_time", last, "planned_minutes", duration,
                "color", string(item, "color"), "book_topic_id", string(item, "book_topic_id"),
                "book_question_count", item.optInt("book_question_count"), "calendar_topic_ids", array(item.opt("calendar_topic_ids"))));
        }
        return json("student_id", student, "title", title, "week_label", weekLabel(), "plan_mode", mode, "days", days,
            "activities", activities, "day_start_time", start, "day_end_time", end, "weekly_mission", mission);
    }

    private String localKey() { return "planner:" + student; }
    private String weekLabel() { return formatted(startDate) + " تا " + formatted(date(offset(count - 1))); }
    private boolean timed() { return "timed".equals(mode); }

    private void sync() {
        title = value(titleInput);
        week = weekLabel();
        String entered = latin(value(numberInput));
        number = entered.equals(suggested) ? "" : entered;
        mission = value(missionInput);
    }

    private void refresh() { sync(); scrollPosition = app.scrollPosition(); render(); }

    private void datePicker() {
        chooseDate(app, startDate, "تاریخ شروع شمسی", next -> {startDate=next; refresh();});
    }

    static void chooseDate(MainActivity app, JSONObject startDate, String title, MainActivity.Result<JSONObject> selected) {
        LinearLayout form = app.column();
        form.setPadding(app.dp(16), 0, app.dp(16), 0);
        EditText year = app.field(form, "سال شمسی", string(startDate, "year"), NUMBER);
        EditText month = app.field(form, "ماه", string(startDate, "month"), NUMBER);
        EditText day = app.field(form, "روز", string(startDate, "day"), NUMBER);
        AlertDialog dialog = new AppDialog(app).setTitle(title).setView(form)
            .setNegativeButton("انصراف", null).setPositiveButton("اعمال", null).create();
        dialog.setOnShowListener(ignored -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            try {
                Calendar date = calendar();
                date.clear();
                date.setLenient(false);
                int y = Integer.parseInt(latin(value(year))), m = Integer.parseInt(latin(value(month))), d = Integer.parseInt(latin(value(day)));
                if (y < 1300 || y > 1500) throw new IllegalArgumentException();
                date.set(y, m - 1, d, 12, 0, 0);
                date.getTimeInMillis();
                dialog.dismiss();
                selected.use(date(date));
            } catch (IllegalArgumentException invalid) { app.toast("تاریخ شمسی را بررسی کنید."); }
        }));
        dialog.show();
    }

    private void clock(String current, MainActivity.Result<String> callback) {
        int time = minutes(current);
        TimePickerDialog clock = new TimePickerDialog(app, (picker, h, m) -> callback.use(time(h * 60 + m)), time / 60 % 24, time % 60, true);
        clock.show();
        AppDialog.applyFont(clock.getWindow().getDecorView(), app.font());
    }

    private void endClock(String current, MainActivity.Result<String> callback) {
        choose("زمان پایان", new String[]{"انتخاب ساعت", "پایان روز (۲۴:۰۰)"}, index -> {
            if (index == 1) callback.use("24:00"); else clock(current, callback);
        });
    }

    private void choose(String title, String[] choices, MainActivity.Result<Integer> callback) {
        new AppDialog(app).setTitle(title).setItems(choices, (dialog, index) -> callback.use(index))
            .setNegativeButton("انصراف", null).show();
    }

    private void confirm(String prompt, Runnable confirm) {
        new AppDialog(app).setMessage(prompt).setNegativeButton("انصراف", null)
            .setPositiveButton("تأیید", (dialog, ignored) -> confirm.run()).show();
    }

    private void validateTime(JSONObject item, String[] bounds) {
        int first = minutes(bounds[0]), last = minutes(bounds[1]);
        if (first < minutes(start) || last > minutes(end) || first >= last) throw new IllegalArgumentException();
        for (JSONObject other : items) {
            if (other == item || dayIndex(other) != dayIndex(item)) continue;
            if (first < minutes(string(other, "end")) && last > minutes(string(other, "start"))) throw new IllegalArgumentException();
        }
    }

    private Calendar offset(int days) {
        Calendar calendar = calendar();
        calendar.clear();
        calendar.set(startDate.optInt("year"), startDate.optInt("month") - 1, startDate.optInt("day"), 12, 0, 0);
        calendar.add(Calendar.DAY_OF_MONTH, days);
        return calendar;
    }

    static Calendar calendar() {
        return Calendar.getInstance(TimeZone.getTimeZone("Asia/Tehran"), new ULocale("fa_IR@calendar=persian"));
    }

    static JSONObject date(Calendar calendar) {
        return json("year", calendar.get(Calendar.YEAR), "month", calendar.get(Calendar.MONTH) + 1, "day", calendar.get(Calendar.DAY_OF_MONTH));
    }

    static String formatted(JSONObject date) {
        return String.format(Locale.US, "%04d/%02d/%02d", date.optInt("year"), date.optInt("month"), date.optInt("day"));
    }

    private static int dayIndex(JSONObject item) {
        try { return Integer.parseInt(string(item, "dayId").substring(4)); }
        catch (RuntimeException invalid) { return -1; }
    }

    private static int minutes(String time) {
        if (!time.matches("(?:[01][0-9]|2[0-3]):[0-5][0-9]|24:00")) throw new IllegalArgumentException();
        return Integer.parseInt(time.substring(0, 2)) * 60 + Integer.parseInt(time.substring(3));
    }

    private static String time(int minutes) { return String.format(Locale.US, "%02d:%02d", minutes / 60, minutes % 60); }
    private static String topicLabel(JSONArray selection) {
        return selection.length() == 0 ? "انتخاب مبحث درسی" : persian(selection.length() + " مبحث انتخاب‌شده");
    }
}
