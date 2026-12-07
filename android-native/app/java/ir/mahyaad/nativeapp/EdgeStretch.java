package ir.mahyaad.nativeapp;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.animation.OvershootInterpolator;
import android.widget.ListView;
import android.widget.ScrollView;

final class EdgeStretch {
    private final View view;
    private final float slop;
    private float downX, downY, lastY, pull, scale;
    private ValueAnimator spring;
    private boolean tracking;

    EdgeStretch(View view) {
        this.view=view;
        slop=ViewConfiguration.get(view.getContext()).getScaledTouchSlop();
        view.setOverScrollMode(View.OVER_SCROLL_NEVER);
    }

    void touch(MotionEvent event) {
        switch(event.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                reset();
                tracking=ValueAnimator.areAnimatorsEnabled();
                downX=event.getX();
                downY=lastY=event.getY();
                break;
            case MotionEvent.ACTION_MOVE:
                if (!tracking) break;
                float y=event.getY(), delta=y-lastY;
                lastY=y;
                if (Math.abs(y-downY)<slop || Math.abs(y-downY)<Math.abs(event.getX()-downX)) break;
                if (pull!=0 && Math.signum(pull)!=Math.signum(delta)) {
                    float next=pull+delta;
                    pull=Math.signum(next)==Math.signum(pull) ? next : 0;
                } else if (delta!=0 && !view.canScrollVertically(delta>0 ? -1 : 1)) {
                    pull+=delta;
                }
                float height=Math.max(1,view.getHeight());
                scale=.14f*pull/(Math.abs(pull)+height*.30f);
                view.invalidate();
                break;
            case MotionEvent.ACTION_POINTER_DOWN:
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                if (!tracking) break;
                tracking=false;
                if (scale==0) break;
                spring=ValueAnimator.ofFloat(scale,0f);
                spring.setDuration(360);
                spring.setInterpolator(new OvershootInterpolator(1.45f));
                spring.addUpdateListener(a -> { scale=(float)a.getAnimatedValue(); view.invalidate(); });
                spring.start();
                break;
        }
    }

    void draw(Canvas canvas) {
        float anchor=(pull>=0 ? 0 : view.getHeight())+view.getScrollY();
        canvas.scale(1,1+(pull>=0 ? scale : -scale),0,anchor);
    }

    void reset() {
        if (spring!=null) spring.cancel();
        tracking=false;
        pull=scale=0;
        view.invalidate();
    }

    static class Page extends ScrollView {
        private final EdgeStretch edge=new EdgeStretch(this);
        Page(Context context){super(context);}
        @Override public boolean dispatchTouchEvent(MotionEvent e){edge.touch(e);return super.dispatchTouchEvent(e);}
        @Override protected void dispatchDraw(Canvas c){int save=c.save();edge.draw(c);super.dispatchDraw(c);c.restoreToCount(save);}
        @Override protected void onDetachedFromWindow(){edge.reset();super.onDetachedFromWindow();}
    }

    static class Choices extends ListView {
        private final EdgeStretch edge=new EdgeStretch(this);
        Choices(Context context){super(context);}
        @Override public boolean dispatchTouchEvent(MotionEvent e){edge.touch(e);return super.dispatchTouchEvent(e);}
        @Override protected void dispatchDraw(Canvas c){int save=c.save();edge.draw(c);super.dispatchDraw(c);c.restoreToCount(save);}
        @Override protected void onDetachedFromWindow(){edge.reset();super.onDetachedFromWindow();}
    }
}
