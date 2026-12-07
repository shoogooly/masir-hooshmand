package ir.mahyaad.nativeapp;
import android.widget.*;
import android.text.InputType;
import org.json.*;
import java.util.*;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class SchoolEditor {
 static final String[] DAYS={"شنبه","یکشنبه","دوشنبه","سه‌شنبه","چهارشنبه","پنجشنبه","جمعه"};
 final MainActivity app; final JSONObject schedule, extras;
 final List<Runnable> readers=new ArrayList<>();
 SchoolEditor(MainActivity app,JSONObject profile){
  this.app=app; schedule=obj(profile,"school_schedule");extras=obj(profile,"extra_classes");
  for(String day:DAYS) renderDay(day);
 }
 static JSONObject details(JSONObject extras,String day){
  try{return new JSONObject(extras.optString(day+":details"));}catch(Exception e){return json("start","08:00","end","14:00","classes",new JSONArray().put(json("title","","start","","end","")));}
 }
 void renderDay(String name){
  LinearLayout card=app.card(app.body());app.text(card,name,17,PURPLE,true);
  JSONObject data=details(extras,name);
  EditText start=clock(card,"شروع مدرسه",data.optString("start","08:00")),end=clock(card,"پایان مدرسه",data.optString("end","14:00"));
  LinearLayout periods=new LinearLayout(app);periods.setOrientation(1);card.addView(periods);
  List<EditText> lessons=new ArrayList<>();JSONArray original=array(schedule.opt(name));
  for(int i=0;i<Math.max(4,original.length());i++)lessons.add(app.field(periods,"زنگ "+(i+1),original.optString(i),TEXT));
  app.action(card,"افزودن زنگ",false,()->{if(lessons.size()<10)lessons.add(app.field(periods,"زنگ "+(lessons.size()+1),"",TEXT));});
  app.action(card,"کاهش زنگ",false,()->{if(lessons.size()>1){EditText last=lessons.remove(lessons.size()-1);int index=periods.indexOfChild(last);periods.removeViewAt(index);periods.removeViewAt(index-1);}});
  List<EditText[]> classes=new ArrayList<>();LinearLayout container=new LinearLayout(app);container.setOrientation(1);card.addView(container);
  java.util.function.Consumer<JSONObject> add=c->{LinearLayout row=app.card(container);EditText title=app.field(row,"کلاس تقویتی",c.optString("title"),TEXT),a=clock(row,"شروع کلاس",c.optString("start")),b=clock(row,"پایان کلاس",c.optString("end"));EditText[] fields={title,a,b};classes.add(fields);app.action(row,"حذف کلاس",false,()->{if(classes.size()>1){classes.remove(fields);container.removeView(row);}});};
  JSONArray saved=array(data.opt("classes"));if(saved.length()==0)add.accept(new JSONObject());else for(int i=0;i<saved.length();i++)add.accept(saved.optJSONObject(i));
  app.action(card,"افزودن کلاس تقویتی",false,()->{if(classes.size()<10)add.accept(new JSONObject());});
  EditText notes=app.field(card,"توضیحات",extras.optString(name),TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE);
  readers.add(()->{
   try{
    String a=value(start),b=value(end);validate(a,b);
    JSONArray p=new JSONArray(),cs=new JSONArray();for(EditText lesson:lessons)p.put(value(lesson));
    for(EditText[] c:classes){String title=value(c[0]),from=value(c[1]),to=value(c[2]);if(!title.isEmpty()||!from.isEmpty()||!to.isEmpty())validate(from,to);cs.put(json("title",title,"start",from,"end",to));}
    schedule.put(name,p);extras.put(name,value(notes));extras.put(name+":details",json("start",a,"end",b,"classes",cs).toString());
   }catch(JSONException e){throw new IllegalArgumentException(e);}
  });
 }
 EditText clock(LinearLayout parent,String label,String initial){
  EditText field=app.field(parent,label,initial,TEXT);
  field.setFocusable(false);field.setOnClickListener(v->new android.app.TimePickerDialog(app,(picker,h,m)->field.setText(String.format(Locale.US,"%02d:%02d",h,m)),initial.matches("\\d{2}:\\d{2}")?Integer.parseInt(initial.substring(0,2)):8,0,true).show());return field;
 }
 static void validate(String a,String b){if(!a.matches("\\d{2}:\\d{2}")||!b.matches("\\d{2}:\\d{2}")||a.compareTo(b)>=0)throw new IllegalArgumentException("ساعت شروع و پایان را بررسی کنید");}
 void read(){for(Runnable reader:readers)reader.run();}
 static void advisor(MainActivity app,String student){
  app.load(()->app.api().call("GET","/advisors/students/"+student+"/report",null),report->{
   app.layout("برنامه مدرسه","",null);SchoolEditor editor=new SchoolEditor(app,obj((JSONObject)report,"profile"));Button save=app.action(app.body(),"ذخیره برنامه مدرسه",true,null);
   save.setOnClickListener(v->{try{editor.read();}catch(Exception e){app.toast("ساعت‌ها را بررسی کنید");return;}app.submit(save,()->app.api().call("PUT","/advisors/students/"+student+"/school-schedule",json("school_schedule",editor.schedule,"extra_classes",editor.extras)),result->app.toast("ذخیره شد"));});
  });
 }
}
