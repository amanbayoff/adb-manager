package io.github.amanbayoff.adbhelper;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.graphics.drawable.GradientDrawable;
import android.widget.ScrollView;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONException;
import org.json.JSONObject;

/** The window of ADB Helper: two sections with a button for each at the bottom. Opened by hand or by `am start -n`.
 * Here: the camera section (address and code for the computer, controls); the look is docs/design/adb-helper/kamera.html. */
public class Cam extends Activity implements Runnable, View.OnClickListener, Ui.Pick {
    final Handler ui = new Handler(Looper.getMainLooper());
    Ui make;
    LinearLayout[] sections = new LinearLayout[2], tabs = new LinearLayout[2];
    int section;
    LinearLayout conn, values, panel;
    View dot;
    TextView title, sub, connTitle, ip, code, help;
    Button button;
    Ui.Row on, mic, torch, mirror;
    Ui.Seg facing, quality;
    boolean asked, started, refused; // refused: Android does not ask again, only its settings help
    String mode = "";

    static final String[][] TEXT = { // key, Russian, Uzbek
        {"title", "Камера для ПК", "Kompyuter uchun kamera"},
        {"notif", "Камера доступна компьютеру по коду", "Kamera kompyuterga kod bilan ochiq"},
        {"tab-cam", "Камера", "Kamera"},
        {"tab-apps", "Приложения", "Ilovalar"},
        {"apps-sub", "Приложения телефона", "Telefondagi ilovalar"},
        {"stop", "Остановить", "To‘xtatish"},
        {"start", "Запустить", "Ishga tushirish"},
        {"allow", "Дать разрешение", "Ruxsat berish"},
        {"conn", "ДАННЫЕ ДЛЯ ПОДКЛЮЧЕНИЯ", "ULANISH MA’LUMOTLARI"},
        {"ip", "IP-адрес", "IP manzil"},
        {"code", "Код", "Kod"},
        {"help", "По Wi-Fi: введите адрес и код в ADB Manager на компьютере, в разделе «Камера». Телефон и компьютер должны быть в одной сети.\n\nПо USB вводить ничего не нужно.",
            "Wi-Fi orqali: manzil va kodni kompyuterdagi ADB Manager’ning «Kamera» bo‘limiga kiriting. Telefon va kompyuter bitta tarmoqda bo‘lsin.\n\nUSB orqali hech narsa kiritish shart emas."},
        {"wait", "Ожидание компьютера…", "Kompyuter kutilmoqda…"},
        {"wait-sub", "Подключите телефон через ADB Manager.", "ADB Manager orqali telefonni ulang."},
        {"live", "Камера передаётся. Экран можно выключить.", "Kamera uzatilmoqda. Ekranni o‘chirsa bo‘ladi."},
        {"live-sub", "Компьютер подключён.", "Kompyuter bilan aloqa faol."},
        {"paused", "Камера выключена, связь с компьютером есть", "Kamera o‘chiq, kompyuter bilan aloqa bor"},
        {"paused-sub0", "Микрофон тоже выключен.", "Mikrofon ham o‘chiq."},
        {"paused-sub1", "Микрофон продолжает передаваться.", "Mikrofon uzatishda davom etmoqda."},
        {"off", "Остановлено", "To‘xtatilgan"},
        {"off-sub", "Компьютер не может подключиться, пока вы не запустите камеру.", "Ishga tushirmaguningizcha kompyuter ulana olmaydi."},
        {"port", "Не удалось начать: порт занят", "Boshlab bo‘lmadi: port band"},
        {"port-sub", "Перезапустите телефон.", "Telefonni qayta yoqing."},
        {"denied", "Нет разрешения на камеру", "Kameraga ruxsat yo‘q"},
        {"denied-sub", "Нажмите «Дать разрешение» и разрешите ADB Helper доступ к камере.", "«Ruxsat berish»ni bosib, ADB Helper’ga kamera ruxsatini bering."},
        {"old", "Нужен Android 12 или новее", "Android 12 yoki yangirog‘i kerak"},
        {"old-sub", "На этом телефоне камера для компьютера не работает.", "Bu telefonda kompyuter uchun kamera ishlamaydi."},
        {"on1", "Включена", "Yoqilgan"},
        {"on0", "Выключена", "O‘chiq"},
        {"mic", "Микрофон", "Mikrofon"},
        {"mic1", "Включён", "Yoqilgan"},
        {"mic0", "Выключен", "O‘chiq"},
        {"mic-denied", "Нет разрешения", "Ruxsat yo‘q"},
        {"mic-error", "Занят", "Band"},
        {"facing", "Сторона камеры", "Kamera tomoni"},
        {"front", "Передняя", "Old"},
        {"back", "Задняя", "Orqa"},
        {"quality", "Качество видео", "Video sifati"},
        {"torch", "Фонарик", "Chiroq"},
        {"torch-none", "Нет у этой камеры", "Bu kamerada yo‘q"},
        {"mirror", "Зеркало", "Ko‘zgu"},
        {"sw1", "Вкл.", "Yoqilgan"},
        {"sw0", "Выкл.", "O‘chiq"},
        {"nonet", "нет Wi-Fi", "Wi-Fi yo‘q"},
    };

