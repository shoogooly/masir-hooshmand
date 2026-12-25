package ir.mahyaad.nativeapp;

import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebResourceError;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import java.io.ByteArrayInputStream;
import java.io.OutputStream;
import org.json.JSONObject;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class PlanDocuments {
    static final String ORIGIN="https://mahyaad-pdf.invalid";

    static void offer(MainActivity app,android.widget.LinearLayout panel,JSONObject plan,JSONObject reports,String student) {
        if(reports!=null) {
            add(app,panel,plan,reports,student,false,"دانلود PDF گزارش کار");
        } else {
            add(app,panel,plan,null,student,true,app.studentCopy("دانلود PDF رنگی برنامه","دانلود برنامهٔ رنگی (PDF)"));
            add(app,panel,plan,null,student,false,app.studentCopy("دانلود PDF سیاه‌وسفید","دانلود برنامهٔ سیاه‌وسفید (PDF)"));
        }
    }

    private static void add(MainActivity app,android.widget.LinearLayout panel,JSONObject plan,JSONObject reports,
                            String student,boolean color,String label) {
        Button button=app.action(panel,label,reports==null && color,null);
        button.setOnClickListener(v -> {
            String filename=(reports!=null ? "گزارش-" : color ? "برنامه-رنگی-" : "برنامه-ساده-")+
                string(plan,"week_label").replaceAll("[/\\\\:*?\"<>|]","-")+".pdf";
            app.submit(button, () -> {
                String advisor=!app.advisor() && reports==null
                    ? string(object(app.api().call("GET","/students/advisor",null)),"full_name") : app.userName();
                return json("plan",plan,"reports",reports,"student",student,"advisor",advisor,"colored",color);
            }, payload -> new Renderer(app,button,filename,payload).start());
        });
    }

    static WebResourceResponse localAsset(MainActivity app,WebResourceRequest request) {
        Uri url=request.getUrl();
        String path=url.getPath();
        if("https".equals(url.getScheme()) && "mahyaad-pdf.invalid".equals(url.getHost()) &&
            path!=null && !path.contains("..")) {
            String mime=path.endsWith(".js") ? "text/javascript" : path.endsWith(".css") ? "text/css" :
                path.endsWith(".png") ? "image/png" : path.endsWith(".ttf") ? "font/ttf" : "text/html";
            String encoding=mime.startsWith("text/") ? "UTF-8" : null;
            try { return new WebResourceResponse(mime,encoding,app.getAssets().open("pdf"+path)); }
            catch(java.io.IOException missing) { /* Return a local failure below. */ }
        }
        return new WebResourceResponse("text/plain","UTF-8",404,"Not found",null,new ByteArrayInputStream(new byte[0]));
    }

    private static final class Renderer {
        final MainActivity app;
        final Button trigger;
        final String filename;
        final JSONObject data;
        final Handler handler=new Handler(Looper.getMainLooper());
        final Runnable timeout=() -> finish(null);
        WebView web;
        CharSequence originalLabel;

        Renderer(MainActivity app,Button trigger,String filename,JSONObject data) {
            this.app=app;this.trigger=trigger;this.filename=filename;this.data=data;
        }

        void start() {
            originalLabel=trigger.getText();
            trigger.setText("در حال آماده‌کردن PDF…");
            trigger.setEnabled(false);
            web=new WebView(app);
            web.setAlpha(0f);
            app.body().addView(web,new android.widget.LinearLayout.LayoutParams(-1,1));
            web.getSettings().setJavaScriptEnabled(true);
            web.getSettings().setAllowFileAccess(false);
            web.getSettings().setAllowContentAccess(false);
            web.getSettings().setUseWideViewPort(true);
            web.addJavascriptInterface(this,"PdfHost");
            web.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest request) { return true; }
                @Override public void onReceivedError(WebView view,WebResourceRequest request,WebResourceError error) {
                    if(request.isForMainFrame()) finish(null);
                }
                @Override public void onReceivedHttpError(WebView view,WebResourceRequest request,WebResourceResponse response) {
                    if(request.isForMainFrame()) finish(null);
                }
                @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest request) {
                    return localAsset(app,request);
                }
            });
            handler.postDelayed(timeout,90000);
            web.loadUrl(ORIGIN+"/android-pdf.html");
        }

        @JavascriptInterface public void ready() {
            handler.post(() -> {
                if(web!=null) web.evaluateJavascript("window.renderAndroidPdf("+data+")",null);
            });
        }
        @JavascriptInterface public void complete(String encoded) { handler.post(() -> finish(encoded)); }
        @JavascriptInterface public void fail() { handler.post(() -> finish(null)); }

        void finish(String encoded) {
            if(web==null) return;
            handler.removeCallbacks(timeout);
            if(web.getParent() instanceof android.view.ViewGroup)
                ((android.view.ViewGroup)web.getParent()).removeView(web);
            web.destroy();
            web=null;
            trigger.setEnabled(true);
            trigger.setText(originalLabel);
            if(app.isDestroyed() || !trigger.isAttachedToWindow()) return;
            if(encoded==null) { app.toast(app.studentCopy("ساخت PDF ناموفق بود. دوباره تلاش کنید.","فایل PDF آماده نشد. دوباره تلاش کن.")); return; }
            app.pdfDocument(filename,destination -> app.submit(trigger,() -> {
                byte[] bytes=Base64.decode(encoded,Base64.DEFAULT);
                if(bytes.length<5 || bytes[0]!='%' || bytes[1]!='P' || bytes[2]!='D' || bytes[3]!='F')
                    throw new java.io.IOException("Invalid PDF");
                try(OutputStream out=app.getContentResolver().openOutputStream(destination,"wt")) {
                    if(out==null) throw new java.io.IOException("No document stream");
                    out.write(bytes);
                }
                return null;
            }, ignored -> app.toast(app.studentCopy("فایل PDF ذخیره شد.","فایل PDF رسید به گوشی‌ت!"))));
        }
    }
}
