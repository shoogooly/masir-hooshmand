package ir.mahyaad.nativeapp;

import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.InsetDrawable;
import android.view.Gravity;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.SeekBar;
import android.widget.TextView;
import java.util.Locale;
import org.json.JSONObject;
import static ir.mahyaad.nativeapp.MainActivity.*;
import static ir.mahyaad.nativeapp.MahyaadApi.json;

final class BlockColorPicker {
    private final MainActivity app;
    private final String title, subject;
    private final float[] hsv=new float[3];
    private final SeekBar[] sliders=new SeekBar[3];
    private boolean automatic, dark, updating;
    private TextView preview;
    private Button tone, reset;

    private BlockColorPicker(MainActivity app,JSONObject block) {
        this.app=app;
        title=string(block,"title");
        subject=string(block,"subject");
        String override=string(block,"color");
        automatic=!SubjectPalette.valid(override);
        dark=SubjectPalette.dark(override);
        Color.colorToHSV(SubjectPalette.base(block),hsv);
    }

    static void show(MainActivity app,JSONObject block,MainActivity.Result<String> apply) {
        new BlockColorPicker(app,block).show(apply);
    }

    private void show(MainActivity.Result<String> apply) {
        EdgeStretch.Page scroll=new EdgeStretch.Page(app);
        LinearLayout form=app.column();
        form.setPadding(app.dp(14),app.dp(8),app.dp(14),app.dp(8));
        scroll.addView(form);
        preview=app.text(form,title.isEmpty() ? "پیش‌نمایش بازه" : title,16,INK,true);
        preview.setGravity(Gravity.CENTER);
        preview.setPadding(app.dp(10),app.dp(9),app.dp(10),app.dp(9));
        preview.setMaxLines(3);

        tone=app.action(form,"",false,() -> { dark=!dark; refresh(); });
        reset=app.action(form,"رنگ خودکار درس",false,() -> {
            automatic=true;
            dark=false;
            Color.colorToHSV(SubjectPalette.base(json("title",title,"subject",subject)),hsv);
            refresh();
        });
        addSlider(form,0,"طیف رنگ",359);
        addSlider(form,1,"اشباع رنگ",100);
        addSlider(form,2,"روشنایی رنگ",100);

        app.text(form,"رنگ‌های درس‌ها",14,INK,true);
        String[][] presets=SubjectPalette.swatches();
        for(int start=0;start<presets.length;start+=5) {
            LinearLayout row=new LinearLayout(app);
            form.addView(row);
            for(int i=start;i<Math.min(start+5,presets.length);i++) {
                String[] preset=presets[i];
                int color=Color.parseColor("#"+preset[1]);
                Button swatch=new Button(app);
                app.pressFeedback(swatch);
                swatch.setContentDescription(preset[0]);
                swatch.setTooltipText(preset[0]);
                swatch.setBackground(new InsetDrawable(app.shape(color,12),app.dp(5)));
                row.addView(swatch,new LinearLayout.LayoutParams(0,app.dp(48),1));
                swatch.setOnClickListener(v -> {
                    automatic=false;
                    Color.colorToHSV(color,hsv);
                    refresh();
                });
            }
        }
        refresh();
        new AppDialog(app).setTitle("رنگ بازه").setView(scroll).setNegativeButton("انصراف",null)
            .setPositiveButton("اعمال رنگ",(dialog,which) -> apply.use(selection())).show();
    }

    private void addSlider(LinearLayout form,int index,String name,int max) {
        app.text(form,name,13,MUTED,true);
        SeekBar slider=new SeekBar(app);
        slider.setContentDescription(name);
        slider.setLayoutDirection(android.view.View.LAYOUT_DIRECTION_LTR);
        slider.setMax(max);
        form.addView(slider,new LinearLayout.LayoutParams(-1,app.dp(34)));
        sliders[index]=slider;
        slider.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onStartTrackingTouch(SeekBar bar) {}
            public void onStopTrackingTouch(SeekBar bar) {}
            public void onProgressChanged(SeekBar bar,int progress,boolean fromUser) {
                if(!fromUser || updating) return;
                automatic=false;
                hsv[index]=index==0 ? progress : progress/100f;
                refresh();
            }
        });
    }

    private void refresh() {
        updating=true;
        sliders[0].setProgress(Math.min(359,Math.round(hsv[0])));
        sliders[1].setProgress(Math.round(hsv[1]*100));
        sliders[2].setProgress(Math.round(hsv[2]*100));
        setTrack(sliders[0],new int[]{0xffff0000,0xffffff00,0xff00ff00,0xff00ffff,0xff0000ff,0xffff00ff,0xffff0000});
        setTrack(sliders[1],new int[]{rgb(hsv[0],0,hsv[2]),rgb(hsv[0],1,hsv[2])});
        setTrack(sliders[2],new int[]{Color.BLACK,rgb(hsv[0],hsv[1],1)});
        updating=false;
        JSONObject block=json("title",title,"subject",subject,"color",selection());
        preview.setBackground(SubjectPalette.surface(app,block));
        preview.setTextColor(SubjectPalette.ink(block));
        tone.setText(dark ? "حالت روشن" : "حالت تیره · نوشته سفید");
        reset.setEnabled(!automatic || dark);
    }

    private void setTrack(SeekBar slider,int[] colors) {
        GradientDrawable track=new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,colors);
        track.setCornerRadius(app.dp(5));
        slider.setProgressDrawable(new InsetDrawable(track,0,app.dp(12),0,app.dp(12)));
        slider.setThumbTintList(ColorStateList.valueOf(PURPLE));
    }

    private String selection() {
        if(automatic && !dark) return "";
        return String.format(Locale.ROOT,"%s%06x",dark ? "@" : "#",Color.HSVToColor(hsv)&0xffffff);
    }

    private static int rgb(float h,float s,float v) { return Color.HSVToColor(new float[]{h,s,v}); }
}