    static String text(String key) {
        for (String[] t : TEXT) if (t[0].equals(key)) return t[Locale.getDefault().getLanguage().equals("uz") ? 2 : 1];
        return key;
    }

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        make = new Ui(this);
        LinearLayout all = make.box(true);
        all.setBackgroundColor(make.color(R.color.bg));
        sections[0] = camera();
        sections[1] = apps();
        for (LinearLayout s : sections) all.addView(s, Ui.size(Ui.FULL, 0, 1));
        View line = new View(this);
        line.setBackgroundColor(make.color(R.color.border));
        all.addView(line, Ui.size(Ui.FULL, Math.max(1, make.dp(1)), 0));
        LinearLayout nav = make.box(false);
        nav.setBackgroundColor(make.color(R.color.card2));
        nav.addView(tab(0, "tab-cam", R.drawable.camera), Ui.size(0, Ui.WRAP, 1));
        nav.addView(tab(1, "tab-apps", R.drawable.apps), Ui.size(0, Ui.WRAP, 1));
        all.addView(nav, Ui.size(Ui.FULL, Ui.WRAP, 0));
        setContentView(all);
        go(b == null ? 0 : b.getInt("section"));
    }

    @Override
    protected void onSaveInstanceState(Bundle b) { // turned, or the theme of the phone changed: a stopped camera stays stopped
        super.onSaveInstanceState(b);
        b.putInt("section", section);
        b.putBoolean("started", started);
        b.putBoolean("asked", asked);
        b.putBoolean("refused", refused);
    }

    @Override
    protected void onRestoreInstanceState(Bundle b) {
        super.onRestoreInstanceState(b);
        started = b.getBoolean("started");
        asked = b.getBoolean("asked");
        refused = b.getBoolean("refused");
    }

    LinearLayout tab(int n, String name, int icon) {
        LinearLayout t = tabs[n] = make.box(true);
        t.setGravity(Gravity.CENTER);
        t.setMinimumHeight(make.dp(62));
        t.addView(make.icon(icon, R.color.muted, 22));
        TextView w = make.text(text(name), 12, R.color.muted, false);
        w.setPadding(0, make.dp(3), 0, 0);
        t.addView(w, Ui.size(Ui.WRAP, Ui.WRAP, 0));
        t.setBackground(make.touch(make.shape(make.color(R.color.card2), 0, 0)));
        t.setTag("tab" + n);
        t.setContentDescription(text(name));
        t.setOnClickListener(this);
        return t;
    }

    /** Shows a section. Only the camera may stand over the lock screen: the computer can start it on a locked phone. */
    void go(int n) {
        section = n;
        if (Build.VERSION.SDK_INT >= 27) {
            setShowWhenLocked(n == 0);
            setTurnScreenOn(n == 0);
        }
        for (int i = 0; i < 2; i++) {
            Ui.show(sections[i], i == n);
            int color = i == n ? R.color.accent : R.color.muted;
            tabs[i].setSelected(i == n);
            ((ImageView) tabs[i].getChildAt(0)).setColorFilter(make.color(color));
            TextView w = (TextView) tabs[i].getChildAt(1);
            w.setTextColor(make.color(color));
            w.setTypeface(i == n ? Ui.BOLD : Typeface.DEFAULT);
        }
    }

    /** A section: what scrolls, and what always stays under it. */
    LinearLayout page(LinearLayout inner) {
        LinearLayout p = make.box(true);
        ScrollView s = new ScrollView(this); // lying phone, big letters
        s.setFillViewport(true);
        inner.setPadding(make.dp(16), make.dp(12), make.dp(16), make.dp(12));
        s.addView(inner);
        p.addView(s, Ui.size(Ui.FULL, 0, 1));
        return p;
    }

    LinearLayout apps() {
        LinearLayout v = make.box(true);
        v.addView(make.head(text("tab-apps"), text("apps-sub")));
        return page(v);
    }

    LinearLayout camera() {
        LinearLayout v = make.box(true);
        v.addView(make.head("ADB Helper", text("title")));

        LinearLayout card = make.card(false, 14, 14), words = make.box(true);
        card.setMinimumHeight(make.dp(72));
        dot = new View(this);
        card.addView(dot, Ui.size(make.dp(19), make.dp(19), 0));
        title = make.text("", 14, R.color.text, true);
        sub = make.text("", 12, R.color.muted, false);
        sub.setPadding(0, make.dp(3), 0, 0);
        words.setPadding(make.dp(10), 0, 0, 0);
        words.addView(title);
        words.addView(sub);
        card.addView(words, Ui.size(0, Ui.WRAP, 1));
        make.add(v, card, 12);

        conn = make.card(true, 12, 12);
        connTitle = make.add(conn, make.text(text("conn"), 12, R.color.muted, false), 0);
        connTitle.setPadding(0, 0, 0, make.dp(8));
        values = make.box(false);
        ip = value("ip");
        code = value("code");
        make.add(conn, values, 0);
        make.add(v, conn, 12);
        help = make.add(v, make.text(text("help"), 13, R.color.muted, false), 12);
        help.setLineSpacing(0, 1.15f);
        help.setPadding(make.dp(2), 0, make.dp(2), 0);

        panel = make.box(true); // works only with a computer: its choice comes first
        on = new Ui.Row(make, "on", R.drawable.camera, text("tab-cam"), false, this);
        mic = new Ui.Row(make, "mic", R.drawable.mic, text("mic"), false, this);
        facing = new Ui.Seg(make, this, text("front"), text("back"));
        quality = new Ui.Seg(make, this, "720p", "1080p");
        torch = new Ui.Row(make, "torch", R.drawable.torch, text("torch"), true, this);
        mirror = new Ui.Row(make, "mirror", R.drawable.mirror, text("mirror"), true, this);
        make.add(panel, on.card, 0);
        make.add(panel, mic.card, 10);
        make.add(panel, choice(R.drawable.turn, "facing", facing), 10);
        make.add(panel, choice(R.drawable.frame, "quality", quality), 10);
        LinearLayout pair = make.box(false);
        pair.addView(torch.card, Ui.size(0, Ui.FULL, 1));
        LinearLayout.LayoutParams l = Ui.size(0, Ui.FULL, 1);
        l.leftMargin = make.dp(10);
        pair.addView(mirror.card, l);
        make.add(panel, pair, 10);
        make.add(v, panel, 12);

        LinearLayout p = page(v), bottom = make.box(true);
        button = make.button(this);
        bottom.setPadding(make.dp(16), make.dp(6), make.dp(16), make.dp(12));
        bottom.addView(button, Ui.size(Ui.FULL, Ui.WRAP, 0));
        p.addView(bottom, Ui.size(Ui.FULL, Ui.WRAP, 0));
        return p;
    }

    /** A cell of the connection card. */
    TextView value(String name) {
        LinearLayout v = make.box(true);
        v.setBackground(make.shape(make.color(R.color.card2), make.color(R.color.border), 10));
        v.setPadding(make.dp(10), make.dp(8), make.dp(10), make.dp(8));
        v.addView(make.text(text(name), 12, R.color.muted, false));
        TextView t = make.text("", 20, R.color.text, true);
        v.addView(t);
        LinearLayout.LayoutParams l = Ui.size(0, Ui.FULL, name.equals("ip") ? 1.2f : 1);
        if (values.getChildCount() > 0) l.leftMargin = make.dp(8);
        values.addView(v, l);
        return t;
    }

    LinearLayout choice(int icon, String name, Ui.Seg seg) {
        LinearLayout c = make.card(false, 12, 6);
        c.setMinimumHeight(make.dp(60));
        c.addView(make.icon(icon, R.color.muted, 23));
        TextView t = make.text(text(name), 14, R.color.text, true);
        t.setPadding(make.dp(12), 0, make.dp(8), 0);
        c.addView(t, Ui.size(0, Ui.WRAP, 1));
        c.addView(seg, Ui.size(Ui.WRAP, Ui.WRAP, 0));
        return c;
    }

    static JSONObject wish(String key, CamService.Client c) {
        JSONObject j = new JSONObject();
        try {
            if (key.equals("on")) j.put("on", !c.on);
            else if (key.equals("mic")) j.put("mic", !c.sound);
            else if (key.equals("torch")) j.put("torch", !c.torch);
            else if (key.equals("mirror")) j.put("mirror", !c.mirror);
            else if (key.equals("front") || key.equals("back")) j.put("cam", key);
            else j.put("h", Integer.parseInt(key));
        } catch (JSONException e) {
            // never with these values
        }
        return j;
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (!started) begin();
        ui.removeCallbacks(this);
        run();
    }

    @Override
    protected void onNewIntent(Intent i) { // opened again, also by the computer: a stopped camera starts
        super.onNewIntent(i);
        started = asked = false;
        go(0);
    }

    @Override
    protected void onPause() {
        super.onPause();
        ui.removeCallbacks(this);
    }

    boolean has(String p) {
        return checkSelfPermission(p) == android.content.pm.PackageManager.PERMISSION_GRANTED;
    }

    void begin() {
        if (Build.VERSION.SDK_INT < 31) return;
        List<String> need = new ArrayList<>();
        for (String p : new String[] {Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO}) if (!has(p)) need.add(p);
        if (!need.isEmpty() && !asked) {
            asked = true;
            if (Build.VERSION.SDK_INT >= 33 && !has("android.permission.POST_NOTIFICATIONS")) need.add("android.permission.POST_NOTIFICATIONS");
            requestPermissions(need.toArray(new String[0]), 1); // onResume comes again after the answer
            return;
        }
        if (!has(Manifest.permission.CAMERA)) return;
        started = true;
        startForegroundService(new Intent(this, CamService.class));
    }

    /** What the camera does now: OLD, DENIED, STOPPED, PORT, WAITING, LIVE or PAUSED. */
    String mode(CamService s, CamService.Client c) {
        if (Build.VERSION.SDK_INT < 31) return "old";
        if (s == null) return has(Manifest.permission.CAMERA) ? "off" : "denied";
        if (s.state.equals("port")) return "port";
        return c == null || c.video == null ? "wait" : c.on ? "live" : "paused";
    }

    /** Twice a second: what the service does now. */
    @Override
    public void run() {
        CamService s = CamService.live;
        CamService.Client c = s == null ? null : s.client;
        Video w = c == null ? null : c.video;
        String m = mode(s, c);
        boolean talk = m.equals("live") || m.equals("paused");
        if (!m.equals(mode)) {
            mode = m;
            int color = make.color(talk ? R.color.success : m.equals("wait") ? R.color.warning : m.equals("off") ? R.color.muted : R.color.error);
            GradientDrawable g = make.shape(color, 0, 10);
            g.setStroke(make.dp(4), color & 0xffffff | 0x30000000); // the soft ring around the dot
            dot.setBackground(g);
            Ui.set(title, text(m));
            Ui.show(conn, talk || m.equals("wait"));
            Ui.show(connTitle, !talk);
            Ui.show(help, m.equals("wait"));
            Ui.show(panel, talk);
            int p = make.dp(talk ? 6 : 12);
            conn.setPadding(p, p, p, p);
            ip.setTextSize(talk ? 15 : 20);
            code.setTextSize(talk ? 15 : 20);
            Ui.show(button, !m.equals("old") && !m.equals("port"));
            boolean stop = talk || m.equals("wait");
            make.paint(button, text(m.equals("denied") ? "allow" : stop ? "stop" : "start"), m.equals("denied") ? 0 : stop ? R.drawable.stop : R.drawable.play, !stop);
        }
        Ui.set(sub, text(m.equals("paused") ? c.sound ? "paused-sub1" : "paused-sub0" : m + "-sub"));
        String a = CamService.address();
        Ui.set(ip, a.isEmpty() ? text("nonet") : a);
        if (s != null && s.code.length() == 6) Ui.set(code, s.code.substring(0, 3) + " " + s.code.substring(3));
        if (talk) {
            boolean bad = c.sound && (c.micState.equals("denied") || c.micState.equals("error"));
            on.set(c.on, text(c.on ? "on1" : "on0"), true);
            mic.set(c.sound && !bad, text(bad ? "mic-" + c.micState : c.sound ? "mic1" : "mic0"), true);
            facing.choose(c.cam.equals("front") ? 0 : 1);
            quality.choose(c.height == 720 ? 0 : 1);
            boolean lamp = w.hasTorch;
            torch.set(c.torch && lamp, text(!lamp && c.on ? "torch-none" : c.torch && lamp ? "sw1" : "sw0"), lamp);
            mirror.set(c.mirror, text(c.mirror ? "sw1" : "sw0"), true);
        }
        ui.postDelayed(this, 500);
    }

    void change(String key) {
        CamService s = CamService.live;
        CamService.Client c = s == null ? null : s.client;
        if (c != null) c.change(wish(key, c));
        ui.removeCallbacks(this);
        run();
    }

    @Override
    public void pick(View from, int n) {
        change(from == facing ? n == 0 ? "front" : "back" : n == 0 ? "720" : "1080");
    }

    @Override
    public void onClick(View v) {
        String tag = (String) v.getTag();
        if (tag != null && tag.startsWith("tab")) {
            go(tag.charAt(3) - '0');
        } else if (tag != null) {
            change(tag);
        } else if (CamService.live != null) {
            stopService(new Intent(this, CamService.class));
        } else if (refused && !has(Manifest.permission.CAMERA)) {
            startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.parse("package:" + getPackageName())));
        } else {
            asked = false;
            begin();
        }
    }

    @Override
    public void onRequestPermissionsResult(int n, String[] names, int[] answers) {
        super.onRequestPermissionsResult(n, names, answers);
        refused = names.length > 0 && !has(Manifest.permission.CAMERA) && !shouldShowRequestPermissionRationale(Manifest.permission.CAMERA);
    }
}
