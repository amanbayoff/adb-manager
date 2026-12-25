package io.github.amanbayoff.adbhelper;

import android.app.usage.StorageStatsManager;
import android.app.usage.UsageStatsManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.util.LruCache;
import android.view.Gravity;
import android.view.Menu;
import android.view.MenuItem;
import android.view.View;
import android.view.ViewGroup;
import android.widget.BaseAdapter;
import android.widget.EditText;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.PopupMenu;
import android.widget.TextView;
import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.text.Collator;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONObject;

/** The section "Apps": docs/design/adb-helper/ilovalar.html. It only shows and ticks; Android's own settings and the computer change things. */
class Apps extends BroadcastReceiver implements View.OnClickListener, Ui.Pick, TextWatcher, PopupMenu.OnMenuItemClickListener {
    static final int MINE = 0, UNUSED = 1, SYSTEM = 2; // filters
    static final int SIZE = 0, USED = 1, NAME = 2, DATE = 3; // orders
    static final int[] MONTHS = {1, 3, 6};
    static final String[] SORTS = {"by-size", "by-used", "by-name", "by-date"};

    final Cam own;
    final Ui ui;
    final LinearLayout root;
    LinearLayout head, back, tools, chips, notes, access, danger, bar, together;
    TextView backTitle, backSub, count, sort, picked, hint;
    Ui.Seg parts, months;
    ListView list;
    final Rows rows = new Rows(this);
    final Set<String> marks = new HashSet<>();
    List<Info.App> all = new ArrayList<>();
    boolean allowed, loaded, open, systemToo;
    int part, filter, month = 1, order = -1, group = -1; // part 0 list, 1 permissions; group: an open permission; order -1: not chosen
    String query = "";
    volatile int turn; // of loading: an older one stops
    final ExecutorService painter = Executors.newSingleThreadExecutor();
    final LruCache<String, Bitmap> icons = new LruCache<>(300);

    Apps(Cam own) {
        this.own = own;
        ui = own.make;
        marks.addAll(store().getStringSet("marks", new HashSet<String>()));
        root = ui.box(true);
        boolean low = own.getResources().getConfiguration().screenHeightDp < 480; // lying phone: the list needs the room
        LinearLayout top = ui.box(true);
        top.setPadding(ui.dp(16), ui.dp(12), ui.dp(16), 0);
        head = ui.head(t("tab-apps"), t("apps-sub"));
        if (!low) ui.add(top, head, 0);
        back = ui.box(false);
        ImageView arrow = ui.icon(R.drawable.back, R.color.text, 48);
        arrow.setPadding(ui.dp(12), ui.dp(12), ui.dp(12), ui.dp(12));
        arrow.setTag("back");
        arrow.setContentDescription(t("go-back"));
        arrow.setOnClickListener(this);
        back.addView(arrow);
        LinearLayout words = ui.box(true);
        backTitle = ui.text("", 18, R.color.text, true);
        backSub = ui.text("", 12, R.color.muted, false);
        words.addView(backTitle);
        words.addView(backSub);
        back.addView(words, Ui.size(0, Ui.WRAP, 1));
        ui.add(top, back, 0);
        parts = new Ui.Seg(ui, this, t("part-list"), t("part-perms"));
        EditText find = find();
        if (low) {
            LinearLayout row = ui.box(false);
            row.addView(parts, Ui.size(0, Ui.WRAP, 1));
            LinearLayout.LayoutParams l = Ui.size(0, Ui.WRAP, 1);
            l.leftMargin = ui.dp(10);
            row.addView(find, l);
            ui.add(top, row, 0);
        } else {
            ui.add(top, parts, 10);
        }
        tools = ui.box(true);
        if (!low) ui.add(tools, find, 10);
        chips = ui.box(false);
        for (int i = 0; i < 3; i++) {
            TextView c = ui.text("", 13, R.color.muted, false);
            c.setGravity(Gravity.CENTER);
            c.setMinHeight(ui.dp(36));
            c.setPadding(ui.dp(11), 0, ui.dp(11), 0);
            c.setTag("chip" + i);
            c.setOnClickListener(this);
            c.setAccessibilityDelegate(new Ui.Role("android.widget.RadioButton"));
            LinearLayout.LayoutParams l = Ui.size(Ui.WRAP, Ui.WRAP, 0);
            l.rightMargin = ui.dp(6);
            chips.addView(c, l);
        }
        HorizontalScrollView side = new HorizontalScrollView(own);
        side.setHorizontalScrollBarEnabled(false);
        side.addView(chips);
        ui.add(tools, side, 10);
        months = new Ui.Seg(ui, this, months(1), months(3), months(6));
        months.choose(month);
        ui.add(tools, months, 10);
        ui.add(top, tools, 0);
        root.addView(top, Ui.size(Ui.FULL, Ui.WRAP, 0));

        list = new ListView(own);
        list.setDivider(null);
        list.setSelector(new android.graphics.drawable.ColorDrawable(0));
        list.setPadding(ui.dp(16), 0, ui.dp(16), ui.dp(12));
        list.setClipToPadding(false);
        list.setScrollBarStyle(View.SCROLLBARS_OUTSIDE_OVERLAY);
        notes = ui.box(true);
        notes();
        list.addHeaderView(notes, null, false);
        list.setAdapter(rows);
        root.addView(list, Ui.size(Ui.FULL, 0, 1));
        bar();
        show();
    }

