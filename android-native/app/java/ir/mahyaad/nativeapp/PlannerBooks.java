package ir.mahyaad.nativeapp;

import android.app.Dialog;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.view.Window;
import org.json.JSONArray;
import org.json.JSONObject;

import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.id;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

/** The picker and PDF use the same local-only asset origin. */
final class PlannerBooks {
    static void show(MainActivity app,String student,JSONObject range,String subject,String title,
                     MainActivity.Result<JSONObject> save) {
        app.load(() -> {
            String key=id(student);
            JSONArray books=array(app.api().call("GET","/advisors/students/"+key+"/books",null));
            JSONArray topics=array(app.api().call("GET","/students/"+key+"/planner-topics",null));
            String grade=topics.length()>0 ? string(topics.getJSONObject(0),"grade") : "";
            if(grade.isEmpty()){
                JSONObject report=object(app.api().call("GET","/advisors/students/"+key+"/report",null));
                grade=string(obj(report,"profile"),"grade");
            }
            boolean lower=grade.equals("هفتم")||grade.equals("هشتم")||grade.equals("نهم");
            JSONArray grades=new JSONArray(lower ? new String[]{"هفتم","هشتم","نهم"} :
                new String[]{"دهم","یازدهم","دوازدهم"});
            JSONObject item=new JSONObject(range.toString());
            item.put("title",title);
            return json("item",item,"subject",subject,"grades",grades,"books",books,"topics",topics);
        }, data -> open(app,data,save));
    }

    private static void open(MainActivity app,JSONObject data,MainActivity.Result<JSONObject> save) {
        Dialog dialog=new Dialog(app){
            @Override public void onBackPressed(){
                WebView web=findViewById(android.R.id.custom);
                if(web==null) dismiss();
                else web.evaluateJavascript("typeof window.bookBack==='function' && window.bookBack()",
                    result -> { if(!"true".equals(result)) dismiss(); });
            }
        };
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
        WebView web=new WebView(app);
        web.setId(android.R.id.custom);
        web.setBackgroundColor(Color.TRANSPARENT);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.addJavascriptInterface(new Object(){
            @JavascriptInterface public void ready(){
                app.runOnUiThread(() -> {
                    if(dialog.isShowing()) web.evaluateJavascript("window.showPlannerBooks("+data+")",null);
                });
            }
            @JavascriptInterface public void cancel(){ app.runOnUiThread(dialog::dismiss); }
            @JavascriptInterface public void complete(String result){
                app.runOnUiThread(() -> {
                    if(!dialog.isShowing()) return;
                    dialog.dismiss();
                    try { save.use(new JSONObject(result)); }
                    catch(org.json.JSONException error){ app.toast("ثبت انتخاب کتاب انجام نشد."); }
                });
            }
        },"BooksHost");
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest request){return true;}
            @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest request){
                return PlanDocuments.localAsset(app,request);
            }
        });
        dialog.setContentView(web);
        dialog.setOnDismissListener(ignored -> {
            web.removeJavascriptInterface("BooksHost");
            web.destroy();
        });
        dialog.show();
        dialog.getWindow().setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
        dialog.getWindow().setLayout(-1,-1);
        dialog.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        web.loadUrl(PlanDocuments.ORIGIN+"/android-books.html");
    }
}
