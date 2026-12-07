package ir.mahyaad.nativeapp;

import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.pdf.PdfRenderer;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.util.Base64;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.time.OffsetDateTime;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.Locale;

import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.id;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class Exams {
    static void show(MainActivity app, JSONObject student) {
        app.layout("آزمون‌ها", student == null ? app.studentCopy("آزمون‌های اختصاص‌یافته","آزمون‌هایی که برات آماده شدن") : string(student, "full_name"), null);
        if (app.advisor() && student!=null)
            app.action(app.body(),"+ ارسال آزمون جدید",true,() -> app.open(() -> ExamForms.create(app,student)));
        else if (!app.advisor())
            app.load(() -> app.api().call("POST","/notifications/exams/read",null),ignored -> {},ignored -> {});
        String filter = student == null ? "" : "?student_id=" + id(string(student, "id"));
        app.remote("/assigned-exams" + filter, data -> {
            JSONArray exams = array(data);
            if (exams.length() == 0) app.empty(app.studentCopy("آزمونی ثبت نشده است.","هنوز آزمونی برات ثبت نشده. وقتی آماده شد، همین‌جا می‌بینیش."));
            for (JSONObject exam : rows(exams)) {
                LinearLayout card = app.card(app.body());
                TextView title=app.text(card, string(exam, "title"), 17, PURPLE, true);
                title.setCompoundDrawablesRelative(NativeDesign.icon("article",PURPLE,app.dp(20)),null,null,null);
                title.setCompoundDrawablePadding(app.dp(8));
                app.text(card,status(app,exam)+"  ·  "+displayDate(string(exam,"created_at")),12,MUTED,false);
                app.showFields(card, exam, "duration_minutes", "مدت پیشنهادی به دقیقه");
                app.action(card, app.studentCopy("مشاهده آزمون","باز کردن آزمون"), false, () -> app.open(() -> detail(app, exam)));
            }
        });
    }

    private static void detail(MainActivity app, JSONObject exam) {
        app.layout(string(exam, "title"), status(app,exam), null);
        LinearLayout details=app.card(app.body());
        app.showFields(details, exam, "instructions", "راهنما", "duration_minutes", "مدت پیشنهادی به دقیقه",
            "elapsed_minutes", "مدت اجرا به دقیقه", "student_notes", "توضیحات دانش‌آموز");
        examTime(app,details,exam,"question_downloaded_at","دانلود دفترچه");
        examTime(app,details,exam,"answer_uploaded_at","تحویل پاسخنامه");
        if(details.getChildCount()==0) app.body().removeView(details);
        String examPath = "/assigned-exams/" + id(string(exam, "id"));
        boolean online=exam.optBoolean("has_online_sheet");
        if (!string(exam,"question_filename").isEmpty()) {
            if(!app.advisor()&&exam.isNull("question_downloaded_at"))
                app.text(app.body(),app.studentCopy("زمان آزمون از اولین دریافت دفترچه محاسبه می‌شود.","زمان آزمون از اولین دریافت دفترچه شروع می‌شه."),13,MUTED,false);
            pdfActions(app,exam,"دفترچه سؤال",examPath+"/question-file");
        }
        if (online)
            app.action(app.body(),app.advisor()?"کلید و نتیجهٔ پاسخنامه آنلاین":app.studentCopy("پاسخنامه آنلاین","پاسخنامهٔ آنلاین من"),true,() -> app.open(() -> OnlineExam.show(app,exam,examPath+"/online-sheet")));
        if (!string(exam,"answer_filename").isEmpty()) pdfActions(app,exam,"پاسخنامهٔ ارسالی",examPath+"/answer-file");
        if (!app.advisor() && !online && exam.isNull("answer_uploaded_at"))
            app.action(app.body(),app.studentCopy("ارسال پاسخنامه PDF","فرستادن پاسخنامه (PDF)"),true,() -> app.open(() -> ExamForms.answer(app,exam,examPath)));
        if (!exam.isNull("analyzed_at")) {
            LinearLayout notes=app.card(app.body());
            app.text(notes,"تحلیل و پیشنهاد مشاور",17,PURPLE,true);
            String analysis=string(exam,"analysis_text");
            app.text(notes,analysis.isEmpty()?app.studentCopy("تحلیل متنی ثبت نشده است.","یادداشت مشاور هنوز نرسیده."):analysis,14,INK,false);
            JSONArray links=array(exam.opt("resource_links"));
            for(int i=0;i<links.length();i++) {
                Uri uri=Uri.parse(links.optString(i));
                if (!ExamForms.webLink(uri)) continue;
                app.action(notes,"منبع آموزشی "+persian(Integer.toString(i+1)),false,() -> {
                    try{app.startActivity(new Intent(Intent.ACTION_VIEW,uri));}
                    catch(RuntimeException unavailable){app.toast("مرورگر در دسترس نیست.");}
                });
            }
            if (!string(exam,"lesson_filename").isEmpty()) pdfActions(app,exam,"درسنامهٔ PDF",examPath+"/lesson-file");
        }
        if(app.advisor()&&!exam.isNull("answer_uploaded_at"))
            app.action(app.body(),exam.isNull("analyzed_at")?"ارسال تحلیل و منابع":"ویرایش تحلیل و منابع",true,
                () -> app.open(() -> ExamForms.analysis(app,exam,examPath)));
    }

    private static void pdfActions(MainActivity app,JSONObject exam,String title,String path) {
        LinearLayout downloads=app.card(app.body());
        app.text(downloads,title,15,PURPLE,true);
        String key=path.endsWith("question-file")?"question_filename":path.endsWith("answer-file")?"answer_filename":"lesson_filename";
        app.text(downloads,string(exam,key),12,MUTED,false);
        Button open=app.action(downloads,"مشاهدهٔ PDF",false,null);
        open.setOnClickListener(v -> app.submit(open,() -> object(app.api().call("GET",path,null)),data -> {
            updateDownloaded(exam,data);
            byte[] pdf=Base64.decode(string(data,"content_base64"),Base64.DEFAULT);
            app.open(() -> displayPdf(app,title,pdf,0));
        }));
        Button download=app.action(downloads,"ذخیرهٔ PDF روی گوشی",false,null);
        download.setOnClickListener(v -> app.pdfDocument(ExamPdf.filename(string(exam,key)), destination ->
            app.submit(download,() -> {
                JSONObject data=object(app.api().call("GET",path,null));
                ExamPdf.save(app,destination,Base64.decode(string(data,"content_base64"),Base64.DEFAULT));
                return string(data,"downloaded_at");
            },time -> {
                if(!time.isEmpty()) updateDownloaded(exam,json("downloaded_at",time));
                app.toast(app.studentCopy("فایل PDF ذخیره شد.","فایل PDF رسید به گوشی‌ت!"));
                if(path.endsWith("question-file"))app.replacePage(() -> detail(app,exam));
            })));
    }

    private static void updateDownloaded(JSONObject exam,JSONObject file) {
        String time=string(file,"downloaded_at");
        if(!time.isEmpty()) {
            try{exam.put("question_downloaded_at",time);}catch(Exception ignored){}
        }
    }

    static void update(JSONObject exam,Object response) {
        JSONObject data=object(response);
        if (!string(exam,"id").equals(string(data,"id"))) return;
        java.util.Iterator<String> keys=data.keys();
        while(keys.hasNext()){String key=keys.next();try{exam.put(key,data.get(key));}catch(Exception ignored){}}
    }

    private static String status(MainActivity app,JSONObject exam) {
        if (!exam.isNull("analyzed_at")) return "تحلیل‌شده";
        if (!exam.isNull("answer_uploaded_at")) return app.studentCopy("پاسخ تحویل شد","جوابت رسید!");
        if (!exam.isNull("question_downloaded_at")) return "دفترچه دریافت شد";
        return app.studentCopy("در انتظار پاسخ","نوبت جواب توئه");
    }

    private static void examTime(MainActivity app,LinearLayout view,JSONObject exam,String key,String title) {
        String value=string(exam,key);
        if(!value.isEmpty())app.text(view,title+"  ·  "+displayDate(value),13,MUTED,false);
    }

    static long timestamp(String value) {
        try {return OffsetDateTime.parse(value).toInstant().toEpochMilli();}
        catch(RuntimeException noOffset) {
            try{return LocalDateTime.parse(value).toInstant(ZoneOffset.UTC).toEpochMilli();}
            catch(RuntimeException invalid){return 0;}
        }
    }

    private static String displayDate(String value) {
        long time=timestamp(value);
        if(time==0)return "";
        android.icu.util.Calendar date=android.icu.util.Calendar.getInstance(
            android.icu.util.TimeZone.getTimeZone("Asia/Tehran"),new android.icu.util.ULocale("fa_IR@calendar=persian"));
        date.setTimeInMillis(time);
        return persian(String.format(Locale.ROOT,"%04d/%02d/%02d  ·  %02d:%02d",
            date.get(1),date.get(2)+1,date.get(5),date.get(11),date.get(12)));
    }

    private static void displayPdf(MainActivity app, String title, byte[] pdf, int index) {
        app.layout(title, "صفحه " + persian(Integer.toString(index + 1)), null);
        int width = Math.min(1400, Math.max(400, app.getResources().getDisplayMetrics().widthPixels));
        app.load(() -> render(app, pdf, index, width), result -> {
            ImageView image = new ImageView(app);
            image.setAdjustViewBounds(true);
            image.setImageBitmap(result.bitmap);
            image.setContentDescription(title);
            app.body().addView(image, new LinearLayout.LayoutParams(-1, -2));
            if (index > 0) app.action(app.body(), app.studentCopy("صفحه قبل","برگ قبلی"), false, () -> app.replacePage(() -> displayPdf(app, title, pdf, index - 1)));
            if (index + 1 < result.pages) app.action(app.body(), app.studentCopy("صفحه بعد","برگ بعدی"), true, () -> app.replacePage(() -> displayPdf(app, title, pdf, index + 1)));
        });
    }

    private static Page render(MainActivity app, byte[] pdf, int index, int width) throws Exception {
        File temp = File.createTempFile("exam-", ".pdf", app.getCacheDir());
        try {
            try (FileOutputStream stream = new FileOutputStream(temp)) { stream.write(pdf); }
            try (ParcelFileDescriptor fd = ParcelFileDescriptor.open(temp, ParcelFileDescriptor.MODE_READ_ONLY);
                 PdfRenderer renderer = new PdfRenderer(fd);
                 PdfRenderer.Page page = renderer.openPage(index)) {
                int height = Math.min(2200, Math.max(1, width * page.getHeight() / page.getWidth()));
                Bitmap bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888);
                bitmap.eraseColor(Color.WHITE);
                page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
                return new Page(bitmap, renderer.getPageCount());
            }
        } finally {
            temp.delete();
        }
    }

    private static final class Page {
        final Bitmap bitmap;
        final int pages;
        Page(Bitmap bitmap, int pages) { this.bitmap = bitmap; this.pages = pages; }
    }
}