    static String t(String key) {
        return Cam.text(key);
    }

    static String months(int n) {
        return String.format(t("months"), n);
    }

    SharedPreferences store() {
        return own.getSharedPreferences("apps", Context.MODE_PRIVATE);
    }

    EditText find() {
        EditText e = new EditText(own);
        e.setHint(t("find"));
        e.setTextSize(14);
        e.setSingleLine(true);
        e.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        e.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH | android.view.inputmethod.EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        e.setTextColor(ui.color(R.color.text));
        e.setHintTextColor(ui.color(R.color.muted));
        e.setBackground(ui.shape(ui.color(R.color.card), ui.color(R.color.border), 12));
        e.setMinHeight(ui.dp(48));
        e.setPadding(ui.dp(13), 0, ui.dp(13), 0);
        e.setCompoundDrawablePadding(ui.dp(10));
        Drawable d = own.getDrawable(R.drawable.search).mutate();
        d.setTint(ui.color(R.color.muted));
        d.setBounds(0, 0, ui.dp(22), ui.dp(22));
        e.setCompoundDrawables(d, null, null, null);
        e.addTextChangedListener(this);
        return e;
    }

    /** Over the list, scrolled with it. */
    void notes() {
        access = ui.card(true, 14, 13);
        ui.add(access, ui.text(t("access"), 14, R.color.text, true), 0);
        ui.add(access, ui.text(t("access-sub"), 13, R.color.muted, false), 4);
        android.widget.Button b = ui.button(this);
        ui.paint(b, t("allow"), 0, true);
        b.setTag("access");
        ui.add(access, b, 10);
        ui.add(notes, access, 10);
        danger = ui.card(true, 14, 13);
        danger.setBackground(ui.shape(ui.color(R.color.card), ui.color(R.color.warning) & 0xffffff | 0x73000000, 14));
        ui.add(danger, ui.text(t("danger"), 14, R.color.text, true), 0);
        ui.add(danger, ui.text(t("danger-sub"), 13, R.color.muted, false), 4);
        ui.add(notes, danger, 10);
        hint = ui.add(notes, ui.text("", 12, R.color.muted, false), 10);
        hint.setPadding(0, 0, 0, ui.dp(10));
        together = ui.box(false);
        count = ui.text("", 12, R.color.muted, false);
        together.addView(count, Ui.size(0, Ui.WRAP, 1));
        sort = ui.text("", 13, R.color.accent, true);
        sort.setGravity(Gravity.CENTER_VERTICAL);
        sort.setMinHeight(ui.dp(48));
        sort.setPadding(ui.dp(12), 0, 0, 0);
        sort.setCompoundDrawablePadding(ui.dp(4));
        Drawable d = own.getDrawable(R.drawable.down).mutate();
        d.setTint(ui.color(R.color.accent));
        d.setBounds(0, 0, ui.dp(16), ui.dp(16));
        sort.setCompoundDrawables(null, null, d, null);
        sort.setTag("sort");
        sort.setOnClickListener(this);
        together.addView(sort);
        ui.add(notes, together, 0);
    }

