package ir.mahyaad.nativeapp;

import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import org.json.JSONObject;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.*;

final class SchoolExams {
    static String path(String student) { return "/students/"+id(student)+"/school-exams"; }

    static void show(MainActivity app, String student) {
        app.layout("برنامه امتحانات", "تاریخ و نام درس را وارد کنید.", null);
        LinearLayout form=app.card(app.body());
        JSONObject[] date={Planner.date(Planner.calendar())};
        Button pick=app.action(form,"تاریخ امتحان · "+persian(Planner.formatted(date[0])),false,null);
        EditText subject=app.field(form,"نام درس","",TEXT);
        Button add=app.action(form,"ثبت امتحان",true,null);
        LinearLayout list=app.column();
        app.body().addView(list);
        String url=path(student);
        Runnable refresh=new Runnable(){ public void run(){ app.load(()->array(app.api().call("GET",url,null)), exams->{
            list.removeAllViews();
            String selected=Planner.formatted(date[0]);
            for(int pass=0;pass<2;pass++){
                app.text(list,pass==0?"امتحانات این روز":"سایر امتحانات",16,INK,true);
                int count=0;
                for(JSONObject exam:rows(exams)){
                    String day=string(exam,"exam_date");
                    if(selected.equals(day)!=(pass==0))continue;
                    count++;
                    LinearLayout row=app.card(list);
                    String name="امتحان "+string(exam,"subject");
                    app.text(row,name+" · "+persian(day),16,PURPLE,true);
                    Button remove=app.action(row,"حذف امتحان",false,null);
                    remove.setOnClickListener(v->new AppDialog(app).setTitle(name+" حذف شود؟")
                        .setNegativeButton("انصراف",null).setPositiveButton("حذف",(dialog,which)->
                            app.submit(remove,()->app.api().call("DELETE",url+"/"+id(string(exam,"id")),null),
                                ignored->run())).show());
                }
                if(count==0)app.text(list,"امتحانی ثبت نشده است.",14,MUTED,false);
            }
        }); }};
        pick.setOnClickListener(v->Planner.chooseDate(app,date[0],"تاریخ امتحان",next->{
            date[0]=next;
            pick.setText("تاریخ امتحان · "+persian(Planner.formatted(next)));
            refresh.run();
        }));
        add.setOnClickListener(v->{
            String name=value(subject);
            if(name.isEmpty()||name.length()>100){app.toast("نام درس را وارد کنید (حداکثر ۱۰۰ حرف).");return;}
            JSONObject body=json("subject",name,"exam_date",Planner.formatted(date[0]));
            app.submit(add,()->app.api().call("POST",url,body),ignored->{subject.setText("");refresh.run();});
        });
        refresh.run();
    }
}
