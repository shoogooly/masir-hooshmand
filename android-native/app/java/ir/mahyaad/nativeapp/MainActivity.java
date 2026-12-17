package ir.mahyaad.nativeapp;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.IOException;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Comparator;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import static ir.mahyaad.nativeapp.MahyaadApi.id;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

public final class MainActivity extends Activity {
    static final int PAPER = 0xffedf8fd, INK = 0xff203d53, MUTED = 0xff46657a;
    static final int PURPLE = 0xff336791, SOFT = 0xffdeeffb, WHITE = Color.WHITE;
    static final int TEXT = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES;
    static final int NUMBER = InputType.TYPE_CLASS_NUMBER;
    private final ExecutorService queue = Executors.newSingleThreadExecutor();
    private final Deque<Runnable> back = new ArrayDeque<>();
    private MahyaadApi api;
    private JSONObject user;
    private LinearLayout root, body, bar;
    private ScrollView scroll;
    private LinearLayout heading;
    private Runnable current;
    private int screen;
    private boolean customLoading;
    private Button chatTab, planTab;
    private android.widget.ImageButton bell;
    private final Runnable unreadPulse=new Runnable() {
        public void run() {
            if(!resumed || !android.animation.ValueAnimator.areAnimatorsEnabled()) return;
            boolean bellVisible=moveUnread(bell,alerts.optInt("unread_notifications"),true);
            boolean chatVisible=moveUnread(chatTab,alerts.optInt("unread_messages"),false);
            boolean planVisible=moveUnread(planTab,alerts.optInt("unseen_plans"),false);
            if(bellVisible || chatVisible || planVisible) alertHandler.postDelayed(this,4500);
        }
    };
    private java.util.Set<String> unreadBellIds=java.util.Collections.emptySet();
    private JSONObject alerts=new JSONObject();
    private final android.os.Handler alertHandler=new android.os.Handler(android.os.Looper.getMainLooper());
    private boolean refreshingAlerts, alertPermissionAsked, resumed;
    private final Runnable alertTick=new Runnable() {
        public void run() {
            refreshAlerts();
            alertHandler.postDelayed(this,15000);
        }
    };
    private Result<android.net.Uri> documentResult;
    private int documentScreen;
    private Typeface iranSans = Typeface.DEFAULT;