    void bar() {
        bar = ui.box(false);
        bar.setBackgroundColor(ui.color(R.color.card));
        bar.setPadding(ui.dp(16), ui.dp(10), ui.dp(16), ui.dp(10));
        LinearLayout words = ui.box(true);
        picked = ui.text("", 14, R.color.text, true);
        words.addView(picked);
        words.addView(ui.text(t("picked-sub"), 12, R.color.muted, false));
        bar.addView(words, Ui.size(0, Ui.WRAP, 1));
        TextView b = own.small("clear", "clear", false);
        LinearLayout.LayoutParams l = Ui.size(Ui.WRAP, Ui.WRAP, 0);
        l.leftMargin = ui.dp(10);
        b.setLayoutParams(l);
        b.setOnClickListener(this);
        bar.addView(b);
        root.addView(bar, Ui.size(Ui.FULL, Ui.WRAP, 0));
    }

    // --- reading ---
    /** The section is on the screen: apps may have changed meanwhile. */
    void shown() {
        if (!open) {
            open = true;
            IntentFilter f = new IntentFilter();
            for (String a : new String[] {Intent.ACTION_PACKAGE_ADDED, Intent.ACTION_PACKAGE_REMOVED, Intent.ACTION_PACKAGE_REPLACED, Intent.ACTION_PACKAGE_CHANGED}) f.addAction(a);
            f.addDataScheme("package");
            own.registerReceiver(this, f);
        }
        load();
    }

    void hidden() {
        if (!open) return;
        open = false;
        turn++;
        own.unregisterReceiver(this);
    }

    @Override
    public void onReceive(Context c, Intent i) {
        if (i.getData() != null) icons.remove(i.getData().getSchemeSpecificPart());
        load();
    }

    void load() {
        new Load(this, ++turn).start();
    }

    static class Load extends Thread {
        final Apps o;
        final int turn;

        Load(Apps o, int turn) {
            this.o = o;
            this.turn = turn;
        }

        @Override
        public void run() {
            List<Info.App> all = Info.all(o.own);
            boolean allowed = Info.allowed(o.own);
            Map<String, Info.App> before = new HashMap<>();
            for (Info.App a : o.all) before.put(a.pkg, a);
            if (allowed) {
                try {
                    Info.used((UsageStatsManager) o.own.getSystemService(Context.USAGE_STATS_SERVICE), all);
                } catch (RuntimeException e) {
                    allowed = false;
                }
                for (Info.App a : all) { // shown until it is asked again
                    Info.App b = before.get(a.pkg);
                    if (b == null) continue;
                    a.app = b.app;
                    a.data = b.data;
                }
            }
            o.own.ui.post(new Got(o, turn, all, allowed));
            if (!allowed || Build.VERSION.SDK_INT < 26) return;
            StorageStatsManager m = (StorageStatsManager) o.own.getSystemService(Context.STORAGE_STATS_SERVICE);
            int n = 0;
            for (int system = 0; system < 2; system++) for (Info.App a : all) {
                if (a.system != (system == 1)) continue;
                if (o.turn != turn || !Info.size(m, a)) return;
                if (++n % 40 == 0) o.own.ui.post(new Got(o, turn, all, true));
            }
            o.own.ui.post(new Got(o, turn, all, true));
        }
    }

    static class Got implements Runnable {
        final Apps o;
        final int turn;
        final List<Info.App> all;
        final boolean allowed;

        Got(Apps o, int turn, List<Info.App> all, boolean allowed) {
            this.o = o;
            this.turn = turn;
            this.all = all;
            this.allowed = allowed;
        }

        @Override
        public void run() {
            if (o.turn != turn) return;
            o.all = all;
            o.allowed = allowed;
            o.loaded = true;
            Set<String> have = new HashSet<>();
            for (Info.App a : all) have.add(a.pkg);
            if (o.marks.retainAll(have)) o.keep();
            o.show();
        }
    }

    /** Ticks are kept, and written where the computer reads them over adb. */
    void keep() {
        store().edit().putStringSet("marks", new HashSet<>(marks)).apply();
        try {
            File dir = own.getExternalFilesDir(null), tmp = new File(dir, "marks.tmp");
            List<String> names = new ArrayList<>(marks);
            Collections.sort(names);
            OutputStream o = new FileOutputStream(tmp);
            try {
                o.write(new JSONObject().put("marks", new JSONArray(names)).toString().getBytes(StandardCharsets.UTF_8));
            } finally {
                o.close();
            }
            tmp.renameTo(new File(dir, "marks.json"));
        } catch (Exception e) {
            // no storage now: the next tick writes again
        }
    }

