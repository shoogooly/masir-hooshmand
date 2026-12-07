package ir.mahyaad.nativeapp;

import android.os.SystemClock;
import android.text.InputFilter;
import android.text.InputType;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONObject;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class PasswordRecovery {
    private static final String REQUEST="/auth/password-recovery/request";
    private static final String COMPLETE="/auth/password-recovery/complete";
    private static final int PASSWORD=InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD;

    static void show(MainActivity app,String initialPhone) {
        app.layout("فراموشی رمز عبور","با شمارهٔ ثبت‌شده، دسترسی به حسابت را بازیابی کن.",null);
        LinearLayout form=app.card(app.body());
        EditText phone=app.field(form,"شماره موبایل ثبت‌شده",initialPhone,InputType.TYPE_CLASS_PHONE);
        phone.setAutofillHints(View.AUTOFILL_HINT_PHONE);
        phone.setTextDirection(View.TEXT_DIRECTION_LTR);
        TextView message=app.text(form,"",14,MUTED,false);
        message.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        Button request=app.action(form,"دریافت کد پیامکی",true,null);
        LinearLayout verification=app.column();
        form.addView(verification);
        verification.setVisibility(View.GONE);
        EditText code=app.field(verification,"کد ۶ رقمی پیامک","",NUMBER);
        code.setAutofillHints("smsOTPCode");
        code.setFilters(new InputFilter[]{new InputFilter.LengthFilter(6)});
        code.setTextDirection(View.TEXT_DIRECTION_LTR);
        EditText password=app.field(verification,"رمز جدید","",PASSWORD);
        EditText confirm=app.field(verification,"تکرار رمز جدید","",PASSWORD);
        password.setAutofillHints("newPassword");
        confirm.setAutofillHints("newPassword");
        code.setSaveEnabled(false);
        password.setSaveEnabled(false);
        confirm.setSaveEnabled(false);
        app.text(verification,"رمز جدید حداقل ۸ نویسه باشد. بعد از تغییر رمز، با رمز جدید در سایت و اپ وارد شو.",13,MUTED,false);
        Button complete=app.action(verification,"تأیید کد و ثبت رمز جدید",true,null);
        JSONObject[] challenge={null};
        long[] retryAt={0};
        boolean[] busy={false};

        Runnable update=new Runnable() {
            public void run() {
                if(!request.isAttachedToWindow()) return;
                long seconds=Math.max(0,(retryAt[0]-SystemClock.elapsedRealtime()+999)/1000);
                request.setEnabled(!busy[0] && seconds==0);
                complete.setEnabled(!busy[0]);
                request.setText(busy[0] ? "کمی صبر کن…" : seconds>0
                    ? "دریافت دوباره پس از "+persian(Long.toString(seconds))+" ثانیه"
                    : challenge[0]==null ? "دریافت کد پیامکی" : "دریافت دوبارهٔ کد");
                request.removeCallbacks(this);
                if(seconds>0) request.postDelayed(this,1000);
            }
        };
        request.setOnClickListener(v -> {
            String number=latin(value(phone));
            if(!number.matches("09[0-9]{9}")) { phone.setError("شماره موبایل را با ۰۹ و ۱۱ رقم وارد کن."); return; }
            busy[0]=true;
            message.setText("");
            update.run();
            app.load(() -> object(app.api().call("POST",REQUEST,json("phone",number))), result -> {
                busy[0]=false;
                if(string(result,"challenge_id").isEmpty()) {
                    error(message,"کد بازیابی آماده نشد. دوباره تلاش کن.");
                    update.run();
                    return;
                }
                challenge[0]=result;
                retryAt[0]=SystemClock.elapsedRealtime()+Math.max(0,result.optInt("retry_after",60))*1000L;
                phone.setEnabled(false);
                verification.setVisibility(View.VISIBLE);
                code.setText("");
                code.requestFocus();
                message.setTextColor(MUTED);
                String demo=string(result,"dev_code");
                message.setText(demo.isEmpty() ? string(result,"message") : "حالت آزمایشی، بدون پیامک. کد: "+persian(demo));
                update.run();
            }, failure -> {
                busy[0]=false;
                if(failure instanceof MahyaadApi.ApiError && ((MahyaadApi.ApiError)failure).status==429)
                    retryAt[0]=SystemClock.elapsedRealtime()+60000;
                error(message,failure);
                update.run();
            });
        });
        complete.setOnClickListener(v -> {
            String digits=latin(value(code));
            String secret=password.getText().toString();
            if(!digits.matches("[0-9]{6}")) { code.setError("کد باید ۶ رقم باشد."); return; }
            int length=secret.codePointCount(0,secret.length());
            if(length<8 || length>128) { password.setError("رمز باید ۸ تا ۱۲۸ نویسه باشد."); return; }
            if(!secret.contentEquals(confirm.getText())) { confirm.setError("رمز جدید و تکرار آن یکسان نیستند."); return; }
            String id=string(challenge[0],"challenge_id");
            busy[0]=true;
            update.run();
            app.load(() -> app.api().call("POST",COMPLETE,json("challenge_id",id,
                "code",digits,"password",secret,"password_confirm",secret)), ignored -> {
                code.setText("");
                password.setText("");
                confirm.setText("");
                app.toast("رمز عوض شد. با رمز جدید وارد شو.");
                app.onBackPressed();
            }, failure -> {
                busy[0]=false;
                error(message,failure);
                app.toast(message.getText().toString());
                update.run();
            });
        });
    }

    private static void error(TextView message,Exception failure) {
        error(message,failure instanceof MahyaadApi.ApiError ? failure.getMessage()
            : "ارتباط با مهیاد برقرار نشد. اینترنت را بررسی کن و دوباره تلاش کن.");
    }

    private static void error(TextView message,String text) {
        message.setTextColor(0xffaf2140);
        message.setText(text);
    }
}
