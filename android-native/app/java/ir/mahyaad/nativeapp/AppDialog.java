package ir.mahyaad.nativeapp;

import android.app.AlertDialog;
import android.content.DialogInterface;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.widget.*;

/** Shared selection window for navigation, single choice and editable checklists. */
final class AppDialog extends AlertDialog.Builder {
    private final MainActivity app;
    private AlertDialog dialog;

    AppDialog(MainActivity app) { super(app); this.app = app; }

    @Override public AppDialog setTitle(CharSequence title) {
        LinearLayout header = new LinearLayout(app);
        header.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(app.dp(16),app.dp(10),app.dp(16),app.dp(10));
        GradientDrawable sky = new GradientDrawable(GradientDrawable.Orientation.RIGHT_LEFT,
            new int[]{0xffd5efff,0xffece9ff});
        sky.setCornerRadius(app.dp(18));
        header.setBackground(sky);
        TextView label = app.text(header,title.toString(),18,MainActivity.INK,true);
        label.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
        header.addView(new StudyMark(app,false),new LinearLayout.LayoutParams(app.dp(50),app.dp(36)));
        setCustomTitle(header);
        return this;
    }

    @Override public AppDialog setItems(CharSequence[] items, DialogInterface.OnClickListener click) {
        return choices(items,-1,null,click,null);
    }
    @Override public AppDialog setSingleChoiceItems(CharSequence[] items,int selected,DialogInterface.OnClickListener click) {
        return choices(items,selected,null,click,null);
    }
    @Override public AppDialog setMultiChoiceItems(CharSequence[] items,boolean[] checked,DialogInterface.OnMultiChoiceClickListener toggle) {
        return choices(items,-1,checked,null,toggle);
    }

    private AppDialog choices(CharSequence[] items,int selected,boolean[] checked,
                              DialogInterface.OnClickListener click,DialogInterface.OnMultiChoiceClickListener toggle) {
        ListView list = new EdgeStretch.Choices(app) {
            @Override protected void onMeasure(int width,int height) {
                int cap = (int)(app.getResources().getDisplayMetrics().heightPixels * .53f);
                if (MeasureSpec.getMode(height)!=MeasureSpec.UNSPECIFIED) cap=Math.min(cap,MeasureSpec.getSize(height));
                super.onMeasure(width,MeasureSpec.makeMeasureSpec(cap,MeasureSpec.AT_MOST));
            }
        };
        list.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        list.setPadding(app.dp(10),app.dp(9),app.dp(10),app.dp(5));
        list.setDivider(null);
        list.setDividerHeight(app.dp(5));
        list.setDrawSelectorOnTop(true);
        list.setSelector(new RippleDrawable(ColorStateList.valueOf(0x302b729c),null,app.shape(Color.WHITE,14)));
        int[] fills={0xffe6f4fd,0xffeeebfb,0xffe3f6f0,0xfffff2e3};
        BaseAdapter adapter=new BaseAdapter() {
            public int getCount(){ return items.length; }
            public Object getItem(int i){ return items[i]; }
            public long getItemId(int i){ return i; }
            public View getView(int i,View recycled,ViewGroup parent) {
                TextView row=recycled instanceof TextView ? (TextView)recycled : new TextView(app);
                boolean active=checked!=null ? checked[i] : i==selected;
                row.setText(items[i]);
                row.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
                row.setTextDirection(View.TEXT_DIRECTION_FIRST_STRONG_RTL);
                row.setTextSize(15);
                row.setTextColor(MainActivity.INK);
                row.setTypeface(app.font(),active ? Typeface.BOLD : Typeface.NORMAL);
                row.setMinHeight(app.dp(52));
                row.setPaddingRelative(app.dp(12),app.dp(9),app.dp(12),app.dp(9));
                GradientDrawable background=app.shape(active ? 0xffc7e7fb : fills[i%fills.length],14);
                if(active) background.setStroke(app.dp(2),MainActivity.PURPLE);
                row.setBackground(background);
                String icon=active ? "chosen" : checked!=null ? "unchecked" : "article";
                row.setCompoundDrawablesRelative(NativeDesign.icon(icon,MainActivity.PURPLE,app.dp(25)),null,null,null);
                row.setCompoundDrawablePadding(app.dp(10));
                row.setContentDescription(items[i] + (active ? "، انتخاب شده" : ""));
                return row;
            }
        };
        list.setAdapter(adapter);
        list.setOnItemClickListener((parent,row,index,id) -> {
            if(toggle!=null) {
                checked[index]=!checked[index];
                toggle.onClick(dialog,index,checked[index]);
                adapter.notifyDataSetChanged();
            } else {
                dialog.dismiss();
                click.onClick(dialog,index);
            }
        });
        if(selected>0) list.setSelection(selected);
        setView(list);
        return this;
    }

    static void applyFont(View view,Typeface font) {
        if(view instanceof TextView) {
            TextView label=(TextView)view;
            Typeface current=label.getTypeface();
            label.setTypeface(font,current==null ? Typeface.NORMAL : current.getStyle());
        } else if(view instanceof ViewGroup) {
            ViewGroup group=(ViewGroup)view;
            for(int i=0;i<group.getChildCount();i++) applyFont(group.getChildAt(i),font);
        }
    }

    @Override public AlertDialog create() {
        dialog=super.create();
        Window window=dialog.getWindow();
        if(window!=null) {
            window.setBackgroundDrawable(new android.graphics.drawable.InsetDrawable(
                app.shape(MainActivity.PAPER,22),app.dp(10)));
            View decor=window.getDecorView();
            decor.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
            decor.post(() -> {
                applyFont(decor,app.font());
                for(int id : new int[]{AlertDialog.BUTTON_POSITIVE,AlertDialog.BUTTON_NEGATIVE,AlertDialog.BUTTON_NEUTRAL}) {
                    Button action=dialog.getButton(id);
                    if(action!=null) app.pressFeedback(action);
                }
            });
        }
        return dialog;
    }
}