    // --- showing ---
    boolean old(Info.App a, long now) {
        long line = now - MONTHS[month] * 30L * Info.DAY;
        return !a.system && a.used >= 0 && a.first < line && a.used < line;
    }

    boolean fits(Info.App a, int f, long now) {
        return f == MINE ? !a.system : f == SYSTEM ? a.system : old(a, now);
    }

    int order() {
        return order >= 0 ? order : allowed ? SIZE : NAME;
    }

    void show() {
        boolean perms = part == 1, inside = perms && group >= 0;
        long now = System.currentTimeMillis();
        parts.choose(part);
        Ui.show(head, !inside);
        Ui.show(parts, !inside);
        Ui.show(back, inside);
        Ui.show(tools, !perms);
        Ui.show(months, filter == UNUSED);
        Ui.show(access, !perms && loaded && !allowed);
        Ui.show(danger, !perms && filter == SYSTEM);
        int[] n = new int[3], g = new int[Info.GROUPS.length];
        for (Info.App a : all) {
            for (int i = 0; i < 3; i++) if (fits(a, i, now)) n[i]++;
            for (int i = 0; i < g.length; i++) if (!a.system && (a.perms & 1 << i) != 0) g[i]++;
        }
        for (int i = 0; i < 3; i++) {
            TextView c = (TextView) chips.getChildAt(i);
            boolean me = i == filter;
            Ui.set(c, t("filter" + i) + (!loaded || i == UNUSED && !allowed ? "" : " " + n[i]));
            c.setSelected(me);
            c.setTypeface(me ? Ui.BOLD : android.graphics.Typeface.DEFAULT);
            c.setTextColor(ui.color(me ? R.color.accent : R.color.muted));
            c.setBackground(ui.touch(ui.shape(ui.color(R.color.card), ui.color(me ? R.color.accent : R.color.border), 18)));
        }
        List<Info.App> show = new ArrayList<>();
        int hiddenSystem = 0;
        String q = query.trim().toLowerCase(Locale.getDefault());
        if (!perms) {
            for (Info.App a : all) if (fits(a, filter, now) && (a.label.toLowerCase(Locale.getDefault()).contains(q) || a.pkg.contains(q))) show.add(a);
            Collections.sort(show, new Order(order(), show));
        } else if (inside) {
            for (Info.App a : all) {
                if ((a.perms & 1 << group) == 0) continue;
                if (a.system) hiddenSystem++;
                if (!a.system || systemToo) show.add(a);
            }
            Collections.sort(show, new Order(NAME, show));
            Ui.set(backTitle, t("perm" + group));
            Ui.set(backSub, String.format(t("perm-count"), g[group]));
        }
        Ui.show(hint, perms || loaded && show.isEmpty() && (filter != UNUSED || allowed));
        Ui.set(hint, t(!perms ? filter == UNUSED && q.isEmpty() ? "none-unused" : "none" : inside ? "perm-hint" : "perms-hint"));
        Ui.show(together, !perms || inside && hiddenSystem > 0);
        Ui.set(count, !loaded ? t("loading") : inside ? String.format(t("system-too"), hiddenSystem)
                : filter == UNUSED && allowed ? String.format(t("unused-for"), MONTHS[month]) : String.format(t("count"), show.size()));
        Ui.set(sort, t(inside ? systemToo ? "hide" : "show" : SORTS[order()]));
        long sum = 0;
        for (Info.App a : all) if (marks.contains(a.pkg) && a.size() > 0) sum += a.size();
        Ui.show(bar, !perms && !marks.isEmpty());
        Ui.set(picked, String.format(t("picked"), marks.size()) + (sum > 0 ? " · " + bytes(sum) : ""));
        rows.set(show, perms && !inside ? g : null, inside);
    }

    static String bytes(long n) {
        Locale l = Locale.getDefault().getLanguage().equals("uz") ? new Locale("uz") : new Locale("ru");
        return n >= 1000000000 ? String.format(l, "%.1f ", n / 1e9) + t("gb") : n >= 1000000 ? n / 1000000 + " " + t("mb") : Math.max(1, n / 1000) + " " + t("kb");
    }

