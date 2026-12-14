package ir.mahyaad.nativeapp;

import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.Locale;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

/** Server-owned study timer and username-only student leaderboard. */
final class Competition {
    private final MainActivity app;
    private LinearLayout card, board;
    private EditText username;
    private TextView timer;
    private android.webkit.WebView orbit;
    private JSONArray activeNames;
    private void updateOrbit(){ if(activeNames!=null) orbit.evaluateJavascript("window.updateOrbit && window.updateOrbit("+activeNames.toString()+")",null); }
    private Button toggle, save;
    private boolean running;
    private long seconds, syncedAt;
    private String registered = "", period = "daily";
    private final Handler handler = new Handler(Looper.getMainLooper());
    private int ticks;
    private final Runnable tick = new Runnable() {
        public void run() {
            if (!card.isAttachedToWindow()) return;
            timer.setText(persian(duration(seconds + (running ? (SystemClock.elapsedRealtime() - syncedAt) / 1000 : 0))));
            if (++ticks % 15 == 0) { sync(); ranking(); }
            handler.postDelayed(this, 1000);
        }
    };

    static void show(MainActivity app) { new Competition(app).render(); }
    private Competition(MainActivity app) { this.app = app; }
    private static String duration(long value) {
        long n = Math.max(0, value);
        return String.format(Locale.US, "%02d:%02d:%02d", n / 3600, (n / 60) % 60, n % 60);
    }
    private void render() {
        app.layout("رقابت", "رقابتی درس بخون!", null);
        card = app.card(app.body());
        username = app.field(card, "نام کاربری رقابت", "", TEXT);
        LinearLayout identity = new LinearLayout(app);
        identity.setOrientation(LinearLayout.HORIZONTAL);
        card.removeView(username);
        card.addView(identity);
        identity.addView(username, new LinearLayout.LayoutParams(0, -2, 1));
        app.text(card, "در رتبه‌بندی فقط نام کاربری تو نمایش داده می‌شود. از نام و نام خانوادگی خود استفاده نکن.", 12, MUTED, false);
        save = app.action(identity, "ثبت نام کاربری", false, null);
        save.setLayoutParams(new LinearLayout.LayoutParams(-2, -2));
        save.setTextSize(13);
        save.setEnabled(false);
        save.setOnClickListener(v -> {
            String name = value(username);
            app.submit(save, () -> object(app.api().call("PUT", "/students/competition/username", json("username", name))),
                state -> { apply(state); username.setText(registered); ranking(); });
        });
        toggle = app.action(card, "شروع", true, null);
        toggle.setEnabled(false);
        toggle.setOnClickListener(v -> {
            String action = running ? "pause" : "start";
            app.submit(toggle, () -> object(app.api().call("POST", "/students/competition/" + action, null)),
                state -> { apply(state); ranking(); });
        });
        app.text(card, "وقتی مطالعه‌ت تمام شد مکث رو بزن", 12, MUTED, false);
        timer = app.text(card, "۰۰:۰۰:۰۰", 32, INK, true);
        timer.setGravity(android.view.Gravity.CENTER);
        orbit = new android.webkit.WebView(app);
        orbit.getSettings().setJavaScriptEnabled(true);
        orbit.getSettings().setBlockNetworkLoads(true);
        orbit.setWebViewClient(new android.webkit.WebViewClient(){
            public void onPageFinished(android.webkit.WebView view,String url){updateOrbit();}
        });
        app.card(app.body()).addView(orbit,new LinearLayout.LayoutParams(-1,app.dp(310)));
        orbit.loadUrl("file:///android_asset/study-orbit.html");
        LinearLayout filters = app.card(app.body());
        app.text(filters, "رتبه‌بندی مطالعه", 18, INK, true);
        LinearLayout periods = new LinearLayout(app);
        periods.setOrientation(LinearLayout.HORIZONTAL); filters.addView(periods);
        String[] values = {"daily", "weekly", "monthly"}, labels = {"روزانه", "هفتگی", "ماهانه"};
        for (int i = 0; i < values.length; i++) {
            final String next = values[i];
            Button option = app.action(periods, labels[i], false, () -> { period = next; ranking(); });
            option.setLayoutParams(new LinearLayout.LayoutParams(0, -2, 1));
            option.setTextSize(14); option.setMinimumWidth(0);
        }
        app.action(filters, "تاریخچه", false, () -> app.open(() -> new HistoryScreen(app).render()));
        app.text(filters, "روزانه از ساعت ۳ صبح، هفتگی از ۳ صبح جمعه و ماهانه از ۳ صبح روز اول ماه شمسی", 12, MUTED, false);
        board = app.card(app.body());
        card.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            public void onViewAttachedToWindow(View v) { handler.removeCallbacks(tick); handler.post(tick); }
            public void onViewDetachedFromWindow(View v) { handler.removeCallbacks(tick); }
        });
        sync(); ranking();
        handler.post(tick);
    }
    private void apply(JSONObject state) {
        registered = state.optString("username");
        running = state.optBoolean("running");
        seconds = state.optLong("session_seconds");
        syncedAt = SystemClock.elapsedRealtime();
        if (value(username).isEmpty()) username.setText(registered);
        save.setEnabled(true);
        toggle.setEnabled(!registered.isEmpty());
        toggle.setText(running ? "مکث" : "شروع");
        toggle.setBackground(app.shape(running ? 0xffbb7515 : 0xff168458, 16));
        timer.setText(persian(duration(seconds)));
    }
    private void sync() {
        app.load(() -> object(app.api().call("GET", "/students/competition", null)), this::apply,
            error -> { toggle.setEnabled(false); app.toast("دریافت زمان مطالعه ناموفق بود. دوباره تلاش می‌کنیم."); });
    }
    private void ranking() {
        String requested = period;
        app.load(() -> object(app.api().call("GET", "/students/competition/leaderboard?period=" + requested, null)), data -> {
            if (!requested.equals(period)) return;
            activeNames=data.optJSONArray("active_usernames");
            updateOrbit();
            board.removeAllViews();
            JSONArray rows = array(data.opt("rows"));
            if (rows.length() == 0) app.text(board, "با ثبت نام کاربری، اولین نفر رقابت باش!", 14, MUTED, false);
            for (int i = 0; i < rows.length(); i++) {
                JSONObject row = rows.optJSONObject(i);
                app.text(board, persian(Integer.toString(i + 1)) + "  ·  " + row.optString("username")
                    + (row.optBoolean("is_me") ? " (شما)" : "") + "  ·  " + persian(duration(row.optLong("seconds"))), 15, INK, row.optBoolean("is_me"));
            }
        });
    }

    private static final class HistoryScreen {
        private final MainActivity app;
        private LinearLayout content;
        private String period = "weekly";
        HistoryScreen(MainActivity app) { this.app = app; }
        void render() {
            app.layout("تاریخچهٔ رقابت", "", null);
            LinearLayout options = app.card(app.body());
            options.setOrientation(LinearLayout.HORIZONTAL);
            String[] values = {"weekly", "monthly"}, labels = {"هفتگی", "ماهانه"};
            for (int i = 0; i < values.length; i++) {
                final String next = values[i];
                Button button = app.action(options, labels[i], false, () -> { period = next; load(); });
                button.setLayoutParams(new LinearLayout.LayoutParams(0, -2, 1));
            }
            content = new LinearLayout(app); content.setOrientation(LinearLayout.VERTICAL);
            app.body().addView(content);
            load();
        }
        void load() {
            String requested = period;
            content.removeAllViews();
            app.load(() -> object(app.api().call("GET", "/students/competition/history?period=" + requested, null)), data -> {
                if (!period.equals(requested)) return;
                content.removeAllViews();
                LinearLayout records = app.card(content);
                app.text(records, "بالاترین رکوردهای " + (period.equals("weekly") ? "هفتگی" : "ماهانه")
                    + " سال تحصیلی " + persian(data.optString("academic_year")), 17, INK, true);
                rows(records, array(data.opt("records")));
                JSONArray periods = array(data.opt("periods"));
                for (int i = 0; i < periods.length(); i++) {
                    JSONObject entry = periods.optJSONObject(i);
                    LinearLayout section = app.card(content);
                    app.text(section, persian(entry.optString("label")), 16, INK, true);
                    rows(section, array(entry.opt("rows")));
                }
            });
        }
        void rows(LinearLayout parent, JSONArray rows) {
            String[] medals = {"🥇", "🥈", "🥉", "🏅", "🏅"};
            if (rows.length() == 0) app.text(parent, "هنوز رکوردی برای این بازه ثبت نشده است.", 14, MUTED, false);
            for (int i = 0; i < rows.length(); i++) {
                JSONObject row = rows.optJSONObject(i);
                app.text(parent, medals[Math.min(i, 4)] + "  " + row.optString("username")
                    + (row.optBoolean("is_me") ? " (شما)" : "") + "  ·  " + persian(duration(row.optLong("seconds"))),
                    15, INK, row.optBoolean("is_me"));
                if (!row.optString("label").isEmpty())
                    app.text(parent, persian(row.optString("label")), 12, MUTED, false);
            }
        }
    }}
