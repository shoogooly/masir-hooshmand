package ir.mahyaad.nativeapp;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Shader;
import android.graphics.drawable.BitmapDrawable;
import android.text.Editable;
import android.text.InputFilter;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONObject;

import java.io.InputStream;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Locale;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.id;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class Messenger {
    private static final int TEAL = 0xff326b94, TEXT_INK = 0xff19343a, MINT = 0xffd9effc;

    static void inbox(MainActivity app) {
        app.layout("پیامرسان مهیاد", app.studentCopy("گفتگوهای شما","گفتگوها و پیام‌های تو، یک‌جا"), "chat");
        app.messengerHeader();
        LinearLayout filter = app.card(app.body());
        EditText query = app.field(filter, app.studentCopy("جست‌وجو","پیدا کردن آدم‌ها"), "", TEXT);
        query.setHint(app.studentCopy("نام، شماره یا نقش","دنبال کی می‌گردی؟ نام یا شماره رو بنویس."));
        Button unread = app.action(filter,app.studentCopy("نمایش خوانده‌نشده‌ها","پیام‌های ندیده"),false,null);
        LinearLayout list = app.column();
        app.body().addView(list);
        app.load(() -> {
            Object contacts = app.api().call("GET","/chat/contacts",null);
            JSONObject counts = new JSONObject();
            try { counts = obj(object(app.api().call("GET","/notifications/summary",null)),"unread_by_sender"); }
            catch (Exception unavailable) { /* Conversations are usable while badges are unavailable. */ }
            return json("contacts",contacts,"counts",counts);
        }, data -> {
            List<JSONObject> contacts = rows(array(data.opt("contacts")));
            JSONObject counts = obj(data,"counts");
            boolean[] unreadOnly = {false};
            Runnable display = () -> {
                list.removeAllViews();
                String needle = latin(value(query)).replace('ي','ی').replace('ك','ک');
                for (JSONObject contact : contacts) {
                    String name = string(contact,"full_name");
                    int count = counts.optInt(string(contact,"id"));
                    String search = latin(name + " " + string(contact,"phone") + " " + role(contact)).replace('ي','ی').replace('ك','ک');
                    if (!search.contains(needle) || unreadOnly[0] && count == 0) continue;
                    LinearLayout card = app.card(list);
                    LinearLayout row = new LinearLayout(app);
                    row.setGravity(Gravity.CENTER_VERTICAL);
                    card.addView(row);
                    TextView avatar = app.text(row, initials(name), 15, TEAL, true);
                    avatar.setLayoutParams(new LinearLayout.LayoutParams(app.dp(40),app.dp(40)));
                    avatar.setGravity(Gravity.CENTER);
                    avatar.setBackground(app.shape(MINT,13));
                    LinearLayout label = app.column();
                    label.setPaddingRelative(app.dp(11),0,app.dp(5),0);
                    row.addView(label,new LinearLayout.LayoutParams(0,-2,1));
                    app.text(label,name,15,TEXT_INK,true);
                    String recent = string(contact,"last_message");
                    app.text(label,recent.isEmpty() ? role(contact) : recent,12,MUTED,false).setMaxLines(1);
                    if (count > 0) {
                        TextView badge = app.text(row,persian(Integer.toString(count)),12,WHITE,true);
                        badge.setLayoutParams(new LinearLayout.LayoutParams(app.dp(28),app.dp(28)));
                        badge.setGravity(Gravity.CENTER);
                        badge.setBackground(app.shape(TEAL,14));
                    }
                    card.setOnClickListener(v -> app.open(() -> thread(app,contact,app.userId())));
                }
                if (list.getChildCount()==0) app.text(app.card(list),app.studentCopy("گفتگویی برای نمایش وجود ندارد.","فعلاً گفتگویی اینجا نیست."),14,MUTED,false);
            };
            query.addTextChangedListener(new TextWatcher() {
                @Override public void beforeTextChanged(CharSequence s,int start,int count,int after) {}
                @Override public void onTextChanged(CharSequence s,int start,int before,int count) { display.run(); }
                @Override public void afterTextChanged(Editable s) {}
            });
            unread.setOnClickListener(v -> {
                unreadOnly[0] = !unreadOnly[0];
                unread.setText(unreadOnly[0] ? app.studentCopy("نمایش همهٔ گفتگوها","همهٔ گپ‌ها") : app.studentCopy("نمایش خوانده‌نشده‌ها","پیام‌های ندیده"));
                display.run();
            });
            display.run();
        });
    }

    static void thread(MainActivity app,JSONObject contact,String self) {
        app.layout(string(contact,"full_name"),"پیامرسان مهیاد",null);
        app.messengerHeader();
        app.body().setBackgroundColor(0xffedf8fd);
        try (InputStream stream = app.getAssets().open("messenger-paper.png")) {
            Bitmap bitmap = BitmapFactory.decodeStream(stream);
            if (bitmap != null) {
                int height = Math.max(1, bitmap.getHeight()*app.dp(360)/bitmap.getWidth());
                Bitmap scaled = Bitmap.createScaledBitmap(bitmap, app.dp(360), height, true);
                BitmapDrawable paper = new BitmapDrawable(app.getResources(),scaled);
                paper.setTileModeXY(Shader.TileMode.REPEAT,Shader.TileMode.REPEAT);
                paper.setColorFilter(0x55b8e3ff, android.graphics.PorterDuff.Mode.SRC_ATOP);
                app.body().setBackground(paper);
            }
        } catch (Exception missing) { /* The flat paper color is the fallback. */ }
        String person = string(contact,"id"), other = id(person);
        LinearLayout messages = app.column();
        app.body().addView(messages);
        LinearLayout composer = app.card(app.root());
        if (contact.optBoolean("locked")) {
            app.text(composer,app.studentCopy("پاسخ‌دادن به این گفتگو قفل است.","این گپ قفله و فعلاً نمی‌تونی جواب بدی."),14,MUTED,false);
        } else {
            EditText input = app.field(composer, app.studentCopy("پیام شما","چی می‌خوای بگی؟"), "", TEXT | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE);
            input.setMaxLines(4);
            input.setFilters(new InputFilter[]{new InputFilter.LengthFilter(3000)});
            Button send = app.action(composer,app.studentCopy("ارسال پیام","ارسال پیام"),true,null);
            send.setBackground(app.shape(TEAL,16));
            send.setOnClickListener(v -> {
                String content = value(input);
                if (content.isEmpty()) return;
                app.submit(send,() -> app.api().call("POST","/messages",json("recipient_id",person,"body",content)), result -> {
                    input.setText("");
                    JSONObject sent = object(result);
                    renderMessage(app,messages,json("body",content,"created_at",string(sent,"created_at")),true);
                    app.scrollBottom();
                });
            });
        }
        app.remote("/messages?counterpart_id=" + other, data -> {
            List<JSONObject> items = rows(array(data));
            if (items.isEmpty()) app.text(messages,app.studentCopy("هنوز پیامی در این گفتگو ثبت نشده است.","هنوز پیامی نیست؛ می‌تونی گفتگو رو شروع کنی."),13,MUTED,false);
            for (JSONObject entry : items) renderMessage(app,messages,entry,self.equals(string(entry,"sender_id")));
            app.scrollBottom();
            app.load(() -> app.api().call("POST","/messages/" + other + "/read",null), ignored -> app.refreshAlerts(), ignored -> {});
        });
    }

    private static void renderMessage(MainActivity app,LinearLayout list,JSONObject message,boolean own) {
        LinearLayout bubble = app.card(list);
        LinearLayout.LayoutParams size = new LinearLayout.LayoutParams(-1,-2);
        if (own) size.setMarginEnd(app.dp(54)); else size.setMarginStart(app.dp(54));
        size.bottomMargin = app.dp(7);
        bubble.setLayoutParams(size);
        bubble.setBackground(app.shape(own ? 0xffccecff : WHITE,18));
        app.text(bubble,string(message,"body"),15,TEXT_INK,false);
        String time = string(message,"created_at");
        try { time = OffsetDateTime.parse(time).atZoneSameInstant(ZoneId.of("Asia/Tehran"))
            .format(DateTimeFormatter.ofPattern("HH:mm", Locale.ROOT)); }
        catch (RuntimeException ignored) { if (time.length()>=16) time=time.substring(11,16); }
        if (!time.isEmpty()) {
            TextView stamp = app.text(bubble,persian(time)+(own ? message.isNull("read_at") ? "  ✓" : "  ✓✓" : ""),11,TEAL,false);
            stamp.setGravity(Gravity.END);
        }
    }

    private static String role(JSONObject user) {
        switch(string(user,"role")) {
            case "advisor": return "مشاور";
            case "student": return "دانش‌آموز";
            default: return "پشتیبانی";
        }
    }

    private static String initials(String name) {
        String[] parts = name.trim().split(" +");
        if (parts[0].isEmpty()) return "م";
        String first = parts[0].substring(0,1);
        return parts.length == 1 ? first : first + parts[parts.length-1].substring(0,1);
    }
}