    static String when(long t, long now) {
        if (t == 0) return t("never");
        java.util.Calendar a = java.util.Calendar.getInstance(), b = java.util.Calendar.getInstance();
        a.setTimeInMillis(t);
        b.setTimeInMillis(now);
        long days = Math.max(0, (now + b.get(java.util.Calendar.ZONE_OFFSET) + b.get(java.util.Calendar.DST_OFFSET)) / Info.DAY
                - (t + a.get(java.util.Calendar.ZONE_OFFSET) + a.get(java.util.Calendar.DST_OFFSET)) / Info.DAY);
        return days == 0 ? t("today") : days == 1 ? t("yesterday") : String.format(t(days < 30 ? "days-ago" : "months-ago"), days < 30 ? days : days / 30);
    }

    static String date(long t) {
        return new SimpleDateFormat("dd.MM.yyyy", Locale.ROOT).format(t);
    }

    /** The second line of an app in the list. */
    String about(Info.App a, long now) {
        if (!a.why.isEmpty()) return t("why-" + a.why);
        if (!a.enabled) return t("frozen");
        if (order() == DATE || a.used < 0) return String.format(t("installed"), date(a.first));
        return when(a.used, now);
    }

    /** The second line of an app that has the open permission. */
    String may(Info.App a, long now) {
        long month = 30 * Info.DAY;
        if (!a.system && a.used >= 0 && a.first < now - 3 * month && a.used < now - 3 * month)
            return a.used == 0 ? t("never") : String.format(t("unused-months"), (now - a.used) / month);
        if (group == 3) return t("granted");
        return t(group == 2 && (a.perms & Info.ALWAYS) != 0 ? "always" : Build.VERSION.SDK_INT >= 30 ? "in-use" : "granted");
    }

    void save(android.os.Bundle b) {
        b.putIntArray("apps", new int[] {part, filter, month, order, group});
    }

    void load(android.os.Bundle b) {
        int[] n = b.getIntArray("apps");
        if (n == null) return;
        part = n[0];
        filter = n[1];
        month = n[2];
        order = n[3];
        group = n[4];
        months.choose(month);
        show();
    }

    // --- touching ---
    /** The system "back": true if it was for this section. */
    boolean back() {
        if (part != 1 || group < 0) return false;
        group = -1;
        show();
        return true;
    }

    @Override
    public void pick(View from, int n) {
        if (from == parts) part = n;
        else month = n;
        months.choose(month);
        show();
        list.setSelection(0);
    }

