package io.github.amanbayoff.adbhelper;

import android.app.Activity;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.os.Bundle;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;

/** Screen test (full-screen colors, tap for the next: dead pixels) and then a touch test (paint every cell). */
public class Check extends Activity {
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        setContentView(new Board(this));
    }

    @Override
    public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        if (focus) getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
    }

    static class Board extends View {
        static final int[] COLORS = {Color.RED, Color.GREEN, Color.BLUE, Color.WHITE, Color.BLACK};
        static final int W = 8, H = 16;
        final boolean[] hit = new boolean[W * H];
        final Paint paint = new Paint();
        int step, done;

        Board(Context c) {
            super(c);
        }

        @Override
        public boolean onTouchEvent(MotionEvent e) {
            if (step < COLORS.length) {
                if (e.getActionMasked() == MotionEvent.ACTION_DOWN) step++;
            } else {
                for (int i = 0; i < e.getPointerCount(); i++) {
                    int x = Math.min(W - 1, Math.max(0, (int) (e.getX(i) * W / getWidth())));
                    int y = Math.min(H - 1, Math.max(0, (int) (e.getY(i) * H / getHeight())));
                    if (!hit[y * W + x]) {
                        hit[y * W + x] = true;
                        done++;
                    }
                }
            }
            invalidate();
            return true;
        }

        @Override
        protected void onDraw(Canvas c) {
            if (step < COLORS.length) {
                c.drawColor(COLORS[step]);
                return;
            }
            c.drawColor(Color.BLACK);
            float cw = getWidth() / (float) W, ch = getHeight() / (float) H;
            for (int i = 0; i < hit.length; i++) {
                paint.setColor(hit[i] ? Color.rgb(30, 160, 80) : Color.rgb(60, 60, 60));
                float x = (i % W) * cw, y = (i / W) * ch;
                c.drawRect(x + 2, y + 2, x + cw - 2, y + ch - 2, paint);
            }
            paint.setColor(Color.WHITE);
            paint.setTextSize(getWidth() / 16f);
            paint.setTextAlign(Paint.Align.CENTER);
            c.drawText(done + " / " + hit.length, getWidth() / 2f, getHeight() / 2f, paint);
        }
    }
}
