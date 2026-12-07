package ir.mahyaad.nativeapp;

import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.util.Base64;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.IOException;
import java.util.Locale;
import org.json.JSONObject;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class ExamPdf {
    private static final int LIMIT = 15 * 1024 * 1024;
    final Uri uri;
    final String name;

    ExamPdf(MainActivity app,Uri uri) {
        this.uri=uri;
        String title=null;
        try (Cursor cursor=app.getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)) {
            if (cursor!=null && cursor.moveToFirst()) title=cursor.getString(0);
        } catch (RuntimeException unavailable) { /* Generic display name is still usable. */ }
        name=filename(title);
    }

    JSONObject payload(MainActivity app) throws Exception {
        try (InputStream input=app.getContentResolver().openInputStream(uri);
             ByteArrayOutputStream data=new ByteArrayOutputStream()) {
            if (input==null) throw invalid("دسترسی به فایل ممکن نیست. دوباره آن را انتخاب کنید.");
            byte[] chunks=new byte[16384];
            for(int n;(n=input.read(chunks))!=-1;) {
                if(data.size()+n>LIMIT) throw invalid("حجم فایل PDF نباید بیشتر از ۱۵ مگابایت باشد.");
                data.write(chunks,0,n);
            }
            byte[] bytes=data.toByteArray();
            if(bytes.length<6 || bytes[0]!='%' || bytes[1]!='P' || bytes[2]!='D' || bytes[3]!='F')
                throw invalid("فایل انتخاب‌شده PDF معتبر نیست.");
            return json("filename",name,"content_type","application/pdf","content_base64",Base64.encodeToString(bytes,Base64.NO_WRAP));
        } catch (IOException | SecurityException cannotRead) {
            throw invalid("دسترسی به فایل ممکن نیست. دوباره آن را انتخاب کنید.");
        }
    }

    static void save(MainActivity app,Uri output,byte[] bytes) throws IOException {
        try (OutputStream stream=app.getContentResolver().openOutputStream(output)) {
            if (stream==null) throw new IOException("Unable to open the document");
            stream.write(bytes);
        }
    }

    static String filename(String value) {
        String clean=value==null?"":value.replace('/','_').replace('\\','_').replaceAll("\\p{Cntrl}","_").trim();
        if (clean.isEmpty()) return "mahyaad.pdf";
        if (clean.length()>245) clean=clean.substring(0,245);
        return clean.toLowerCase(Locale.ROOT).endsWith(".pdf")?clean:clean+".pdf";
    }

    private static MahyaadApi.ApiError invalid(String message) { return new MahyaadApi.ApiError(422,message); }
}