    Typeface font() { return iranSans; }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        try { iranSans = Typeface.createFromAsset(getAssets(), "IRANSans.ttf"); }
        catch (RuntimeException missingFont) { iranSans = Typeface.DEFAULT; }
        api = MahyaadApi.shared(this);
        if (api.hasSession()) restore(); else welcome();
    }

    @Override protected void onResume() {
        super.onResume();
        resumed=true;
        alertHandler.post(alertTick);
        restartUnreadMotion();
    }

    @Override protected void onPause() {
        resumed=false;
        alertHandler.removeCallbacks(alertTick);
        stopUnreadMotion();
        super.onPause();
    }

    @Override protected void onNewIntent(android.content.Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if(user!=null) openPhoneAlert();
    }

    @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] results) {
        super.onRequestPermissionsResult(code,permissions,results);
        if(code==4026) refreshAlerts();
    }

    @Override protected void onDestroy() {
        queue.shutdown();
        super.onDestroy();
    }

    @Override public void onBackPressed() {
        if (!back.isEmpty()) show(back.pop());
        else super.onBackPressed();
    }

    private void show(Runnable page) {
        current = page;
        page.run();
    }

    void replacePage(Runnable page) {
        show(page);
    }

    void open(Runnable page) {
        if (current != null) back.push(current);
        show(page);
    }

    void tab(Runnable page) {
        back.clear();
        show(page);
    }

    private void restore() {
        tab(() -> {
            layout("مهیاد", "", null);
            LinearLayout splash = card(body);
            splash.setGravity(Gravity.CENTER_HORIZONTAL);
            splash.addView(new StudyMark(this, false, true), new LinearLayout.LayoutParams(dp(188), dp(150)));
            text(splash, "مهیاد داره برنامه‌ات رو آماده می‌کنه…", 19, PURPLE, true).setGravity(Gravity.CENTER);
            customLoading = true;
            load(api::restore, result -> {
                if (!"student".equals(string(result, "role")) && !"advisor".equals(string(result, "role"))) {
                    load(() -> { api.logout(); return null; }, ignored -> welcome());
                    return;
                }
                user = result;
                tab(this::home);
            }, error -> {
                if (signedOut(error)) welcome();
                else {
                    body.removeView(splash);
                    text(body, message(error), 15, MUTED, false);
                    action(body, studentCopy("تلاش دوباره","یه بار دیگه"), true, this::restore);
                    action(body, "خروج از نشست ذخیره‌شده", false, this::confirmLogout);
                }
            });
        });
    }

    private void welcome() {
        user = null;
        alerts=new JSONObject();
        unreadBellIds=java.util.Collections.emptySet();
        PhoneAlerts.clear(this);
        tab(() -> {
            layout("مهیاد", "همراه برنامه‌ریزی و مطالعه", null);
            LinearLayout intro = card(body);
            text(intro, "به مهیاد خوش آمدید", 24, INK, true);
            text(intro, "برای ادامه، نوع حساب خود را انتخاب کنید.", 15, MUTED, false);
            action(intro, "ورود مشاور", true, () -> open(() -> login("advisor")));
            action(intro, "ورود دانش‌آموز", false, () -> open(() -> login("student")));
            body.addView(new View(this),new LinearLayout.LayoutParams(1,0,1));
            action(body,"ثبت‌نام دانش‌آموز و مشاور",false,() -> openWebsite("/register"));
        });
    }

    private void openWebsite(String path) {
        android.net.Uri address=android.net.Uri.parse(MahyaadApi.SITE+path);
        try {
            startActivity(new android.content.Intent(android.content.Intent.ACTION_VIEW,address)
                .addCategory(android.content.Intent.CATEGORY_BROWSABLE));
        } catch(android.content.ActivityNotFoundException unavailable) {
            toast("مرورگری برای باز کردن سایت مهیاد در دسترس نیست.");
        }
    }

    private void login(String role) {
        boolean studentLogin="student".equals(role);
        layout(studentLogin ? "ورود به دنیای مهیاد" : "ورود مشاور",
            studentLogin ? "برنامه‌ات آماده‌ست. بریم سراغش!" : "حساب مهیاد", null);
        LinearLayout form = card(body);
        EditText phone = field(form, "شماره موبایل", "", InputType.TYPE_CLASS_PHONE);
        EditText password = field(form, "رمز عبور", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        phone.setAutofillHints(View.AUTOFILL_HINT_PHONE);
        password.setAutofillHints(View.AUTOFILL_HINT_PASSWORD);
        Button enter = action(form, studentLogin ? "ورود به حساب" : "ورود به حساب", true, null);
        enter.setOnClickListener(v -> {
            String number = latin(value(phone));
            if (!number.matches("09[0-9]{9}") || password.length() == 0) {
                toast(studentLogin ? "یه بار شماره و رمزت رو نگاه کن تا در باز شه." : "شماره موبایل و رمز عبور را بررسی کنید.");
                return;
            }
            String secret = password.getText().toString();
            submit(enter, () -> api.login(role, number, secret), result -> {
                user = result;
                password.setText("");
                tab(this::home);
            });
        });
        action(form,"فراموشی رمز عبور",false,() -> {
            String number=value(phone);
            open(() -> PasswordRecovery.show(this,number));
        });
    }

    private void home() {
        String accountStatus=string(user,"status");
        if(!accountStatus.isEmpty() && !"active".equals(accountStatus)) {
            registrationStatus();
            return;
        }
        if(!advisor() && user.optBoolean("subscription_expired")) {
            expiredSubscription();
            return;
        }
        boolean advisor = advisor();
        layout(studentCopy("صفحه اصلی","خانهٔ من"), string(user, "full_name"), "home");
        PhoneAlerts.schedule(this);
        if(resumed && Build.VERSION.SDK_INT>=33 && !alertPermissionAsked &&
            checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED) {
            alertPermissionAsked=true;
            requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},4026);
        }
        refreshAlerts();
        if(getIntent().hasExtra(PhoneAlerts.OPEN_ALERT)) alertHandler.post(this::openPhoneAlert);
        if (user.optBoolean("offline")) empty(studentCopy("نشست ذخیره‌شده باز شد. دریافت اطلاعات تازه به اینترنت نیاز دارد.","اطلاعات ذخیره‌شده باز شد. برای دیدن تازه‌ها اینترنت رو وصل کن."));
        if (advisor) advisorHero(); else {
            studentHero();
            subscriptionDays();
        }
        LinearLayout shortcuts = card(body);
        if (advisor) {
            shortcut(shortcuts, "people", "دانش‌آموزان و برنامه‌ساز", true, () -> tab(this::students));
            shortcut(shortcuts, "people", "معرفی دانش‌آموز", false, () -> open(this::referStudent));
            shortcut(shortcuts, "mail", "درخواست‌های انتخاب", false, () -> open(() -> listing("درخواست‌های انتخاب", "/advisors/assignment-requests")));
            shortcut(shortcuts, "spark", "پیشنهادات هوش مصنوعی", false, () -> open(() -> listing("پیشنهادات هوش مصنوعی", "/insights")));
            shortcut(shortcuts, "article", "مقالات من", false, () -> open(() -> listing("مقالات من", "/articles/mine")));
            shortcut(shortcuts, "article", "آزمون گروهی", false, () -> open(() -> ExamForms.create(this,null)));
        } else {
            shortcut(shortcuts, "plan", studentCopy("برنامه من و گزارش کار","برنامه و گزارش کارم"), true, () -> tab(() -> plans(null,false)));
            shortcut(shortcuts, "plan", "رقابت", false, () -> open(() -> Competition.show(this)));
            shortcut(shortcuts, "plan", "برنامه امتحانات", false, () -> open(() -> SchoolExams.show(this, string(user,"id"))));
            shortcut(shortcuts, "article", "آزمون‌ها", false, () -> open(() -> Exams.show(this, null)));
            shortcut(shortcuts, "plan", studentCopy("نتایج آزمون‌ها","نتیجه آزمون‌هام"), false, () -> open(() -> listing(studentCopy("نتایج آزمون‌ها","نتیجه آزمون‌هام"), "/results")));
            shortcut(shortcuts, "spark", studentCopy("گفتگو با هوش مصنوعی","گپ با هوش مصنوعی مهیاد (مهیار)"), false, () -> open(this::aiChat));
            shortcut(shortcuts, "article", "دفتر کارنامه‌های آزمون‌های آزمایشی", false, () -> open(() -> StudentTools.external(this)));
            shortcut(shortcuts, "plan", "تقویم آموزشی", false, () -> open(() -> StudentTools.calendar(this)));
            shortcut(shortcuts, "article", "قفسهٔ کتاب‌هام", false, () -> open(() -> StudentTools.books(this)));
            shortcut(shortcuts, "account", "اشتراک و پرداخت‌ها", false, () -> open(() -> StudentTools.subscription(this)));
        }
        if (!advisor) remote("/students/dashboard", data -> {
            JSONObject results = object(data);
            JSONObject stats = obj(results, "stats");
            if (stats.length() == 0) stats = results;
            LinearLayout summary = card(body);
            text(summary, studentCopy("خلاصه عملکرد","روند پیشرفتم"), 17, INK, true);
            showFields(summary, stats,
                "progress", "پیشرفت", "weekly_progress", "پیشرفت هفتگی", "study_minutes", "دقایق مطالعه",
                "today_activity_count", "فعالیت امروز", "students_count", "تعداد دانش‌آموزان",
                "active_students", "دانش‌آموزان فعال");
            if (summary.getChildCount() == 1) body.removeView(summary);
        });
    }

    private void registrationStatus() {
        layout("وضعیت ثبت‌نام",userName(),null);
        LinearLayout form=card(body);
        text(form,"برای تکمیل پرونده یا بررسی مرحلهٔ ثبت‌نام، با همین شماره وارد سایت مهیاد شو.",15,INK,false);
        action(form,"ادامهٔ ثبت‌نام در سایت",true,() -> openWebsite("/app"));
        Button check=action(form,"بررسی وضعیت ثبت‌نام",false,null);
        check.setOnClickListener(v -> submit(check,api::restore,result -> {
            user=result;
            tab(this::home);
        }));
        action(form,"خروج از حساب",false,this::confirmLogout);
    }

    private void subscriptionDays() {
        LinearLayout summary=card(body);
        TextView remaining=text(summary,"روزهای باقی‌ماندهٔ اشتراک",15,PURPLE,true);
        load(() -> object(api.call("GET","/students/subscription-overview",null)), data -> {
            int days=obj(data,"current").optInt("remaining_days",-1);
            remaining.setText(days>=0 ? persian(Integer.toString(days))+" روز تا پایان اشتراکت باقی مانده"
                : "روزهای باقی‌ماندهٔ اشتراک در دسترس نیست");
        }, ignored -> remaining.setText("روزهای باقی‌ماندهٔ اشتراک در دسترس نیست"));
    }

    private void expiredSubscription() {
        layout("اشتراک شما تمام شده","",null);
        LinearLayout panel=card(body);
        text(panel,"برای ادامه، اشتراکت را در سایت مهیاد تمدید کن.",15,INK,false);
        action(panel,"تمدید اشتراک",true,() -> openWebsite("/app/renewal"));
        Button check=action(panel,"بررسی وضعیت پس از تمدید",false,null);
        check.setOnClickListener(v -> submit(check,api::restore,result -> {
            user=result;
            tab(this::home);
        }));
        action(panel,"خروج از حساب",false,this::confirmLogout);
    }

    private void referStudent() {
        layout("معرفی دانش‌آموز","",null);
        LinearLayout form=card(body);
        text(form,"شمارهٔ موبایل دانش‌آموز را ثبت کنید. او با همین شماره در سایت یا اپ ثبت‌نام می‌کند و تعرفهٔ دانش‌آموز معرفی‌شده برایش اعمال می‌شود.",15,INK,false);
        EditText phone=field(form,"شماره موبایل دانش‌آموز","",InputType.TYPE_CLASS_PHONE);
        phone.setTextDirection(View.TEXT_DIRECTION_LTR);
        TextView result=text(form,"",14,0xff176957,false);
        result.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        Button submitReferral=action(form,"ثبت معرفی",true,null);
        submitReferral.setOnClickListener(v -> {
            String number=latin(value(phone));
            if(!number.matches("09[0-9]{9}")) {
                phone.setError("شماره موبایل را با ۰۹ و ۱۱ رقم وارد کنید.");
                return;
            }
            result.setText("");
            submit(submitReferral,() -> object(api.call("POST","/advisors/referrals",json("phone",number))), response -> {
                phone.setText("");
                result.setText(string(response,"message"));
            });
        });
    }

    private LinearLayout dashboardHero(String title,String subtitle) {
        LinearLayout panel = card(body);
        panel.setBackground(new GradientDrawable(GradientDrawable.Orientation.TL_BR,
            new int[]{0xffd0edff, 0xffe6f7ff, 0xffeeeaff}));
        ((GradientDrawable)panel.getBackground()).setCornerRadius(dp(24));
        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER_VERTICAL);
        panel.addView(row);
        LinearLayout words = column();
        row.addView(words, new LinearLayout.LayoutParams(0,-2,1));
        text(words,title,24,INK,true);
        text(words,subtitle,14,MUTED,false);
        row.addView(new StudyMark(this,false), new LinearLayout.LayoutParams(dp(96), dp(83)));
        return panel;
    }

    private void advisorHero() {
        LinearLayout panel=dashboardHero("میز کار مشاور","وضعیت دانش‌آموزان در یک نگاه");
        LinearLayout first=new LinearLayout(this), second=new LinearLayout(this);
        panel.addView(first);
        panel.addView(second);
        TextView students=metric(first,"دانش‌آموزان",0xffe6fff6);
        TextView active=metric(first,"برنامه‌های فعال",0xffffefd9);
        TextView reports=metric(second,"گزارش دیروز",0xffe1f3fc);
        TextView insights=metric(second,"تحلیل‌های آماده",0xffeeeaff);
        load(() -> object(api.call("GET","/advisors/dashboard",null)), data -> {
            List<JSONObject> roster=rows(array(data.opt("students")));
            int activeCount=0, reportCount=0;
            for(JSONObject student:roster) {
                if(student.optInt("plan_days_remaining",0)>0) activeCount++;
                if(student.optBoolean("yesterday_report_submitted")) reportCount++;
            }
            students.setText(persian(Integer.toString(roster.size())));
            active.setText(persian(Integer.toString(activeCount)));
            reports.setText(persian(reportCount+" از "+roster.size()));
            insights.setText(persian(Integer.toString(data.optInt("pending_insights"))));
        }, error -> {
            if(signedOut(error)) { welcome(); return; }
            for(TextView amount:new TextView[]{students,active,reports,insights}) amount.setText("در دسترس نیست");
            action(panel,"دریافت دوبارهٔ آمار",false,() -> tab(this::home));
        });
    }

    private void studentHero() {
        LinearLayout panel=dashboardHero("مسیر مطالعهٔ من","هر جلسه‌ای که جلو می‌ری، به هدفت نزدیک‌تر می‌شی.");
        LinearLayout metrics = new LinearLayout(this);
        panel.addView(metrics);
        TextView time = metric(metrics,studentCopy("زمان مطالعه","زمان مطالعه‌ام"),0xffe6fff6);
        TextView tests = metric(metrics,studentCopy("سؤال حل‌شده","سؤال‌های حل‌شده"),0xffffefd9);
        load(() -> {
            JSONArray plans = (JSONArray)api.call("GET","/plans",null);
            long minutes = 0, questions = 0;
            for (JSONObject plan : rows(plans)) {
                if (!userId().equals(string(plan,"student_id")) || !"published".equals(string(plan,"status"))) continue;
                for (JSONObject activity : rows(plan.getJSONArray("activities"))) {
                    minutes += Math.max(0,activity.optInt("actual_minutes"));
                    questions += Math.max(0,activity.optInt("test_count"));
                }
            }
            return new long[]{minutes,questions};
        }, totals -> {
            time.setText(persian((totals[0]/60) + " ساعت و " + (totals[0]%60) + " دقیقه"));
            tests.setText(persian(Long.toString(totals[1])) + " سؤال");
        }, error -> {
            if (signedOut(error)) { welcome(); return; }
            time.setText("در دسترس نیست"); tests.setText("در دسترس نیست");
            action(panel,"دریافت دوبارهٔ آمار",false,() -> tab(this::home));
        });
    }

    private TextView metric(LinearLayout row,String label,int color) {
        LinearLayout chip = column();
        chip.setPadding(dp(9),dp(4),dp(9),dp(4));
        chip.setBackground(shape(color,16));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0,-2,1);
        lp.setMargins(dp(2),dp(4),dp(2),0);
        row.addView(chip,lp);
        text(chip,label,13,MUTED,false);
        return text(chip,"…",18,INK,true);
    }

    private void students() {
        layout("صف دانش‌آموزان", "برنامه‌ریزی و پیگیری", "work");
        String person = id(string(user, "id"));
        String cacheKey = "advisor-queue:" + person;
        load(() -> {
            try {
                JSONArray response = array(object(api.call("GET", "/advisors/dashboard", null)).opt("students"));
                JSONArray minimal = new JSONArray();
                for (JSONObject entry : rows(response))
                    minimal.put(json("id", string(entry, "id"), "full_name", string(entry, "full_name"),
                        "plan_days_remaining", entry.opt("plan_days_remaining"), "progress", entry.optInt("progress"),
                        "yesterday_report_submitted", entry.optBoolean("yesterday_report_submitted")));
                api.writePrivate(cacheKey, minimal.toString());
                return json("students", minimal, "offline", false);
            } catch (IOException unavailable) {
                String cached = api.readPrivate(cacheKey);
                if (cached == null) throw unavailable;
                return json("students", new JSONArray(cached), "offline", true);
            }
        }, data -> {
            if (data.optBoolean("offline")) empty("آخرین صف ذخیره‌شده");
            List<JSONObject> students = rows(array(data.opt("students")));
            students.sort(Comparator.comparingInt(entry -> entry.optInt("plan_days_remaining", Integer.MAX_VALUE)));
            if (students.isEmpty()) empty("دانش‌آموزی در فهرست شما وجود ندارد.");
            EditText search = field(body, "جست‌وجوی نام دانش‌آموز", "", TEXT);
            List<View> cards = new ArrayList<>();
            for (JSONObject entry : students) cards.add(queueRow(entry));
            search.addTextChangedListener(new android.text.TextWatcher() {
                public void beforeTextChanged(CharSequence s,int start,int count,int after) {}
                public void onTextChanged(CharSequence s,int start,int before,int count) {}
                public void afterTextChanged(android.text.Editable s) {
                    String query = searchName(s.toString());
                    for (int i=0;i<students.size();i++)
                        cards.get(i).setVisibility(searchName(string(students.get(i),"full_name")).contains(query) ? View.VISIBLE : View.GONE);
                }
            });
        }, this::pageError);
    }

    private static String searchName(String value) {
        return value.replace('ي','ی').replace('ك','ک').replace("‌","").replace(" ","").toLowerCase(java.util.Locale.ROOT);
    }

    private View queueRow(JSONObject entry) {
        LinearLayout row = card(body);
        LinearLayout top = new LinearLayout(this);
        top.setGravity(Gravity.CENTER_VERTICAL);
        row.addView(top);
        TextView name = text(top, string(entry, "full_name"), 16, PURPLE, true);
        name.setLayoutParams(new LinearLayout.LayoutParams(0, dp(46), 1));
        name.setOnClickListener(v -> open(() -> student(entry)));
        Button message = button("", false);
        message.setContentDescription("پیام به " + string(entry, "full_name"));
        message.setCompoundDrawables(null, NativeDesign.icon("mail", PURPLE, dp(21)), null, null);
        message.setPadding(0, dp(11), 0, 0);
        top.addView(message, new LinearLayout.LayoutParams(dp(46), dp(44)));
        message.setOnClickListener(v -> open(() -> chat(entry)));
        int progress = Math.max(0, Math.min(100, entry.optInt("progress")));
        String days = string(entry, "plan_days_remaining");
        text(row, (days.isEmpty() ? "بدون برنامه" : persian(days) + " روز باقی‌مانده") +
            "   ·   " + persian(Integer.toString(progress)) + "٪ پیشرفت", 13, MUTED, false);
        ProgressBar track = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        track.setMax(100);
        track.setProgress(progress);
        track.setProgressTintList(ColorStateList.valueOf(PURPLE));
        row.addView(track, new LinearLayout.LayoutParams(-1, dp(9)));
        boolean reported = entry.optBoolean("yesterday_report_submitted");
        text(row, reported ? "✓ گزارش دیروز ثبت شده" : "○ گزارش دیروز ثبت نشده", 12,
            reported ? 0xff17634c : MUTED, false);
        return row;
    }

    private void student(JSONObject student) {
        String person = id(string(student, "id"));
        layout(string(student, "full_name"), "پرونده دانش‌آموز", "work");
        action(body, "نوشتن برنامه جدید", true, () -> open(() -> Planner.start(this, student)));
        action(body, "برنامه‌های ارسال‌شده", false, () -> open(() -> plans(student,false)));
        action(body, "پیش‌نویس برنامه‌ها", false, () -> open(() -> plans(student,true)));
        action(body, "گزارش کار", false, () -> open(() -> ReportArchive.open(this, student)));
        action(body, "برنامه امتحانات", false, () -> open(() -> SchoolExams.show(this, person)));
        action(body, "آزمون‌های دانش‌آموز", false, () -> open(() -> Exams.show(this, student)));
        action(body, "گفتگو", false, () -> open(() -> chat(student)));
        remote("/advisors/students/" + person + "/report", data -> {
            JSONObject report = object(data);
            JSONObject profile = obj(report, "profile");
            LinearLayout details = card(body);
            showFields(details, profile, "grade", "پایه", "major", "رشته", "school", "مدرسه", "parent_phone", "تلفن ولی");
            if (details.getChildCount() == 0) body.removeView(details);
        });
    }

    private void plans(JSONObject student,boolean drafts) {
        String title=student==null ? "برنامه‌ام" : drafts ? "پیش‌نویس برنامه‌ها" : "برنامه‌های ارسال‌شده";
        String subtitle=student==null ? "بیا ببینیم امروز توی دفترت چیه!" : string(student,"full_name");
        layout(title,subtitle,"work");
        remote("/plans", data -> {
            boolean present = false;
            for (JSONObject entry : rows(array(data))) {
                if (student != null && !string(student,"id").equals(string(entry,"student_id"))) continue;
                if (!(drafts ? "draft" : "published").equals(string(entry,"status"))) continue;
                present = true;
                LinearLayout item = card(body);
                text(item, string(entry, "title"), 18, INK, true);
                text(item, string(entry, "week_label"), 14, MUTED, false);
                if (advisor()) text(item, "draft".equals(string(entry, "status")) ? "پیش‌نویس" : "منتشرشده", 12, PURPLE, true);
                action(item, studentCopy("مشاهده برنامه","باز کردن برنامه"), false, () -> open(() -> plan(entry, student)));
            }
            if (!present) empty(student==null ? "هنوز برنامه‌ای برات ثبت نشده. به‌زودی اینجا می‌بینیش."
                : drafts ? "هنوز پیش‌نویسی برای این دانش‌آموز ثبت نشده است." : "هنوز برنامه‌ای برای این دانش‌آموز ارسال نشده است.");
        });
    }

    private void plan(JSONObject entry, JSONObject reportStudent) {
        layout(string(entry, "title"), string(entry, "week_label"), "work");
        String route = "/plans/" + id(string(entry, "id"));
        load(() -> {
            JSONObject plan = (JSONObject) api.call("GET", route, null);
            JSONObject reports = !advisor() && "published".equals(string(plan, "status"))
                ? (JSONObject) api.call("GET", route + "/study-reports", null) : new JSONObject();
            return json("plan", plan, "reports", reports);
        }, data -> {
            JSONObject rawPlan = obj(data, "plan"), reports = obj(data, "reports");
            boolean draft = "draft".equals(string(rawPlan,"status"));
            JSONObject plan = draft ? Planner.draftPreview(this,rawPlan) : rawPlan;
            String mission = string(plan, "weekly_mission");
            if (!mission.isEmpty()) text(card(body), mission, 15, INK, false);
            if(advisor() || !draft) {
                String studentName=advisor() ? string(reportStudent,"full_name") : userName();
                PlanDocuments.offer(this,card(body),plan,null,studentName);
            }
            if(!advisor() && !draft) {
                load(() -> api.call("POST",route+"/view",null), ignored -> refreshAlerts(), ignored -> {});
            }
            if (advisor()) {
                action(body, draft ? "ویرایش پیش‌نویس" : "ویرایش برنامه", true, () -> open(() -> Planner.resume(this, rawPlan)));
                if (draft) {
                    Button remove = action(body,"حذف پیش‌نویس",false,null);
                    remove.setOnClickListener(v -> new AppDialog(this).setTitle("حذف پیش‌نویس")
                        .setMessage("پیش‌نویس از حساب مهیاد حذف شود؟").setNegativeButton(studentCopy("انصراف","انصراف"),null)
                        .setPositiveButton("حذف", (dialog, selected) -> submit(remove, () -> {
                            Object result = api.call("DELETE","/plan-drafts/"+id(string(rawPlan,"id")),null);
                            String key = "planner:" + string(rawPlan,"student_id");
                            String cached = api.readPrivate(key);
                            if (cached != null && string(rawPlan,"id").equals(new JSONObject(cached).optString("activeId")))
                                api.writePrivate(key,"{}");
                            return result;
                        }, ignored -> onBackPressed())).show());
                } else action(body,"گزارش کار این برنامه",false,() -> open(() ->
                    ReportArchive.open(this,reportStudent,string(rawPlan,"id"))));
            }
            for (JSONObject day : rows(array(plan.opt("days")))) {
                String key = day.optString("key", string(day, "label"));
                LinearLayout item = card(body);
                text(item, string(day, "label") + "  " + persian(string(day, "date")), 17, INK, true);
                List<JSONObject> activities = rows(array(plan.opt("activities")));
                if (!"volume".equals(string(plan, "plan_mode"))) activities.sort(Comparator.comparing(activity -> string(activity, "start_time")));
                for (JSONObject activity : activities) {
                    if (!key.equals(string(activity, "day"))) continue;
                    LinearLayout block = card(item);
                    Planner.decorate(this, block, activity);
                    TextView task = text(block, string(activity, "title"), 15, Planner.taskInk(activity), true);
                    String time = "volume".equals(string(plan, "plan_mode")) ? activity.optInt("planned_minutes") + " دقیقه"
                        : string(activity, "start_time") + " تا " + string(activity, "end_time");
                    text(block, persian(time), 13, Planner.taskInk(activity), false);
                    JSONObject record = obj(obj(reports, "activities"), string(activity, "id"));
                    StudyReport.strike(task,string(obj(record,"values"),"status"));
                    if (!advisor() && reports.optBoolean("editable")) {
                        StudyReport.inline(this, block, task, route, activity, record);
                    }
                }
                JSONObject record = obj(obj(reports, "days"), key);
                if (!advisor() && reports.optBoolean("editable")) {
                    action(item, studentCopy("گزارش این روز","امروزت چطور گذشت؟"), false,
                        () -> open(() -> StudyReport.show(this, entry, route, key, null, record)));
                }
            }
        }, this::pageError);
    }

    private void contacts() {
        Messenger.inbox(this);
    }

    private void chat(JSONObject person) {
        Messenger.thread(this,person,string(user,"id"));
    }

    private void aiChat() {
        layout(studentCopy("گفتگو با هوش مصنوعی","گپ با هوش مصنوعی مهیاد (مهیار)"), studentCopy("مهیاد","هر سؤالی داری، از مهیار بپرس."), null);
        LinearLayout history = column();
        body.addView(history);
        LinearLayout composer = card(body);
        EditText message = field(composer, studentCopy("پیام شما","چی توی ذهنت می‌گذره؟"), "", TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        String[] attempt = {"", ""};
        Button send = action(composer, studentCopy("ارسال","ارسال پیام"), true, null);
        send.setOnClickListener(v -> {
            String content = value(message);
            if (content.isEmpty() || content.length() > 3000) {
                toast(studentCopy("متن پیام را بررسی کنید.","برای ارسال، اول پیامت رو بنویس."));
                return;
            }
            if (!content.equals(attempt[0])) {
                attempt[0] = content;
                attempt[1] = UUID.randomUUID().toString();
            }
            JSONObject payload = json("message", content, "request_id", attempt[1]);
            submit(send, () -> api.call("POST", "/ai/chat", payload), ignored -> show(this::aiChat));
        });
        remote("/ai/chat", data -> {
            for (JSONObject turn : rows(array(object(data).opt("turns")))) {
                text(card(history), string(turn, "message"), 16, INK, true);
                String reply = string(turn, "reply");
                if (reply.isEmpty()) reply = string(turn, "error");
                if (!reply.isEmpty()) text(card(history), reply, 16, INK, false);
            }
        });
    }

    private void settings() {
        layout(studentCopy("حساب من","حساب من"), string(user, "full_name"), "account");
        LinearLayout profileArea=column();
        body.addView(profileArea);
        remote("/profile", data -> {
            JSONObject result = object(data), profile = obj(result, "profile");
            if (profile.length() == 0) profile = result;
            LinearLayout info = card(profileArea);
            showFields(info, user, "full_name", "نام", "phone", "شماره موبایل");
            showFields(info, profile, "grade", "پایه", "major", "رشته", "school", "مدرسه",
                "goal", "هدف", "education_degree", "مدرک", "education_field", "رشته تحصیلی", "bio", "معرفی");
            JSONObject snapshot = profile;
            if (!advisor()) action(info,studentCopy("ویرایش مشخصات و برنامه مدرسه","مشخصات و برنامهٔ مدرسه‌ام"),false,() -> open(() -> StudentTools.profile(this,snapshot)));
        });
        action(body, studentCopy("تغییر رمز عبور","عوض کردن رمز عبور"), false, () -> open(() -> StudentTools.password(this)));
        action(body, studentCopy("خروج از حساب","فعلاً خداحافظ مهیاد"), false, this::confirmLogout);
        body.addView(new View(this),new LinearLayout.LayoutParams(1,0,1));
        Button about=action(body,"مشخصات برنامه",false,() -> open(this::appInfo));
        about.setTextSize(13);
        about.setMinHeight(0);
        about.setMinimumHeight(0);
        LinearLayout.LayoutParams footer=new LinearLayout.LayoutParams(dp(140),dp(40));
        footer.gravity=Gravity.CENTER_HORIZONTAL;
        footer.topMargin=dp(12);
        about.setLayoutParams(footer);
    }

    private void appInfo() {
        layout("مشخصات برنامه","",null);
        LinearLayout info=card(body);
        info.setPadding(dp(18),dp(26),dp(18),dp(24));
        info.setGravity(Gravity.CENTER_HORIZONTAL);
        android.widget.ImageView logo=new android.widget.ImageView(this);
        logo.setImageResource(getResources().getIdentifier("mahyaad_logo","drawable",getPackageName()));
        logo.setScaleType(android.widget.ImageView.ScaleType.FIT_CENTER);
        logo.setContentDescription("لوگوی مهیاد");
        info.addView(logo,new LinearLayout.LayoutParams(dp(140),dp(140)));
        text(info,"مسیر هوشمند یادگیری",20,INK,true).setGravity(Gravity.CENTER);
        try {
            android.content.pm.PackageInfo installed=getPackageManager().getPackageInfo(getPackageName(),0);
            long versionCode=Build.VERSION.SDK_INT>=28 ? installed.getLongVersionCode() : installed.versionCode;
            text(info,"نسخه "+persian(installed.versionName),16,MUTED,true).setGravity(Gravity.CENTER);
            text(info,"کد نسخه  "+persian(Long.toString(versionCode)),14,MUTED,false).setGravity(Gravity.CENTER);
        } catch(android.content.pm.PackageManager.NameNotFoundException unavailable) {
            text(info,"شمارهٔ نسخه در دسترس نیست.",14,MUTED,false).setGravity(Gravity.CENTER);
        }
        action(info,"ورود به سایت مهیاد",false,() -> openWebsite("/login"));
    }

    private void confirmLogout() {
        new AppDialog(this).setTitle(studentCopy("خروج از حساب","فعلاً خداحافظ مهیاد"))
            .setMessage(studentCopy("نشست ذخیره‌شده روی این گوشی پاک می‌شود.","از حسابت خارج می‌شی و دفعهٔ بعد دوباره باید وارد شی."))
            .setNegativeButton(studentCopy("انصراف","انصراف"), null)
            .setPositiveButton(studentCopy("خروج","خروج از حساب"), (dialog, choice) -> load(() -> {
                api.logout();
                return null;
            }, ignored -> welcome())).show();
    }

    private void listing(String title, String path) {
        layout(title, "", null);
        remote(path, data -> {
            JSONArray list = array(data);
            if (list.length() == 0) empty(studentCopy("موردی برای نمایش وجود ندارد.","فعلاً چیزی برای نمایش نیست. به‌زودی اینجا پر می‌شه."));
            for (JSONObject entry : rows(list)) {
                LinearLayout row = card(body);
                String name = string(entry, "title");
                if (name.isEmpty()) name = string(entry, "student_name");
                if (!name.isEmpty()) text(row, name, 17, INK, true);
                showFields(row, entry, "description", "توضیحات", "score", "نمره", "summary", "خلاصه");
                if (row.getChildCount() == 0) body.removeView(row);
            }
        });
    }

    boolean advisor() { return "advisor".equals(string(user, "role")); }
    MahyaadApi api() { return api; }
    void cache(Job<Void> work) { queue.submit(() -> {try {work.run();}catch(Exception ignored) {}}); }
    LinearLayout body() { return body; }
    LinearLayout root() { return root; }
    String userId() { return user==null ? "" : string(user,"id"); }
    String studentCopy(String standard,String playful) {
        return user!=null && "student".equals(string(user,"role")) ? playful : standard;
    }
    String userName() { return user==null ? "" : string(user,"full_name"); }

    void refreshAlerts() {
        if(user==null || refreshingAlerts || isDestroyed()) return;
        String account=userId();
        refreshingAlerts=true;
        queue.submit(() -> {
            try {
                JSONObject summary=object(api.call("GET","/notifications/summary",null));
                Object notices=api.call("GET","/notifications",null);
                runOnUiThread(() -> {
                    if(!account.equals(userId()) || isDestroyed()) return;
                    java.util.Set<String> unread=new java.util.HashSet<>();
                    for(JSONObject item:rows(array(notices)))
                        if(string(item,"read_at").isEmpty()) unread.add(string(item,"id"));
                    boolean motionChanged=!unreadBellIds.equals(unread)
                        || alerts.optInt("unread_notifications")!=summary.optInt("unread_notifications")
                        || alerts.optInt("unread_messages")!=summary.optInt("unread_messages")
                        || alerts.optInt("unseen_plans")!=summary.optInt("unseen_plans");
                    unreadBellIds=unread;
                    alerts=summary;
                    updateBadges();
                    if(motionChanged) restartUnreadMotion();
                    PhoneAlerts.deliver(this,notices,account);
                });
            } catch(Exception ignored) {
                // Leave the last successful badge counts visible while offline.
            } finally { runOnUiThread(() -> refreshingAlerts=false); }
        });
    }

    private void updateBadges() {
        int unread=alerts.optInt("unread_notifications");
        if(bell!=null) {
            int inset=dp(unread>0 ? 8 : 13);
            bell.setPadding(inset,inset,inset,inset);
            bell.setImageDrawable(NativeDesign.icon("bell",unread>0 ? 0xffc62043 : PURPLE,dp(unread>0 ? 32 : 22)));
            bell.setContentDescription(unread>0 ? persian(Integer.toString(unread))+" اعلان خوانده‌نشده" : "اعلان‌ها");
            if(unread==0) bell.clearAnimation();
        }
        badge(chatTab,"پیامرسان مهیاد",alerts.optInt("unread_messages"));
        badge(planTab,"برنامه",alerts.optInt("unseen_plans"));
    }

    private void restartUnreadMotion() {
        alertHandler.removeCallbacks(unreadPulse);
        if(resumed) alertHandler.post(unreadPulse);
    }

    private void stopUnreadMotion() {
        alertHandler.removeCallbacks(unreadPulse);
        for(View indicator:new View[]{bell,chatTab,planTab}) {
            if(indicator!=null) indicator.clearAnimation();
        }
    }

    private boolean moveUnread(View indicator,int count,boolean rotate) {
        if(indicator==null || count<=0 || !indicator.isShown()) return false;
        android.view.animation.Animation motion=rotate
            ? new android.view.animation.RotateAnimation(-25f,25f,
                android.view.animation.Animation.RELATIVE_TO_SELF,.5f,
                android.view.animation.Animation.RELATIVE_TO_SELF,.3f)
            : new android.view.animation.TranslateAnimation(-dp(3),dp(3),0,0);
        motion.setDuration(155);
        motion.setRepeatMode(android.view.animation.Animation.REVERSE);
        motion.setRepeatCount(4);
        motion.setInterpolator(new android.view.animation.AccelerateDecelerateInterpolator());
        indicator.startAnimation(motion);
        return true;
    }

    private void badge(Button button,String label,int count) {
        if(button==null) return;
        boolean unread=count>0;
        if(!unread) button.clearAnimation();
        button.setText(label);
        button.setTextColor(unread ? 0xffaf2140 : button.isSelected() ? WHITE : PURPLE);
        button.setBackground(shape(unread ? 0xffffe8ee : button.isSelected() ? PURPLE : SOFT,14));
        button.setTypeface(Build.VERSION.SDK_INT>=28 ? Typeface.create(iranSans,unread ? 900 : 700,false)
            : Typeface.create(iranSans,Typeface.BOLD));
        button.setTextSize(unread ? 14 : 13);
        button.setContentDescription(count>0 ? label+"، "+persian(Integer.toString(count))+" خوانده‌نشده" : label);
    }

    private void openPhoneAlert() {
        String notice=getIntent().getStringExtra(PhoneAlerts.OPEN_ALERT);
        if(notice==null || user==null || isDestroyed()) return;
        getIntent().removeExtra(PhoneAlerts.OPEN_ALERT);
        open(() -> announcements(notice));
    }

    private void announcements(String selected) {
        layout(studentCopy("اعلان‌های مهیاد","اعلان‌های مهیاد"),"","alerts");
        remote("/notifications",data -> {
            List<JSONObject> notices=rows(array(data));
            if(notices.isEmpty()) { empty(studentCopy("هنوز اعلانی ندارید.","فعلاً خبر تازه‌ای نیست؛ خیالت راحت.")); return; }
            if(notices.stream().anyMatch(note -> string(note,"read_at").isEmpty())) {
                Button all=action(body,studentCopy("خواندن همهٔ اعلان‌ها","همهٔ خبرها رو دیدم"),false,null);
                all.setOnClickListener(v -> submit(all,() -> api.call("POST","/notifications/read-all",null),ignored -> {
                    refreshAlerts();
                    replacePage(() -> announcements(""));
                }));
            }
            for(JSONObject note:notices) {
                LinearLayout item=card(body);
                boolean unread=string(note,"read_at").isEmpty();
                String noteId=string(note,"id");
                Button entry=action(item,string(note,"title"),false,null);
                if(unread) {
                    entry.setTextColor(0xffaf2140);
                    entry.setBackground(shape(0xffffe8ee,14));
                    if(Build.VERSION.SDK_INT>=28) entry.setTypeface(Typeface.create(iranSans,900,false));
                }
                entry.setSingleLine(false);
                entry.setOnClickListener(v -> open(() -> announcement(note)));
                if(noteId.equals(selected)) {
                    current=() -> announcements("");
                    open(() -> announcement(note));
                    break;
                }
            }
        });
    }

    private void announcement(JSONObject note) {
        layout(string(note,"title"),studentCopy("اعلان‌های مهیاد","اعلان‌های مهیاد"),"alerts");
        text(card(body),string(note,"body"),16,INK,false);
        String kind=string(note,"kind");
        if("message".equals(kind)) action(body,studentCopy("رفتن به پیامرسان مهیاد","بریم به پیامرسان مهیاد"),true,() -> tab(this::contacts));
        if(!advisor() && "plan_published".equals(kind))
            action(body,studentCopy("مشاهدهٔ برنامه","بریم سراغ برنامه"),true,() -> open(() -> plan(notePlan(note),null)));
        if(string(note,"read_at").isEmpty())
            load(() -> api.call("POST","/notifications/"+id(string(note,"id"))+"/read",null),ignored -> refreshAlerts());
    }

    private JSONObject notePlan(JSONObject note) {
        return json("id",string(note,"related_id"),"title",studentCopy("برنامه من","برنامه‌ام"));
    }
    void pdfDocument(String filename, Result<android.net.Uri> selected) {
        if (documentResult != null) return;
        android.content.Intent intent = new android.content.Intent(filename == null
            ? android.content.Intent.ACTION_OPEN_DOCUMENT : android.content.Intent.ACTION_CREATE_DOCUMENT);
        intent.addCategory(android.content.Intent.CATEGORY_OPENABLE);
        intent.setType("application/pdf");
        if (filename != null) intent.putExtra(android.content.Intent.EXTRA_TITLE,filename);
        documentResult=selected;
        documentScreen=screen;
        try { startActivityForResult(intent,475); }
        catch (android.content.ActivityNotFoundException unavailable) {
            documentResult=null;
            toast("برنامهٔ مدیریت فایل در دسترس نیست.");
        }
    }

    @Override protected void onActivityResult(int requestCode,int resultCode,android.content.Intent data) {
        super.onActivityResult(requestCode,resultCode,data);
        if (requestCode!=475) return;
        Result<android.net.Uri> selected=documentResult;
        documentResult=null;
        if (selected!=null && documentScreen==screen && resultCode==RESULT_OK && data!=null && data.getData()!=null)
            selected.use(data.getData());
    }
    void scrollBottom() { ScrollView target = scroll; target.post(() -> target.fullScroll(View.FOCUS_DOWN)); }
    int scrollPosition() { return scroll == null ? 0 : scroll.getScrollY(); }
    void scrollTo(int position) { ScrollView target = scroll; if(position>0) target.post(() -> target.scrollTo(0,position)); }

    void layout(String title, String subtitle, String section) {
        screen++;
        stopUnreadMotion();
        bell=null;
        chatTab=planTab=null;
        customLoading = false;
        root = column();
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        root.setBackgroundColor(PAPER);
        getWindow().setStatusBarColor(PAPER);
        getWindow().setNavigationBarColor(PAPER);
        if (Build.VERSION.SDK_INT >= 35) {
            root.setOnApplyWindowInsetsListener((view, insets) -> {
                android.graphics.Insets edges = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                android.graphics.Insets keyboard = insets.getInsets(WindowInsets.Type.ime());
                view.setPadding(edges.left, edges.top, edges.right, Math.max(edges.bottom, keyboard.bottom));
                return WindowInsets.CONSUMED;
            });
        }
        setContentView(root);
        root.requestApplyInsets();
        heading = column();
        heading.setPadding(dp(18), dp(10), dp(18), dp(10));
        root.addView(heading);
        if (!back.isEmpty()) action(heading, studentCopy("بازگشت","بازگشت"), false, this::onBackPressed);
        LinearLayout titleRow = new LinearLayout(this);
        titleRow.setGravity(Gravity.CENTER_VERTICAL);
        heading.addView(titleRow);
        android.widget.ImageView logo = new android.widget.ImageView(this);
        logo.setImageResource(getResources().getIdentifier("mahyaad_logo","drawable",getPackageName()));
        boolean studentHome=user!=null && !advisor() && "home".equals(section);
        if(!studentHome) titleRow.addView(logo,new LinearLayout.LayoutParams(dp(34),dp(34)));
        LinearLayout titles=column();
        titles.setPaddingRelative(dp(studentHome ? 0 : 8),0,dp(4),0);
        titleRow.addView(titles,new LinearLayout.LayoutParams(0,-2,1));
        if(studentHome) {
            LinearLayout brand=new LinearLayout(this);
            brand.setGravity(Gravity.CENTER_VERTICAL);
            titles.addView(brand);
            brand.addView(logo,new LinearLayout.LayoutParams(dp(29),dp(29)));
            TextView wordmark=text(brand,"مهیاد",16,INK,true);
            wordmark.setPaddingRelative(dp(6),0,0,0);
            wordmark.setLayoutParams(new LinearLayout.LayoutParams(-2,-2));
            text(titles,title,19,0xff7143ba,true);
        } else text(titles,title,25,INK,true);
        StudyMark buddy = new StudyMark(this, "work".equals(section) || "chat".equals(section));
        if(user!=null) {
            bell=new android.widget.ImageButton(this);
            bell.setScaleType(android.widget.ImageView.ScaleType.FIT_CENTER);
            bell.setPadding(dp(13),dp(13),dp(13),dp(13));
            bell.setBackground(new android.graphics.drawable.RippleDrawable(
                ColorStateList.valueOf(0x26336791),null,shape(WHITE,24)));
            bell.setOnClickListener(v -> open(() -> announcements("")));
            titleRow.addView(bell,new LinearLayout.LayoutParams(dp(48),dp(48)));
        }
        titleRow.addView(buddy,new LinearLayout.LayoutParams(dp(57),dp(43)));
        if (!subtitle.isEmpty()) text(heading, subtitle, 14, MUTED, false);
        scroll = new EdgeStretch.Page(this);
        scroll.setFillViewport(true);
        scroll.setOnScrollChangeListener((View v,int x,int y,int oldX,int oldY) -> buddy.scroll(y));
        if (android.animation.ValueAnimator.areAnimatorsEnabled()) {
            scroll.setTranslationY(dp(7)); scroll.setAlpha(.8f);
            scroll.animate().translationY(0).alpha(1).setDuration(180).start();
        }
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        body = column();
        body.setPadding(dp(14), dp(4), dp(14), dp(18));
        scroll.addView(body);
        if (section != null && user != null) {
            bar = new LinearLayout(this);
            bar.setGravity(Gravity.CENTER);
            bar.setPadding(dp(4), dp(4), dp(4), dp(5));
            bar.setBackgroundColor(WHITE);
            root.addView(bar);
            nav("home", "خانه", "home".equals(section), this::home);
            Button workTab=nav(advisor() ? "people" : "plan", advisor() ? "دانش‌آموزان" : "برنامه", "work".equals(section), advisor() ? this::students : () -> plans(null,false));
            chatTab=nav("chat", "پیامرسان مهیاد", "chat".equals(section), this::contacts);
            nav("account", "حساب", "account".equals(section), this::settings);
            if(!advisor()) planTab=workTab;
        }
        updateBadges();
        restartUnreadMotion();
    }

    void messengerHeader() {
        heading.setBackgroundColor(0xffdff2fc);
    }

    private Button nav(String icon, String label, boolean active, Runnable page) {
        Button button = button(label, active);
        button.setSelected(active);
        button.setPadding(dp(2), dp(6), dp(2), dp(2));
        button.setTextSize(13);
        button.setCompoundDrawables(null, NativeDesign.icon(icon, active ? WHITE : PURPLE, dp(19)), null, null);
        button.setCompoundDrawablePadding(dp(2));
        LinearLayout.LayoutParams dimensions = new LinearLayout.LayoutParams(0, dp(62), 1);
        dimensions.setMargins(dp(2), 0, dp(2), 0);
        bar.addView(button, dimensions);
        button.setOnClickListener(v -> select(button, () -> tab(page)));
        return button;
    }

    private void shortcut(LinearLayout parent, String icon, String label, boolean primary, Runnable page) {
        Button button = action(parent, label, primary, null);
        button.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        button.setPaddingRelative(dp(15), 0, dp(15), 0);
        button.setCompoundDrawablesRelative(NativeDesign.icon(icon, primary ? WHITE : PURPLE, dp(23)), null, null, null);
        button.setCompoundDrawablePadding(dp(12));
        button.setOnClickListener(v -> select(button, page));
    }

    private void select(View view, Runnable page) {
        page.run();
    }

    LinearLayout column() {
        LinearLayout column = new LinearLayout(this);
        column.setOrientation(LinearLayout.VERTICAL);
        return column;
    }

    LinearLayout card(LinearLayout parent) {
        LinearLayout box = column();
        box.setPadding(dp(15), dp(11), dp(15), dp(12));
        GradientDrawable tile = shape(0xfffcfeff, 20);
        tile.setStroke(dp(1),0xffd2e8f4);
        box.setBackground(tile);
        box.setElevation(dp(2));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.bottomMargin = dp(10);
        parent.addView(box, params);
        return box;
    }

    TextView text(LinearLayout parent, String label, int size, int color, boolean bold) {
        TextView view = new TextView(this);
        view.setText(label);
        view.setTextSize(size);
        view.setTextColor(color);
        view.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        view.setPadding(0, dp(3), 0, dp(4));
        view.setTypeface(iranSans, bold ? Typeface.BOLD : Typeface.NORMAL);
        parent.addView(view, new LinearLayout.LayoutParams(-1, -2));
        return view;
    }

    EditText field(LinearLayout parent, String title, String value, int type) {
        TextView label = text(parent, title, 13, MUTED, true);
        EditText field = new EditText(this);
        field.setId(View.generateViewId());
        label.setLabelFor(field.getId());
        field.setInputType(type);
        field.setTypeface(iranSans);
        field.setTextSize(16);
        field.setTextColor(INK);
        field.setText(value);
        field.setBackground(shape(PAPER, 12));
        field.setPadding(dp(12), dp(9), dp(12), dp(9));
        field.setMinHeight(dp(48));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.bottomMargin = dp(8);
        parent.addView(field, params);
        return field;
    }

    private Button button(String label, boolean primary) {
        Button button = new Button(this);
        button.setAllCaps(false);
        pressFeedback(button);
        button.setTextColor(primary ? WHITE : PURPLE);
        button.setTextSize(17);
        button.setTypeface(iranSans, Typeface.BOLD);
        button.setText(label);
        button.setBackground(shape(primary ? PURPLE : SOFT,14));
        return button;
    }

    void pressFeedback(Button button) {
        android.animation.StateListAnimator motion = new android.animation.StateListAnimator();
        motion.addState(new int[]{android.R.attr.state_pressed}, android.animation.ObjectAnimator.ofPropertyValuesHolder(button,
            android.animation.PropertyValuesHolder.ofFloat("scaleX",.935f), android.animation.PropertyValuesHolder.ofFloat("scaleY",.935f)).setDuration(85));
        android.animation.ObjectAnimator release = android.animation.ObjectAnimator.ofPropertyValuesHolder(button,
            android.animation.PropertyValuesHolder.ofFloat("scaleX",1f), android.animation.PropertyValuesHolder.ofFloat("scaleY",1f));
        release.setDuration(240);
        release.setInterpolator(new android.view.animation.OvershootInterpolator(1.7f));
        motion.addState(new int[]{},release);
        button.setStateListAnimator(motion);
        android.graphics.drawable.StateListDrawable pressed = new android.graphics.drawable.StateListDrawable();
        pressed.addState(new int[]{android.R.attr.state_pressed}, shape(0x5545a8cb,14));
        pressed.addState(new int[]{}, shape(Color.TRANSPARENT,14));
        button.setForeground(pressed);

    }

    Button action(LinearLayout parent, String label, boolean primary, Runnable click) {
        Button button = button(label, primary);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, dp(49));
        params.topMargin = dp(4);
        params.bottomMargin = dp(5);
        parent.addView(button, params);
        if (click != null) button.setOnClickListener(v -> click.run());
        return button;
    }

    GradientDrawable shape(int color, int radius) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(dp(radius));
        return shape;
    }

    void empty(String label) { text(card(body), label, 15, MUTED, false); }

    static String value(EditText input) { return input.getText().toString().trim(); }
    static String string(JSONObject object, String key) {
        return object == null || object.isNull(key) ? "" : object.optString(key, "");
    }
    static JSONObject object(Object value) { return value instanceof JSONObject ? (JSONObject) value : new JSONObject(); }
    static JSONObject obj(JSONObject value, String key) { return object(value.opt(key)); }
    static JSONArray array(Object value) { return value instanceof JSONArray ? (JSONArray) value : new JSONArray(); }
    static List<JSONObject> rows(JSONArray array) {
        List<JSONObject> rows = new ArrayList<>();
        for (int i = 0; i < array.length(); ++i) {
            JSONObject row = array.optJSONObject(i);
            if (row != null) rows.add(row);
        }
        return rows;
    }
    static String latin(String value) {
        for (int i = 0; i < 10; ++i) value = value.replace((char) ('۰' + i), (char) ('0' + i))
            .replace((char) ('٠' + i), (char) ('0' + i));
        return value.replace('٫', '.');
    }
    static String persian(String value) {
        for (int i = 0; i < 10; ++i) value = value.replace((char) ('0' + i), (char) ('۰' + i));
        return value;
    }

    void showFields(LinearLayout view, JSONObject item, String... columns) {
        for (int i = 0; i < columns.length; i += 2) {
            String data = string(item, columns[i]);
            if (!data.isEmpty() && !data.startsWith("{") && !data.startsWith("["))
                text(view, columns[i + 1] + "  ·  " + persian(data), 15, INK, false);
        }
    }

    void toast(String message) { Toast.makeText(this, message, Toast.LENGTH_LONG).show(); }
    int dp(int size) { return Math.round(size * getResources().getDisplayMetrics().density); }
    interface Job<T> { T run() throws Exception; }
    interface Result<T> { void use(T value); }

    void remote(String path, Result<Object> callback) {
        load(() -> api.call("GET", path, null), callback, this::pageError);
    }

    private void pageError(Exception error) {
        if (signedOut(error)) { welcome(); return; }
        text(card(body), message(error), 15, MUTED, false);
        action(body, studentCopy("تلاش دوباره","یه بار دیگه"), false, () -> show(current));
    }

    private boolean signedOut(Exception error) {
        return error instanceof MahyaadApi.ApiError && ((MahyaadApi.ApiError) error).status == 401 && !api.hasSession();
    }

    private String message(Exception error) {
        if (error instanceof MahyaadApi.ApiError) return error.getMessage();
        if (error instanceof IOException) return studentCopy("ارتباط با مهیاد برقرار نشد. اینترنت را بررسی کنید و دوباره تلاش کنید.","ارتباط با مهیاد برقرار نشد. اینترنت رو بررسی کن و دوباره تلاش کن.");
        return studentCopy("انجام این کار ممکن نشد. دوباره تلاش کنید.","این کار انجام نشد؛ یه بار دیگه امتحان کن.");
    }

    <T> void submit(Button trigger, Job<T> work, Result<T> success) {
        trigger.setEnabled(false);
        trigger.setAlpha(0.55f);
        load(work, value -> {
            trigger.setEnabled(true);
            trigger.setAlpha(1);
            success.use(value);
        }, error -> {
            trigger.setEnabled(true);
            trigger.setAlpha(1);
            if (user != null && signedOut(error)) welcome(); else toast(message(error));
        });
    }

    <T> void load(Job<T> work, Result<T> success) {
        load(work, success, error -> {
            if (signedOut(error)) welcome(); else toast(message(error));
        });
    }

    <T> void load(Job<T> work, Result<T> success, Result<Exception> failure) {
        int startedOn = screen;
        LinearLayout owner = body;
        ProgressBar loading = new ProgressBar(this);
        LinearLayout.LayoutParams spin = new LinearLayout.LayoutParams(dp(24), dp(24));
        spin.gravity = Gravity.CENTER_HORIZONTAL;
        spin.setMargins(0, dp(4), 0, dp(6));
        if (!customLoading) owner.addView(loading, spin);
        queue.submit(() -> {
            try {
                T data = work.run();
                runOnUiThread(() -> {
                    owner.removeView(loading);
                    if (!isDestroyed() && !isFinishing() && startedOn == screen) success.use(data);
                });
            } catch (Exception error) {
                runOnUiThread(() -> {
                    owner.removeView(loading);
                    if (!isDestroyed() && !isFinishing() && startedOn == screen) failure.use(error);
                });
            }
        });
    }
}
