package ir.mahyaad.nativeapp;

import android.graphics.Paint;
import android.view.Gravity;
import android.view.View;
import android.text.InputFilter;
import android.text.InputType;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.TextView;
import org.json.JSONObject;

import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.id;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class StudyReport {
    static void inline(MainActivity app, LinearLayout block, TextView task, String planRoute,
                       JSONObject activity, JSONObject initial) {
        LinearLayout editor = app.column();
        LinearLayout choices = new LinearLayout(app);
        block.addView(choices);
        block.addView(editor);
        JSONObject[] record = {initial};
        Button yes = app.action(choices, app.studentCopy("✓ انجام شد","✓ انجامش دادم!"), false, null);
        Button no = app.action(choices, app.studentCopy("× انجام نشد","× انجامش ندادم"), false, null);
        for (Button choice : new Button[]{yes,no}) {
            choice.setLayoutParams(new LinearLayout.LayoutParams(0, app.dp(48), 1));
            choice.setTextSize(12);
        }
        String activityId = string(activity, "id");
        String route = planRoute + "/study-reports/activities/" + id(activityId);
        Button[] saving={null};
        MainActivity.Result<String> choose = status -> {
            if(saving[0]!=null && !saving[0].isEnabled()) return;
            strike(task,status);
            yes.setSelected("done".equals(status));
            no.setSelected("not_done".equals(status));
            styleChoice(app,yes,no,status);
            editor.removeAllViews();
            JSONObject values = obj(record[0], "values");
            MainActivity.Job<JSONObject> payload;
            if ("done".equals(status)) {
                StudyDuration duration = new StudyDuration(app, editor, values);
                EditText count = field(app, editor, values, "question_count", "چند سؤال حل کردی؟", NUMBER);
                EditText correct = field(app, editor, values, "correct", app.studentCopy("درست","درست‌ها"), NUMBER);
                EditText wrong = field(app, editor, values, "wrong", app.studentCopy("غلط","غلط‌ها"), NUMBER);
                EditText unanswered = field(app, editor, values, "unanswered", app.studentCopy("حل‌نشده","سؤال‌های بی‌جواب"), NUMBER);
                EditText quality = field(app, editor, values, "quality", app.studentCopy("توضیحات و کیفیت مطالعه","درس خوندن چطور پیش رفت؟"), TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
                payload = () -> {
                    Integer total = integer(count, 0, 10000);
                    Integer right = integer(correct, 0, 10000), incorrect = integer(wrong, 0, 10000), blank = integer(unanswered, 0, 10000);
                    if (zero(right) + zero(incorrect) + zero(blank) > zero(total)) throw new IllegalArgumentException();
                    return json("version", record[0].optInt("version"), "status", status, "actual_minutes", duration.totalMinutes(),
                        "question_count", total, "correct", right, "wrong", incorrect, "unanswered", blank, "quality", value(quality));
                };
            } else {
                EditText reason = field(app, editor, values, "not_done_reason", app.studentCopy("چرا انجامش ندادی؟","چی شد که انجامش ندادی؟"), TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
                payload = () -> json("version", record[0].optInt("version"), "status", status, "not_done_reason", value(reason));
            }
            app.action(editor, app.studentCopy("بستن گزارش","فعلاً گزارش رو ببند"), false, () -> {
                if(saving[0]!=null && !saving[0].isEnabled()) return;
                editor.removeAllViews();
                String saved = string(obj(record[0], "values"), "status");
                styleChoice(app,yes,no,saved);
                yes.setSelected("done".equals(saved));
                no.setSelected("not_done".equals(saved));
                strike(task,saved);
            });
            saving[0]=save(app, editor, route, payload, result -> {
                record[0] = obj(obj(result, "activities"), activityId);
                editor.removeAllViews();
                strike(task,string(obj(record[0],"values"),"status"));
                app.text(editor, app.studentCopy("گزارش ثبت شد","گزارشت ثبت شد؛ حالا می‌تونی ادامه بدی."), 12, 0xff17634c, true);
            });
        };
        yes.setOnClickListener(v -> choose.use("done"));
        no.setOnClickListener(v -> choose.use("not_done"));
        styleChoice(app,yes,no,string(obj(initial,"values"),"status"));
    }

    static void strike(TextView title,String status) {
        int flags=title.getPaintFlags() & ~Paint.STRIKE_THRU_TEXT_FLAG;
        title.setPaintFlags(status.isEmpty() ? flags : flags | Paint.STRIKE_THRU_TEXT_FLAG);
    }

    private static void styleChoice(MainActivity app,Button yes,Button no,String status) {
        yes.setBackground(app.shape("done".equals(status) ? 0xffc7ebd8 : WHITE, 10));
        no.setBackground(app.shape("not_done".equals(status) ? 0xfff9dbe1 : WHITE, 10));
        yes.setTextColor(0xff17634c);
        no.setTextColor(0xffa02e48);
    }

    static void show(MainActivity app, JSONObject plan, String planRoute, String day, JSONObject activity, JSONObject record) {
        String title = activity == null ? app.studentCopy("گزارش روز","گزارش امروز من") : app.studentCopy("گزارش بازه","گزارش این بازه");
        app.layout(title, activity == null ? string(plan, "title") : string(activity, "title"), null);
        LinearLayout form = app.card(app.body());
        JSONObject values = obj(record, "values");
        if (app.advisor()) {
            if (values.length() == 0) app.text(form, "گزارشی ثبت نشده است.", 16, MUTED, false);
            else {
                String status = string(values, "status");
                if (!status.isEmpty()) app.text(form, status.equals("done") ? "انجام شد" : "انجام نشد", 16, INK, true);
                app.showFields(form, values, "actual_minutes", "دقایق مطالعه", "question_count", "تعداد سؤال",
                    "correct", app.studentCopy("درست","درست‌ها"), "wrong", app.studentCopy("غلط","غلط‌ها"), "unanswered", "نزده", "quality", "کیفیت مطالعه",
                    "not_done_reason", app.studentCopy("دلیل انجام‌نشدن","چی شد که انجامش ندادی؟"), "focus", "تمرکز", "distractions", "عوامل حواس‌پرتی",
                    "energy", "انرژی", "sleep_hours", "ساعت خواب", "stress", "استرس", "stress_source", "علت استرس");
            }
            return;
        }
        String route = planRoute + "/study-reports/" + (activity == null ? "days/" + id(day) : "activities/" + id(string(activity, "id")));
        if (activity == null) {
            EditText focus = field(app, form, values, "focus", app.studentCopy("🎯 تمرکز (۱ تا ۵)","🎯 حواست چقدر جمع بود؟ (۱ تا ۵)"), NUMBER);
            EditText distraction = field(app, form, values, "distractions", app.studentCopy("💭 عوامل حواس‌پرتی","💭 چی حواست رو پرت کرد؟"), TEXT);
            EditText energy = field(app, form, values, "energy", app.studentCopy("⚡ انرژی (۱ تا ۵)","⚡ امروز چقدر انرژی داشتی؟ (۱ تا ۵)"), NUMBER);
            EditText sleep = field(app, form, values, "sleep_hours", app.studentCopy("🌙 مدت خواب به ساعت","🌙 چند ساعت خوابیدی؟"), NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
            EditText stress = field(app, form, values, "stress", app.studentCopy("🍃 استرس (۱ تا ۵)","🍃 چقدر دلشوره داشتی؟ (۱ تا ۵)"), NUMBER);
            EditText source = field(app, form, values, "stress_source", app.studentCopy("🌦️ علت استرس","🌦️ چی باعث شد دلشوره بگیری؟"), TEXT);
            save(app, form, route, () -> json("version", record.optInt("version"), "focus", integer(focus, 1, 5),
                "distractions", value(distraction), "energy", integer(energy, 1, 5), "sleep_hours", decimal(sleep),
                "stress", integer(stress, 1, 5), "stress_source", value(source)));
            return;
        }
        RadioGroup state = new RadioGroup(app);
        RadioButton done = new RadioButton(app), missed = new RadioButton(app); done.setTypeface(app.font()); missed.setTypeface(app.font());
        done.setId(android.view.View.generateViewId());
        missed.setId(android.view.View.generateViewId());
        done.setText(app.studentCopy("انجام دادم","انجامش دادم!"));
        missed.setText(app.studentCopy("انجام ندادم","انجامش ندادم"));
        state.addView(done);
        state.addView(missed);
        form.addView(state);
        LinearLayout completed = app.column(), skipped = app.column();
        form.addView(completed);
        form.addView(skipped);
        StudyDuration duration = new StudyDuration(app, completed, values);
        EditText count = field(app, completed, values, "question_count", "تعداد سؤال", NUMBER);
        EditText correct = field(app, completed, values, "correct", app.studentCopy("درست","درست‌ها"), NUMBER);
        EditText wrong = field(app, completed, values, "wrong", app.studentCopy("غلط","غلط‌ها"), NUMBER);
        EditText unanswered = field(app, completed, values, "unanswered", "نزده", NUMBER);
        EditText quality = field(app, completed, values, "quality", "کیفیت مطالعه", TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        EditText reason = field(app, skipped, values, "not_done_reason", app.studentCopy("دلیل انجام‌نشدن","چی شد که انجامش ندادی؟"), TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        RadioGroup.OnCheckedChangeListener toggle = (group, selected) -> {
            completed.setVisibility(selected == done.getId() ? LinearLayout.VISIBLE : LinearLayout.GONE);
            skipped.setVisibility(selected == missed.getId() ? LinearLayout.VISIBLE : LinearLayout.GONE);
        };
        state.setOnCheckedChangeListener(toggle);
        String saved = string(values, "status");
        if ("done".equals(saved)) state.check(done.getId());
        else if ("not_done".equals(saved)) state.check(missed.getId());
        else toggle.onCheckedChanged(state, -1);
        save(app, form, route, () -> {
            int version = record.optInt("version");
            int selected = state.getCheckedRadioButtonId();
            if (selected == missed.getId()) return json("version", version, "status", "not_done", "not_done_reason", value(reason));
            if (selected != done.getId()) throw new IllegalArgumentException();
            Integer total = integer(count, 0, 10000);
            Integer right = integer(correct, 0, 10000), incorrect = integer(wrong, 0, 10000), blank = integer(unanswered, 0, 10000);
            int attempted = zero(right) + zero(incorrect) + zero(blank);
            if (attempted > zero(total)) throw new IllegalArgumentException();
            return json("version", version, "status", "done", "actual_minutes", duration.totalMinutes(),
                "question_count", total, "correct", right, "wrong", incorrect, "unanswered", blank, "quality", value(quality));
        });
    }

    private static final class StudyDuration {
        final EditText hours, minutes;

        StudyDuration(MainActivity app, LinearLayout form, JSONObject values) {
            int total = values.optInt("actual_minutes", -1);
            app.text(form, "زمان مطالعه‌ت چقدر بود؟", 15, INK, true);
            LinearLayout row = new LinearLayout(app);
            row.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
            row.setGravity(Gravity.BOTTOM);
            form.addView(row);
            LinearLayout hourColumn = app.column(), minuteColumn = app.column();
            row.addView(hourColumn, new LinearLayout.LayoutParams(0, -2, 1));
            TextView colon = app.text(row, ":", 22, INK, true);
            colon.setGravity(Gravity.CENTER);
            LinearLayout.LayoutParams divider = new LinearLayout.LayoutParams(app.dp(28), app.dp(48));
            divider.bottomMargin = app.dp(8);
            colon.setLayoutParams(divider);
            row.addView(minuteColumn, new LinearLayout.LayoutParams(0, -2, 1));
            hours = app.field(hourColumn, "ساعت", total < 0 ? "" : String.valueOf(total / 60), NUMBER);
            minutes = app.field(minuteColumn, "دقیقه", total < 0 ? "" : String.valueOf(total % 60), NUMBER);
            for (EditText field : new EditText[]{hours, minutes}) {
                field.setGravity(Gravity.CENTER);
                field.setHint("۰۰");
                field.setFilters(new InputFilter[]{new InputFilter.LengthFilter(2)});
            }
        }

        Integer totalMinutes() {
            Integer h = integer(hours, 0, 24), m = integer(minutes, 0, 59);
            if (h == null && m == null) return null;
            int total = (h == null ? 0 : h * 60) + (m == null ? 0 : m);
            if (total > 1440) throw new IllegalArgumentException();
            return total;
        }
    }

    private static EditText field(MainActivity app, LinearLayout form, JSONObject values, String key, String title, int mask) {
        return app.field(form, title, mask == NUMBER ? latin(string(values, key)) : string(values, key), mask);
    }

    private static void save(MainActivity app, LinearLayout form, String route, MainActivity.Job<JSONObject> payload) {
        save(app, form, route, payload, result -> app.onBackPressed());
    }

    private static Button save(MainActivity app, LinearLayout form, String route, MainActivity.Job<JSONObject> payload,
                             MainActivity.Result<JSONObject> saved) {
        Button save = app.action(form, app.studentCopy("ثبت گزارش","ثبت گزارش"), true, null);
        save.setOnClickListener(v -> {
            JSONObject data;
            try { data = payload.run(); }
            catch (Exception invalid) {
                app.toast(app.studentCopy("وضعیت و مقادیر گزارش را بررسی کنید.","یه نگاه به گزینه‌ها و عددهای گزارشت بنداز."));
                return;
            }
            app.submit(save, () -> object(app.api().call("PUT", route, data)), result -> {
                app.toast(app.studentCopy("گزارش ثبت شد.","گزارشت ثبت شد؛ یک قدم جلوتر رفتی."));
                saved.use(result);
            });
        });
        return save;
    }

    private static Integer integer(EditText input, int min, int max) {
        String value = latin(value(input));
        if (value.isEmpty()) return null;
        int number = Integer.parseInt(value);
        if (number < min || number > max) throw new IllegalArgumentException();
        return number;
    }

    private static Double decimal(EditText input) {
        String value = latin(value(input));
        if (value.isEmpty()) return null;
        double number = Double.parseDouble(value);
        if (!Double.isFinite(number) || number < 0 || number > 24) throw new IllegalArgumentException();
        return number;
    }

    private static int zero(Integer value) { return value == null ? 0 : value; }
}
