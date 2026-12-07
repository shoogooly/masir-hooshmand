package ir.mahyaad.nativeapp;

import android.animation.ValueAnimator;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.view.View;
import android.view.animation.OvershootInterpolator;

/** A playful open-book mark shared by the student and advisor screens. */
final class StudyMark extends View {
    private final Paint brush = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path shape = new Path();
    private float drift;
    private ValueAnimator floating;

    StudyMark(MainActivity context, boolean night) {
        this(context, night, false);
    }

    StudyMark(MainActivity context, boolean night, boolean loading) {
        super(context);
        setContentDescription("نشان کتاب مهیاد");
        if (loading) {
            floating = ValueAnimator.ofFloat(0f, 1f);
            floating.setDuration(1900);
            floating.setRepeatCount(ValueAnimator.INFINITE);
            floating.setInterpolator(new android.view.animation.LinearInterpolator());
            floating.addUpdateListener(animation -> {
                float wave = (float) Math.sin((float) animation.getAnimatedValue() * 2 * Math.PI);
                setTranslationY(wave * context.dp(4));
                setRotation(wave * 2);
            });
        }
        setOnClickListener(view -> {
            if (!ValueAnimator.areAnimatorsEnabled()) return;
            animate().cancel();
            setRotation(-5);
            setScaleX(.94f);
            setScaleY(.94f);
            animate().rotation(0).scaleX(1).scaleY(1).setDuration(380)
                .setInterpolator(new OvershootInterpolator(2)).start();
        });
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        if (floating != null && ValueAnimator.areAnimatorsEnabled()) floating.start();
    }

    @Override protected void onDetachedFromWindow() {
        if (floating != null) floating.cancel();
        super.onDetachedFromWindow();
    }

    void scroll(int position) {
        if (!ValueAnimator.areAnimatorsEnabled()) return;
        drift = (float) Math.sin(position / (getResources().getDisplayMetrics().density * 48f));
        invalidate();
    }

    private void page(Canvas canvas, boolean right) {
        shape.reset();
        if (right) {
            shape.moveTo(70, 35); shape.cubicTo(87, 24, 105, 22, 122, 29);
            shape.lineTo(122, 69); shape.cubicTo(104, 64, 87, 66, 70, 76);
        } else {
            shape.moveTo(70, 35); shape.cubicTo(53, 24, 35, 22, 18, 29);
            shape.lineTo(18, 69); shape.cubicTo(36, 64, 53, 66, 70, 76);
        }
        shape.close();
        brush.setStyle(Paint.Style.FILL); brush.setColor(0xfff3fbff);
        canvas.drawPath(shape, brush);
        brush.setStyle(Paint.Style.STROKE); brush.setStrokeWidth(3); brush.setColor(0xff416f9d);
        canvas.drawPath(shape, brush);
        brush.setStyle(Paint.Style.FILL);
    }

    private void sparkle(Canvas canvas, float x, float y, float radius, int color) {
        shape.reset(); shape.moveTo(x, y - radius); shape.lineTo(x + radius * .25f, y - radius * .25f);
        shape.lineTo(x + radius, y); shape.lineTo(x + radius * .25f, y + radius * .25f);
        shape.lineTo(x, y + radius); shape.lineTo(x - radius * .25f, y + radius * .25f);
        shape.lineTo(x - radius, y); shape.lineTo(x - radius * .25f, y - radius * .25f);
        shape.close(); brush.setColor(color); canvas.drawPath(shape, brush);
    }

    @Override protected void onDraw(Canvas canvas) {
        float scale = Math.min(getWidth() / 140f, getHeight() / 100f);
        canvas.save();
        canvas.translate((getWidth() - 140 * scale) / 2, (getHeight() - 100 * scale) / 2);
        canvas.scale(scale, scale);
        canvas.translate(0, drift);
        brush.setColor(0xff6c53a8);
        shape.reset(); shape.moveTo(13, 68); shape.cubicTo(34, 60, 53, 64, 70, 73);
        shape.cubicTo(87, 64, 106, 60, 127, 68); shape.lineTo(127, 79);
        shape.cubicTo(106, 72, 87, 75, 70, 85); shape.cubicTo(53, 75, 34, 72, 13, 79);
        shape.close(); canvas.drawPath(shape, brush);
        page(canvas, false); page(canvas, true);
        brush.setColor(0xff86aac5); brush.setStrokeWidth(2.5f);
        brush.setStrokeCap(Paint.Cap.ROUND);
        canvas.drawLine(29, 43, 58, 48, brush); canvas.drawLine(29, 53, 58, 58, brush);
        canvas.drawLine(82, 48, 111, 43, brush); canvas.drawLine(82, 58, 111, 53, brush);
        sparkle(canvas, 102, 20, 10, 0xffebac52);
        sparkle(canvas, 29, 21, 6, 0xff8b71c1);
        canvas.restore();
    }
}
