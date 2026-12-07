package ir.mahyaad.app;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.util.Base64;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private static final String HOME = "https://mahyaad.ir/";
    private static final int PICK_FILE = 41;
    private static final int SAVE_FILE = 42;
    private static final int MAX_DOWNLOAD = 32 * 1024 * 1024;
    private static final int BLOB_CHUNK = 64 * 1024;
    private static final int NAVY = Color.rgb(12, 18, 53);
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private WebView web;
    private View error;
    private ProgressBar progress;
    private ValueCallback<Uri[]> fileCallback;
    private PendingDownload download;
    private boolean paymentReturn;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(NAVY);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((view, insets) -> {
                Insets edges = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                Insets keyboard = insets.getInsets(WindowInsets.Type.ime());
                view.setPadding(edges.left, edges.top, edges.right, Math.max(edges.bottom, keyboard.bottom));
                return insets;
            });
        }
        web = new WebView(this);
        web.setBackgroundColor(NAVY);
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
        progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progress.setMax(100);
        root.addView(progress, new FrameLayout.LayoutParams(-1, dp(3), Gravity.TOP));
        error = createErrorPanel();
        root.addView(error, new FrameLayout.LayoutParams(-1, -1));
        error.setVisibility(View.GONE);
        setContentView(root);
        configureWeb();
        if (state == null || web.restoreState(state) == null) web.loadUrl(HOME);
    }

    private View createErrorPanel() {
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER);
        panel.setPadding(dp(24), dp(24), dp(24), dp(24));
        panel.setBackgroundColor(NAVY);
        TextView heading = new TextView(this);
        heading.setText("مهیاد");
        heading.setTextSize(32);
        heading.setTextColor(Color.WHITE);
        panel.addView(heading);
        TextView detail = new TextView(this);
        detail.setText("ارتباط با مهیاد برقرار نشد. اینترنت را بررسی کنید.");
        detail.setTextSize(16);
        detail.setTextColor(Color.rgb(221, 214, 254));
        detail.setGravity(Gravity.CENTER);
        detail.setPadding(0, dp(12), 0, dp(16));
        panel.addView(detail);
        Button retry = new Button(this);
        retry.setText("تلاش دوباره");
        retry.setOnClickListener(v -> {
            error.setVisibility(View.GONE);
            if (isSite(web.getUrl())) web.reload(); else web.loadUrl(HOME);
        });
        panel.addView(retry);
        return panel;
    }

    private void configureWeb() {
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSafeBrowsingEnabled(true);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        CookieManager cookies = CookieManager.getInstance();
        cookies.setAcceptCookie(true);
        cookies.setAcceptThirdPartyCookies(web, false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                if (isSite(url.toString())) return false;
                if (request.isForMainFrame() && ("https".equals(url.getScheme()) || "tel".equals(url.getScheme())
                        || "mailto".equals(url.getScheme()))) {
                    if (isPayment(url) || request.hasGesture()) openExternal(url);
                }
                return true;
            }

            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError failure) {
                if (request.isForMainFrame()) {
                    progress.setVisibility(View.GONE);
                    error.setVisibility(View.VISIBLE);
                }
            }

            @Override public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
                if (request.isForMainFrame() && response.getStatusCode() >= 500) {
                    progress.setVisibility(View.GONE);
                    error.setVisibility(View.VISIBLE);
                }
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public void onProgressChanged(WebView view, int value) {
                progress.setProgress(value);
                progress.setVisibility(value < 100 && error.getVisibility() != View.VISIBLE ? View.VISIBLE : View.GONE);
            }

            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                                        FileChooserParams params) {
                if (!isSite(view.getUrl()) || download != null) {
                    callback.onReceiveValue(null);
                    return true;
                }
                finishFilePicker(null);
                fileCallback = callback;
                Intent picker = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                picker.addCategory(Intent.CATEGORY_OPENABLE);
                picker.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                ArrayList<String> types = new ArrayList<>();
                for (String item : params.getAcceptTypes()) {
                    for (String type : item.split(",")) {
                        String mime = type.trim();
                        if (mime.endsWith(".pdf")) mime = "application/pdf";
                        if (mime.matches("[a-zA-Z0-9.+-]+/[a-zA-Z0-9.+*-]+")) types.add(mime);
                    }
                }
                picker.setType(types.size() == 1 ? types.get(0) : "*/*");
                if (types.size() > 1) picker.putExtra(Intent.EXTRA_MIME_TYPES, types.toArray(new String[0]));
                try { startActivityForResult(picker, PICK_FILE); }
                catch (RuntimeException e) { finishFilePicker(null); message("انتخاب فایل در این دستگاه در دسترس نیست."); }
                return true;
            }
        });
        web.setDownloadListener((url, agent, disposition, mime, size) -> {
            if (!isSite(web.getUrl()) || download != null || fileCallback != null) return;
            boolean blob = url.startsWith("blob:");
            if (!isSite(blob ? url.substring(5) : url) || size > MAX_DOWNLOAD) {
                message("دریافت این فایل در مهیاد مجاز نیست.");
                return;
            }
            String actualMime = mime != null && mime.contains("/") ? mime.split(";")[0] : "application/octet-stream";
            String name = safeFilename(URLUtil.guessFileName(url, disposition, actualMime));
            if (blob && (name.equals("downloadfile.bin") || name.endsWith(".bin"))) name = "مهیاد.pdf";
            download = new PendingDownload(url, agent, name, actualMime);
            if (blob) readBlob(download); else chooseDestination(download);
        });
    }

    private static boolean isSite(String value) {
        if (value == null) return false;
        Uri uri = Uri.parse(value);
        return "https".equals(uri.getScheme()) && uri.getUserInfo() == null
                && (uri.getPort() == -1 || uri.getPort() == 443)
                && ("mahyaad.ir".equalsIgnoreCase(uri.getHost()) || "www.mahyaad.ir".equalsIgnoreCase(uri.getHost()));
    }

    private static boolean isPayment(Uri uri) {
        String host = uri.getHost();
        if (!"https".equals(uri.getScheme()) || host == null || uri.getUserInfo() != null
                || (uri.getPort() != -1 && uri.getPort() != 443)) return false;
        host = host.toLowerCase(Locale.ROOT);
        return host.equals("zarinpal.com") || host.endsWith(".zarinpal.com")
                || host.equals("shaparak.ir") || host.endsWith(".shaparak.ir");
    }

    private void openExternal(Uri uri) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE));
            paymentReturn = isPayment(uri);
        } catch (RuntimeException e) { message("برنامه‌ای برای باز کردن این پیوند پیدا نشد."); }
    }

    private void readBlob(PendingDownload item) {
        String key = JSONObject.quote("mahyaad_" + UUID.randomUUID().toString().replace("-", ""));
        item.blobKey = key;
        String originCheck = "if(location.protocol!=='https:'||!['mahyaad.ir','www.mahyaad.ir'].includes(location.hostname))return;";
        String script = "(async()=>{" + originCheck + "const k=" + key + ";window[k]=false;try{"
                + "const b=await(await fetch(" + JSONObject.quote(item.url) + ")).blob();"
                + "if(b.size>" + MAX_DOWNLOAD + ")throw Error();const reader=new FileReader();"
                + "reader.onload=()=>window[k]=reader.result.split(',')[1];"
                + "reader.onerror=()=>window[k]=-1;reader.readAsDataURL(b);"
                + "}catch(e){window[k]=-1;}})()";
        web.evaluateJavascript(script, ignored -> pollBlob(item, 0));
    }

    private void pollBlob(PendingDownload item, int attempt) {
        if (download != item) return;
        if (!isSite(web.getUrl()) || attempt >= 60) { failDownload(item); return; }
        web.evaluateJavascript("(function(){const v=window[" + item.blobKey
                + "];return typeof v==='string'?v.length:(v===-1?-1:0)})()", result -> {
            if (download != item) return;
            int length;
            try { length = Integer.parseInt(result); }
            catch (RuntimeException e) { failDownload(item); return; }
            if (length < 0 || length > (MAX_DOWNLOAD + 2L) / 3 * 4) { failDownload(item); return; }
            if (length == 0) web.postDelayed(() -> pollBlob(item, attempt + 1), 200);
            else readBlobChunk(item, new ByteArrayOutputStream(Math.min(MAX_DOWNLOAD, length * 3 / 4)), 0, length);
        });
    }

    private void readBlobChunk(PendingDownload item, ByteArrayOutputStream stream, int offset, int length) {
        if (download != item) return;
        if (!isSite(web.getUrl())) { failDownload(item); return; }
        if (offset >= length) {
            item.bytes = stream.toByteArray();
            clearBlob(item);
            chooseDestination(item);
            return;
        }
        int end = Math.min(offset + BLOB_CHUNK, length);
        web.evaluateJavascript("(function(){const s=window[" + item.blobKey
                + "];return typeof s==='string'?s.slice(" + offset + "," + end + "):null})()", result -> {
            if (download != item) return;
            try {
                String part = new JSONArray("[" + result + "]").getString(0);
                if (part.length() != end - offset) throw new IllegalArgumentException();
                byte[] bytes = Base64.decode(part, Base64.NO_WRAP);
                if ((long) stream.size() + bytes.length > MAX_DOWNLOAD) throw new IllegalArgumentException();
                stream.write(bytes, 0, bytes.length);
                readBlobChunk(item, stream, end, length);
            } catch (JSONException | IllegalArgumentException e) { failDownload(item); }
        });
    }

    private void clearBlob(PendingDownload item) {
        if (item.blobKey != null && isSite(web.getUrl())) web.evaluateJavascript("delete window[" + item.blobKey + "]", null);
    }

    private void chooseDestination(PendingDownload item) {
        Intent destination = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        destination.addCategory(Intent.CATEGORY_OPENABLE);
        destination.setType(item.name.endsWith(".pdf") ? "application/pdf" : item.mime);
        destination.putExtra(Intent.EXTRA_TITLE, item.name);
        try { startActivityForResult(destination, SAVE_FILE); }
        catch (RuntimeException e) { failDownload(item); }
    }

    private void save(PendingDownload item, Uri target) {
        if (!safeDocument(target)) { failDownload(item); return; }
        String cookies = item.bytes == null ? CookieManager.getInstance().getCookie(item.url) : null;
        io.execute(() -> {
            HttpURLConnection connection = null;
            boolean success = false;
            try (OutputStream output = getContentResolver().openOutputStream(target, "wt")) {
                if (output == null) throw new IOException();
                if (item.bytes != null) output.write(item.bytes);
                else {
                    connection = (HttpURLConnection) new URL(item.url).openConnection();
                    connection.setInstanceFollowRedirects(false);
                    connection.setConnectTimeout(15000);
                    connection.setReadTimeout(30000);
                    if (item.agent != null) connection.setRequestProperty("User-Agent", item.agent);
                    if (cookies != null) connection.setRequestProperty("Cookie", cookies);
                    if (connection.getResponseCode() != 200 || connection.getContentLengthLong() > MAX_DOWNLOAD)
                        throw new IOException();
                    try (InputStream input = connection.getInputStream()) {
                        byte[] buffer = new byte[16384];
                        long total = 0;
                        for (int count; (count = input.read(buffer)) != -1;) {
                            total += count;
                            if (total > MAX_DOWNLOAD) throw new IOException();
                            output.write(buffer, 0, count);
                        }
                    }
                }
                output.flush();
                success = true;
            } catch (IOException | RuntimeException e) {
                success = false;
                try { DocumentsContract.deleteDocument(getContentResolver(), target); }
                catch (Exception ignored) { }
            } finally { if (connection != null) connection.disconnect(); }
            boolean saved = success;
            runOnUiThread(() -> {
                if (download == item) download = null;
                if (!isDestroyed()) message(saved ? "فایل ذخیره شد." : "ذخیرهٔ فایل انجام نشد.");
            });
        });
    }

    private static String safeFilename(String name) {
        return name.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "-");
    }

    private static boolean safeDocument(Uri uri) {
        return uri != null && "content".equals(uri.getScheme());
    }

    private void failDownload(PendingDownload item) {
        clearBlob(item);
        if (download == item) download = null;
        message("دریافت فایل انجام نشد. دوباره تلاش کنید.");
    }

    private void finishFilePicker(Uri[] result) {
        if (fileCallback != null) {
            ValueCallback<Uri[]> callback = fileCallback;
            fileCallback = null;
            callback.onReceiveValue(result);
        }
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == PICK_FILE) {
            ArrayList<Uri> uris = new ArrayList<>();
            if (result == RESULT_OK && data != null && isSite(web.getUrl())) {
                if (data.getClipData() != null) {
                    for (int i = 0; i < data.getClipData().getItemCount(); i++) {
                        Uri uri = data.getClipData().getItemAt(i).getUri();
                        if (safeDocument(uri)) uris.add(uri);
                    }
                } else if (safeDocument(data.getData())) uris.add(data.getData());
            }
            finishFilePicker(uris.isEmpty() ? null : uris.toArray(new Uri[0]));
        } else if (request == SAVE_FILE && download != null) {
            if (result == RESULT_OK && data != null) save(download, data.getData()); else download = null;
        }
    }

    @Override protected void onResume() {
        super.onResume();
        if (paymentReturn && isSite(web.getUrl())) {
            paymentReturn = false;
            web.reload();
        }
    }

    @Override protected void onPause() {
        CookieManager.getInstance().flush();
        super.onPause();
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        web.saveState(state);
        super.onSaveInstanceState(state);
    }

    @Override public void onBackPressed() {
        if (error.getVisibility() == View.VISIBLE && web.canGoBack()) error.setVisibility(View.GONE);
        if (web.canGoBack()) web.goBack(); else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        finishFilePicker(null);
        download = null;
        io.shutdown();
        ((FrameLayout) web.getParent()).removeView(web);
        web.destroy();
        super.onDestroy();
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private void message(String text) { Toast.makeText(this, text, Toast.LENGTH_SHORT).show(); }

    private static final class PendingDownload {
        final String url, agent, name, mime;
        String blobKey;
        byte[] bytes;

        PendingDownload(String url, String agent, String name, String mime) {
            this.url = url;
            this.agent = agent;
            this.name = name;
            this.mime = mime;
        }
    }
}
