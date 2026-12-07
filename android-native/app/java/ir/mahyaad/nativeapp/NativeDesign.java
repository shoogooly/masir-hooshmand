package ir.mahyaad.nativeapp;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.drawable.Drawable;
import android.graphics.ColorFilter;
import android.graphics.PixelFormat;
import android.view.View;

final class NativeDesign {
    static int tint(int color, float amount) {
        return Color.rgb((int)(255 + (Color.red(color)-255)*amount),
            (int)(255+(Color.green(color)-255)*amount), (int)(255+(Color.blue(color)-255)*amount));
    }

    static Drawable icon(String kind, int color, int size) {
        Drawable drawable = new Drawable() {
            final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
            @Override public void draw(Canvas c) {
                Rect b = getBounds();
                c.save();
                c.translate(b.left, b.top);
                c.scale(b.width()/24f, b.height()/24f);
                int badge = "spark".equals(kind) ? 0xffffe8a9 : "chat".equals(kind) || "mail".equals(kind) ? 0xffc7eedf :
                    "article".equals(kind) || "plan".equals(kind) ? 0xffe6dcfc : "people".equals(kind) ? 0xffffd9d4 : 0xffcceafb;
                paint.setStyle(Paint.Style.FILL);
                paint.setColor(badge);
                c.drawRoundRect(0,0,24,24,8,8,paint);
                c.scale(.72f,.72f,12,12);
                paint.setColor(color == Color.WHITE ? 0xff2e536b : color);
                paint.setStrokeWidth(1.8f);
                paint.setStrokeJoin(Paint.Join.ROUND);
                paint.setStrokeCap(Paint.Cap.ROUND);
                paint.setStyle(Paint.Style.STROKE);
                switch(kind) {
                    case "chosen":
                        line(c,paint,4,12,10,18,21,6);
                        break;
                    case "unchecked":
                        c.drawRoundRect(4,4,20,20,4,4,paint);
                        break;
                    case "home":
                        line(c,paint,3,11,12,3,21,11,19,11,19,21,5,21,5,11,3,11);
                        c.drawPoint(9,12,paint); c.drawPoint(15,12,paint);
                        c.drawArc(9,13,15,18,0,180,false,paint);
                        break;
                    case "chat":
                        c.drawRoundRect(3,4,21,18,4,4,paint);
                        line(c,paint,6,18,6,22,11,18);
                        c.drawPoint(8,9,paint); c.drawPoint(16,9,paint);
                        c.drawArc(9,10,15,15,0,180,false,paint);
                        break;
                    case "account":
                        c.drawCircle(12,7,3.8f,paint);
                        c.drawArc(4,13,20,25,180,180,false,paint);
                        break;
                    case "people":
                        c.drawCircle(10,7,3.1f,paint);
                        c.drawArc(3,12,17,23,180,180,false,paint);
                        c.drawArc(15,4,21,10,-90,180,false,paint);
                        c.drawArc(15,12,23,22,270,90,false,paint);
                        break;
                    case "spark":
                        line(c,paint,11,2,13,9,20,11,13,13,11,21,9,13,2,11,9,9,11,2);
                        line(c,paint,20,2,20,6); line(c,paint,18,4,22,4);
                        break;
                    case "bell":
                        line(c,paint,5,17,7,14,7,9,8,6,12,4,16,6,17,9,17,14,19,17,5,17);
                        c.drawArc(9,16,15,21,0,180,false,paint);
                        break;
                    case "mail":
                        c.drawRoundRect(2,5,22,19,3,3,paint); line(c,paint,3,7,12,14,21,7);
                        break;
                    case "article":
                        c.drawRoundRect(5,2,19,22,2,2,paint);
                        line(c,paint,8,7,16,7); line(c,paint,8,12,16,12); line(c,paint,8,17,13,17);
                        break;
                    default:
                        c.drawRoundRect(3,5,21,21,3,3,paint);
                        line(c,paint,3,10,21,10); line(c,paint,8,3,8,7); line(c,paint,16,3,16,7);
                        line(c,paint,8,15,10,17,15,13);
                }
                c.restore();
            }
            @Override public void setAlpha(int alpha) {}
            @Override public void setColorFilter(ColorFilter filter) {}
            @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
        };
        drawable.setBounds(0,0,size,size);
        return drawable;
    }

    private static void line(Canvas canvas, Paint paint, float... xy) {
        Path path = new Path();
        path.moveTo(xy[0], xy[1]);
        for (int i=2;i<xy.length;i+=2) path.lineTo(xy[i], xy[i+1]);
        canvas.drawPath(path, paint);
    }

    static final class SessionArt extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final ValueAnimator animation = ValueAnimator.ofFloat(0,1);
        private float phase;
        SessionArt(Context context) {
            super(context);
            animation.setDuration(1800);
            animation.setRepeatCount(ValueAnimator.INFINITE);
            animation.setInterpolator(new android.view.animation.LinearInterpolator());
            animation.addUpdateListener(value -> { phase = (float)value.getAnimatedValue(); invalidate(); });
        }
        @Override protected void onAttachedToWindow() { super.onAttachedToWindow(); animation.start(); }
        @Override protected void onDetachedFromWindow() { animation.cancel(); super.onDetachedFromWindow(); }
        @Override protected void onDraw(Canvas canvas) {
            float scale = Math.min(getWidth(), getHeight()) / 220f;
            canvas.save();
            canvas.translate(getWidth()/2f, getHeight()/2f);
            canvas.scale(scale,scale);
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(0xffece6ff); canvas.drawCircle(0,0,82,paint);
            paint.setColor(0xffe1d7fa); canvas.drawCircle(0,0,66,paint);
            paint.setColor(0xfff9f6ff); canvas.drawCircle(0,0,54,paint);
            paint.setColor(0xff7048d1); paint.setStrokeWidth(3.5f); paint.setStrokeCap(Paint.Cap.ROUND);
            paint.setStyle(Paint.Style.STROKE);
            canvas.drawArc(new RectF(-73,-73,73,73), phase*360, 113, false, paint);
            canvas.drawArc(new RectF(-89,-89,89,89), 200-phase*360, 58, false, paint);
            line(canvas,paint,-24,18,-9,4,2,13,23,-12);
            line(canvas,paint,11,-12,23,-12,23,0);
            paint.setStyle(Paint.Style.FILL);
            for(int i=0;i<3;i++) {
                float glow = (float)(.5+.5*Math.sin(phase*2*Math.PI+i*2));
                paint.setColor(Color.argb((int)(90+165*glow),112,72,209));
                canvas.drawCircle((i-1)*13,39,2.4f+glow,paint);
            }
            canvas.restore();
        }
    }
}
