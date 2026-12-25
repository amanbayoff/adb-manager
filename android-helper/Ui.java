package io.github.amanbayoff.adbhelper;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Parts of the window in the look of docs/design/adb-helper (sizes in dp, colors in res/values and res/values-night). */
class Ui {
    static final int FULL = ViewGroup.LayoutParams.MATCH_PARENT, WRAP = ViewGroup.LayoutParams.WRAP_CONTENT;
    static final Typeface BOLD = Typeface.create("sans-serif-medium", Typeface.NORMAL);
    final Context c;
    final float d;

    Ui(Context c) {
        this.c = c;
        d = c.getResources().getDisplayMetrics().density;
    }

    int dp(float n) {
        return Math.round(n * d);
    }

    int color(int id) {
        return c.getResources().getColor(id); // the one with a theme is newer than Android 5
    }

    /** Rounded box; border 0: none. */
    GradientDrawable shape(int fill, int border, float radius) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(fill);
        g.setCornerRadius(radius * d);
        if (border != 0) g.setStroke(Math.max(1, dp(1)), border);
        return g;
    }

    /** The same box answering to a finger. */
    Drawable touch(GradientDrawable g) {
        return new RippleDrawable(ColorStateList.valueOf(color(R.color.muted) & 0xffffff | 0x33000000), g, null);
    }

    LinearLayout box(boolean vertical) {
        LinearLayout v = new LinearLayout(c);
        v.setOrientation(vertical ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
        if (!vertical) v.setGravity(Gravity.CENTER_VERTICAL);
        return v;
    }

    LinearLayout card(boolean vertical, float side, float top) {
        LinearLayout v = box(vertical);
        v.setBackground(shape(color(R.color.card), color(R.color.border), 14));
        v.setPadding(dp(side), dp(top), dp(side), dp(top));
        return v;
    }

    static LinearLayout.LayoutParams size(int w, int h, float weight) {
        return new LinearLayout.LayoutParams(w, h, weight);
    }

    /** Full width, with a gap above. */
    <T extends View> T add(LinearLayout to, T v, float gap) {
        LinearLayout.LayoutParams l = size(FULL, WRAP, 0);
        l.topMargin = dp(gap);
        to.addView(v, l);
        return v;
    }

    TextView text(String s, float sp, int color, boolean bold) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color(color));
        if (bold) t.setTypeface(BOLD);
        return t;
    }

    static void set(TextView t, String s) {
        if (!s.contentEquals(t.getText())) t.setText(s);
    }

    static void show(View v, boolean on) {
        int want = on ? View.VISIBLE : View.GONE;
        if (v.getVisibility() != want) v.setVisibility(want);
    }

    ImageView icon(int id, int color, float size) {
        ImageView i = new ImageView(c);
        i.setImageResource(id);
        i.setColorFilter(color(color));
        i.setLayoutParams(size(dp(size), dp(size), 0));
        return i;
    }

    /** Header of a section: the logo, its name, a line under it. */
    LinearLayout head(String title, String sub) {
        LinearLayout h = box(false), t = box(true);
        ImageView i = new ImageView(c);
        i.setImageResource(R.drawable.logo);
        h.addView(i, size(dp(40), dp(40), 0));
        t.setPadding(dp(10), 0, 0, 0);
        t.addView(text(title, 18, R.color.text, true));
        t.addView(text(sub, 12, R.color.muted, false));
        h.addView(t, size(0, WRAP, 1));
        return h;
    }

    /** The big button at the bottom: accent (main) or quiet. */
    Button button(View.OnClickListener l) {
        Button b = new Button(c);
        b.setAllCaps(false);
        b.setTextSize(14);
        b.setTypeface(BOLD);
        b.setMinHeight(dp(54));
        b.setStateListAnimator(null);
        b.setOnClickListener(l);
        return b;
    }

    void paint(Button b, String s, int icon, boolean main) {
        if (s.equals(b.getContentDescription())) return;
        int ink = color(main ? R.color.ink : R.color.text);
        b.setTextColor(ink);
        b.setBackground(touch(main ? shape(color(R.color.accent), 0, 13) : shape(color(R.color.card2), color(R.color.border), 13)));
        android.text.SpannableString t = new android.text.SpannableString(icon == 0 ? s : "    " + s);
        if (icon != 0) { // a compound drawable would stand at the edge, far from the words
            Drawable i = c.getDrawable(icon).mutate();
            i.setTint(ink);
            i.setBounds(0, 0, dp(18), dp(18));
            t.setSpan(new android.text.style.ImageSpan(i, android.text.style.DynamicDrawableSpan.ALIGN_BOTTOM), 0, 1, 0);
        }
        b.setText(t);
        b.setContentDescription(s);
    }

    /** A choice of one: all parts in one box. */
    static class Seg extends LinearLayout implements View.OnClickListener {
        final Ui ui;
        final Pick pick;
        final TextView[] parts;
        int on = -1;

        Seg(Ui ui, Pick pick, String... names) {
            super(ui.c);
            this.ui = ui;
            this.pick = pick;
            setBackground(ui.shape(ui.color(R.color.card2), ui.color(R.color.border), 12));
            int p = ui.dp(3);
            setPadding(p, p, p, p);
            parts = new TextView[names.length];
            for (int i = 0; i < names.length; i++) {
                TextView t = parts[i] = ui.text(names[i], 13, R.color.muted, false);
                t.setGravity(Gravity.CENTER);
                t.setMinHeight(ui.dp(42));
                t.setPadding(ui.dp(10), 0, ui.dp(10), 0);
                t.setTag(i);
                t.setOnClickListener(this);
                t.setAccessibilityDelegate(new Role("android.widget.RadioButton"));
                addView(t, size(WRAP, FULL, 1));
            }
        }

        void choose(int n) {
            if (n == on) return;
            on = n;
            for (int i = 0; i < parts.length; i++) {
                boolean me = i == n;
                parts[i].setSelected(me);
                parts[i].setTypeface(me ? BOLD : Typeface.DEFAULT);
                parts[i].setTextColor(ui.color(me ? R.color.ink : R.color.muted));
                parts[i].setBackground(ui.touch(ui.shape(ui.color(me ? R.color.accent : R.color.card2), 0, 9)));
            }
        }

        @Override
        public void onClick(View v) {
            pick.pick(this, (Integer) v.getTag());
        }
    }

    interface Pick {
        void pick(View from, int n);
    }

    /** What TalkBack calls a view that is not a system one; the state is the view's "selected". */
    static class Role extends View.AccessibilityDelegate {
        final String name;

        Role(String name) {
            this.name = name;
        }

        @Override
        public void onInitializeAccessibilityNodeInfo(View v, AccessibilityNodeInfo i) {
            super.onInitializeAccessibilityNodeInfo(v, i);
            i.setClassName(name);
            i.setCheckable(true);
            i.setChecked(v.isSelected());
        }
    }

    /** The picture of a switch; the whole card around it is what one presses. */
    static class Toggle extends View {
        final Ui ui;
        final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        boolean on;

        Toggle(Ui ui) {
            super(ui.c);
            this.ui = ui;
            setLayoutParams(size(ui.dp(48), ui.dp(28), 0));
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }

        void set(boolean on) {
            if (this.on == on) return;
            this.on = on;
            invalidate();
        }

        @Override
        protected void onDraw(Canvas g) {
            float h = getHeight(), r = h / 2;
            paint.setColor(ui.color(on ? R.color.accent : R.color.track));
            g.drawRoundRect(0, 0, getWidth(), h, r, r, paint);
            paint.setColor(on ? ui.color(R.color.ink) : 0xffffffff);
            g.drawCircle(on ? getWidth() - r : r, r, r - ui.dp(4), paint);
        }
    }

    /** Icon, name, note and a switch on one card. narrow: the name goes under the icon, two such cards stand side by side. */
    static class Row {
        final LinearLayout card;
        final TextView note;
        final Toggle toggle;
        final String name;

        Row(Ui ui, String tag, int icon, String name, boolean narrow, View.OnClickListener l) {
            this.name = name;
            card = ui.card(narrow, 12, 8);
            card.setMinimumHeight(ui.dp(60));
            LinearLayout words = ui.box(true);
            words.addView(ui.text(name, 14, R.color.text, true));
            note = ui.text("", 12, R.color.muted, false);
            words.addView(note);
            toggle = new Toggle(ui);
            if (narrow) {
                LinearLayout top = ui.box(false);
                top.addView(ui.icon(icon, R.color.muted, 23));
                top.addView(new View(ui.c), size(0, 1, 1));
                top.addView(toggle);
                ui.add(card, top, 2);
                ui.add(card, words, 6);
            } else {
                card.addView(ui.icon(icon, R.color.muted, 23));
                words.setPadding(ui.dp(12), 0, ui.dp(8), 0);
                card.addView(words, size(0, WRAP, 1));
                card.addView(toggle);
            }
            card.setBackground(ui.touch(ui.shape(ui.color(R.color.card), ui.color(R.color.border), 12)));
            card.setTag(tag);
            card.setOnClickListener(l);
            card.setAccessibilityDelegate(new Role("android.widget.Switch"));
        }

        void set(boolean on, String s, boolean can) {
            toggle.set(on);
            Ui.set(note, s);
            card.setSelected(on);
            card.setEnabled(can);
            card.setAlpha(can ? 1 : 0.5f);
            String all = name + ": " + s;
            if (!all.contentEquals(card.getContentDescription() == null ? "" : card.getContentDescription())) card.setContentDescription(all);
        }
    }
}