    @Override
    public void onClick(View v) {
        String tag = (String) v.getTag();
        if (tag.equals("back")) {
            back();
        } else if (tag.startsWith("chip")) {
            filter = tag.charAt(4) - '0';
            show();
            v.requestRectangleOnScreen(new android.graphics.Rect(0, 0, v.getWidth(), v.getHeight())); // it may be cut by the edge
            list.setSelection(0);
        } else if (tag.equals("access")) {
            Intent i = new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS);
            if (!start(new Intent(i).setData(Uri.parse("package:" + own.getPackageName())))) start(i); // older ones know only the whole list
        } else if (tag.equals("clear")) {
            marks.clear();
            keep();
            show();
        } else if (tag.equals("sort") && part == 1) {
            systemToo = !systemToo;
            show();
        } else if (tag.equals("sort")) {
            PopupMenu m = new PopupMenu(own, v, Gravity.END);
            for (int i = 0; i < SORTS.length; i++) if (allowed || i >= NAME) m.getMenu().add(Menu.NONE, i, i, t(SORTS[i]));
            m.setOnMenuItemClickListener(this);
            m.show();
        } else if (tag.startsWith("group")) {
            group = tag.charAt(5) - '0';
            systemToo = false;
            show();
            list.setSelection(0);
        } else if (tag.startsWith("tick:")) {
            String pkg = tag.substring(5);
            if (!marks.remove(pkg)) marks.add(pkg);
            keep();
            show();
        } else if (tag.startsWith("open:")) {
            start(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + tag.substring(5))));
        }
    }

    boolean start(Intent i) {
        try {
            own.startActivity(i);
            return true;
        } catch (RuntimeException e) { // this phone has no such screen
            return false;
        }
    }

    @Override
    public boolean onMenuItemClick(MenuItem i) {
        order = i.getItemId();
        show();
        list.setSelection(0);
        return true;
    }

    @Override
    public void beforeTextChanged(CharSequence s, int a, int b, int c) {
    }

    @Override
    public void onTextChanged(CharSequence s, int a, int b, int c) {
    }

    @Override
    public void afterTextChanged(Editable e) {
        query = e.toString();
        if (part == 1) { // lying phone: the field stays over the permissions
            part = 0;
            group = -1;
        }
        show();
        list.setSelection(0);
    }

    /** Of objects: with Comparator<App> javac 21 writes a bridge method that d8 34.0.0 crashes on. */
    static class Order implements Comparator<Object> {
        final Collator words = Collator.getInstance();

        /** The keys are set beforehand: sizes still come from the other thread, and a sort must not see them change. */
        Order(int by, List<Info.App> apps) {
            for (Info.App a : apps) a.key = by == SIZE ? -a.size() : by == USED ? a.used : by == DATE ? -a.first : 0;
        }

        @Override
        public int compare(Object x, Object y) {
            Info.App a = (Info.App) x, b = (Info.App) y;
            int r = Long.compare(a.key, b.key);
            return r != 0 ? r : words.compare(a.label, b.label);
        }
    }

    // --- rows ---
    /** A row of a list that looks like one card: round only at its ends. */
    static class Slice extends Drawable {
        final Ui ui;
        final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        final Path path = new Path();
        final boolean first, last;
        final int fill;

        Slice(Ui ui, boolean first, boolean last, boolean on) {
            this.ui = ui;
            this.first = first;
            this.last = last;
            int card = ui.color(R.color.card), accent = ui.color(R.color.accent);
            fill = on ? mix(card, accent) : card;
        }

        static int mix(int a, int b) {
            int r = 0xff;
            for (int s = 16; s >= 0; s -= 8) r = r << 8 | ((a >> s & 255) * 9 + (b >> s & 255)) / 10;
            return r;
        }

        @Override
        public void draw(Canvas g) {
            float r = 14 * ui.d, w = Math.max(1, ui.d), o = w / 2, h = getBounds().height(), x = getBounds().width();
            g.save();
            g.clipRect(0, 0, x, h);
            path.reset();
            path.addRoundRect(o, first ? o : -2 * r, x - o, last ? h - o : h + 2 * r, r, r, Path.Direction.CW);
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(fill);
            g.drawPath(path, paint);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(w);
            paint.setColor(ui.color(R.color.border));
            g.drawPath(path, paint);
            if (!last) g.drawLine(0, h - o, x, h - o, paint);
            g.restore();
        }

        @Override
        public void setAlpha(int a) {
        }

        @Override
        public void setColorFilter(android.graphics.ColorFilter f) {
        }

        @Override
        public int getOpacity() {
            return PixelFormat.TRANSLUCENT;
        }
    }

    static class Row {
        LinearLayout view;
        ImageView icon, box;
        TextView name, sub, size;
        String pkg;
    }

    static class Rows extends BaseAdapter {
        final Apps o;
        List<Info.App> apps = new ArrayList<>();
        int[] groups; // not null: the permissions and how many apps have each
        boolean inside;

        Rows(Apps o) {
            this.o = o;
        }

        void set(List<Info.App> apps, int[] groups, boolean inside) {
            this.apps = apps;
            this.groups = groups;
            this.inside = inside;
            notifyDataSetChanged();
        }

        @Override
        public int getCount() {
            return groups != null ? groups.length : apps.size();
        }

        @Override
        public Object getItem(int n) {
            return n;
        }

        @Override
        public long getItemId(int n) {
            return n;
        }

        Row make() {
            Ui ui = o.ui;
            Row r = new Row();
            r.view = ui.box(false);
            r.view.setMinimumHeight(ui.dp(60));
            r.view.setPadding(ui.dp(12), 0, 0, 0);
            r.icon = new ImageView(o.own);
            r.view.addView(r.icon, Ui.size(ui.dp(40), ui.dp(40), 0));
            LinearLayout words = ui.box(true);
            words.setPadding(ui.dp(12), ui.dp(8), ui.dp(8), ui.dp(8));
            r.name = ui.text("", 14, R.color.text, true);
            r.name.setMaxLines(2);
            r.name.setEllipsize(android.text.TextUtils.TruncateAt.END);
            r.sub = ui.text("", 12, R.color.muted, false);
            words.addView(r.name);
            words.addView(r.sub);
            r.view.addView(words, Ui.size(0, Ui.WRAP, 1));
            r.size = ui.text("", 13, R.color.text, false);
            r.view.addView(r.size);
            r.box = new ImageView(o.own);
            r.box.setPadding(ui.dp(12), ui.dp(13), ui.dp(14), ui.dp(13));
            r.view.addView(r.box, Ui.size(ui.dp(48), ui.dp(48), 0));
            r.box.setAccessibilityDelegate(new Ui.Role("android.widget.CheckBox"));
            r.view.setOnClickListener(o);
            r.view.setTag(R.id.row, r);
            return r;
        }

        @Override
        public View getView(int n, View old, ViewGroup parent) {
            Row r = old == null ? make() : (Row) old.getTag(R.id.row);
            Ui ui = o.ui;
            boolean on = false, ticks = groups == null && !inside;
            int soft = R.color.muted;
            if (groups != null) {
                r.pkg = null;
                r.icon.setImageResource(new int[] {R.drawable.camera, R.drawable.mic, R.drawable.pin, R.drawable.sms}[n]);
                r.icon.setColorFilter(ui.color(R.color.accent));
                r.icon.setBackground(ui.shape(ui.color(R.color.card2), ui.color(R.color.border), 11));
                int p = ui.dp(9);
                r.icon.setPadding(p, p, p, p);
                Ui.set(r.name, t("perm" + n));
                Ui.set(r.sub, t("perm" + n + "-sub"));
                Ui.set(r.size, o.loaded ? "" + groups[n] : "");
                r.view.setTag("group" + n);
            } else {
                Info.App a = apps.get(n);
                long now = System.currentTimeMillis();
                on = ticks && o.marks.contains(a.pkg);
                r.icon.setColorFilter(null);
                r.icon.setBackground(null);
                r.icon.setPadding(0, 0, 0, 0);
                o.paint(r, a);
                Ui.set(r.name, a.label);
                Ui.set(r.sub, ticks ? o.about(a, now) : o.may(a, now));
                Ui.set(r.size, ticks && a.size() >= 0 ? bytes(a.size()) : "");
                if (ticks && !a.why.isEmpty()) soft = R.color.warning;
                r.view.setTag("open:" + a.pkg);
                r.box.setTag("tick:" + a.pkg);
                r.box.setContentDescription(String.format(t("tick"), a.label));
            }
            r.sub.setTextColor(ui.color(soft));
            r.box.setImageResource(!ticks ? R.drawable.right : on ? R.drawable.tick_on : R.drawable.tick_off);
            r.box.setColorFilter(ui.color(!ticks ? R.color.muted : on ? R.color.accent : R.color.line));
            r.box.setSelected(on);
            r.box.setOnClickListener(ticks ? o : null);
            r.box.setClickable(ticks);
            r.box.setImportantForAccessibility(ticks ? View.IMPORTANT_FOR_ACCESSIBILITY_YES : View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            r.view.setBackground(new android.graphics.drawable.RippleDrawable(
                    android.content.res.ColorStateList.valueOf(ui.color(R.color.muted) & 0xffffff | 0x33000000), new Slice(ui, n == 0, n == getCount() - 1, on), null));
            return r.view;
        }
    }

    // --- icons ---
    void paint(Row r, Info.App a) {
        Bitmap b = icons.get(a.pkg);
        if (b == null && !a.pkg.equals(r.pkg)) painter.execute(new Draw(this, r, a));
        r.pkg = a.pkg;
        r.icon.setImageBitmap(b);
    }

    static Bitmap draw(Drawable d, int size) {
        Bitmap b = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888);
        d.setBounds(0, 0, size, size);
        d.draw(new Canvas(b));
        return b;
    }

    static class Draw implements Runnable {
        final Apps o;
        final Row r;
        final Info.App a;
        Bitmap done;

        Draw(Apps o, Row r, Info.App a) {
            this.o = o;
            this.r = r;
            this.a = a;
        }

        @Override
        public void run() {
            if (done != null) { // now in the window's thread
                if (a.pkg.equals(r.pkg)) r.icon.setImageBitmap(done);
                return;
            }
            if (!a.pkg.equals(r.pkg) && r.pkg != null) return; // scrolled away
            try {
                done = draw(o.own.getPackageManager().getApplicationIcon(a.info), o.ui.dp(40));
            } catch (RuntimeException | OutOfMemoryError e) {
                return;
            }
            o.icons.put(a.pkg, done);
            o.own.ui.post(this);
        }
    }
}
