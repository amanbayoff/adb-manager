package io.github.amanbayoff.adbhelper;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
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
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONException;
import org.json.JSONObject;

/** The window of ADB Helper: address and code for the computer, controls of the camera. Opened by hand or by `am start -n`. */
public class Cam extends Activity implements Runnable, View.OnClickListener {
    final Handler ui = new Handler(Looper.getMainLooper());
    static final String[] KEYS = {"on", "mic", "front", "back", "720", "1080", "torch", "mirror"};
    TextView ip, code, state, help;
    Button button;
    View panel;
    final Button[] keys = new Button[KEYS.length];
    boolean asked, started;

    static final String[][] TEXT = { // key, Russian, Uzbek
        {"title", "Камера для ПК", "Kompyuter uchun kamera"},
        {"notif", "Камера доступна компьютеру по коду", "Kamera kompyuterga kod bilan ochiq"},
        {"stop", "Остановить", "To'xtatish"},
        {"start", "Запустить", "Ishga tushirish"},
        {"ip", "IP-адрес", "IP manzil"},
        {"code", "Код", "Kod"},
        {"help", "Введите адрес и код в ADB Manager на компьютере, в разделе «Камера». Телефон и компьютер должны быть в одной сети Wi-Fi. По USB вводить ничего не нужно.",
            "Manzil va kodni kompyuterdagi ADB Manager'ning «Kamera» bo'limiga kiriting. Telefon va kompyuter bitta Wi-Fi tarmog'ida bo'lsin. USB orqali hech narsa kiritish shart emas."},
        {"wait", "Ожидание компьютера…", "Kompyuter kutilmoqda…"},
        {"live", "Камера передаётся. Экран можно выключить.", "Kamera uzatilmoqda. Ekranni o'chirsa bo'ladi."},
        {"paused", "Камера выключена, связь с компьютером есть", "Kamera o'chiq, kompyuter bilan aloqa bor"},
        {"on1", "Камера включена", "Kamera yoqilgan"},
        {"on0", "Камера выключена", "Kamera o'chiq"},
        {"mic1", "Микрофон включён", "Mikrofon yoqilgan"},
        {"mic0", "Микрофон выключен", "Mikrofon o'chiq"},
        {"mic-denied", "Микрофон: нет разрешения", "Mikrofon: ruxsat yo'q"},
        {"mic-error", "Микрофон занят", "Mikrofon band"},
        {"front", "Передняя", "Old kamera"},
        {"back", "Задняя", "Orqa kamera"},
        {"torch", "Фонарик", "Chiroq"},
        {"mirror", "Зеркало", "Ko'zgu"},
        {"off", "Остановлено", "To'xtatilgan"},
        {"port", "Не удалось начать: порт занят. Перезапустите телефон.", "Boshlab bo'lmadi: port band. Telefonni qayta yoqing."},
        {"denied", "Нет разрешения на камеру. Нажмите «Запустить» и разрешите доступ.", "Kameraga ruxsat yo'q. «Ishga tushirish»ni bosib, ruxsat bering."},
        {"old", "Нужен Android 12 или новее", "Android 12 yoki yangirog'i kerak"},
        {"nonet", "нет Wi-Fi", "Wi-Fi yo'q"},
    };

    static String text(String key) {
        for (String[] t : TEXT) if (t[0].equals(key)) return t[Locale.getDefault().getLanguage().equals("uz") ? 2 : 1];
        return key;
    }

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (Build.VERSION.SDK_INT >= 27) { // the computer can start it on a locked phone
            setShowWhenLocked(true);
            setTurnScreenOn(true);
        }
        float d = getResources().getDisplayMetrics().density;
        LinearLayout v = new LinearLayout(this);
        v.setOrientation(LinearLayout.VERTICAL);
        v.setGravity(Gravity.CENTER);
        v.setBackgroundColor(Color.rgb(20, 23, 30));
        v.setPadding((int) (28 * d), (int) (28 * d), (int) (28 * d), (int) (28 * d));
        line(v, text("title"), 24, Color.WHITE).setTypeface(Typeface.DEFAULT_BOLD);
        line(v, text("ip"), 14, Color.GRAY);
        ip = line(v, "", 30, Color.WHITE);
        line(v, text("code"), 14, Color.GRAY);
        code = line(v, "", 44, Color.rgb(110, 160, 255));
        code.setLetterSpacing(0.15f);
        state = line(v, "", 16, Color.rgb(120, 210, 140));
        help = line(v, text("help"), 14, Color.LTGRAY);
        LinearLayout p = new LinearLayout(this); // works only with a computer: its choice comes first
        p.setOrientation(LinearLayout.VERTICAL);
        p.setPadding(0, (int) (8 * d), 0, (int) (16 * d));
        for (int i = 0; i < KEYS.length; i += 2) {
            LinearLayout row = new LinearLayout(this);
            row.addView(key(i, d));
            row.addView(key(i + 1, d));
            p.addView(row);
        }
        v.addView(p);
        panel = p;
        button = new Button(this);
        button.setOnClickListener(this);
        v.addView(button);
        ScrollView all = new ScrollView(this); // lying phone, big letters
        all.setFillViewport(true);
        all.setBackgroundColor(Color.rgb(20, 23, 30));
        all.addView(v);
        setContentView(all);
    }

    Button key(int i, float d) {
        Button b = keys[i] = new Button(this);
        b.setAllCaps(false);
        b.setTextSize(15);
        b.setMinHeight((int) (56 * d));
        b.setStateListAnimator(null);
        b.setTag(KEYS[i]);
        b.setOnClickListener(this);
        LinearLayout.LayoutParams l = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1);
        l.setMargins((int) (4 * d), (int) (4 * d), (int) (4 * d), (int) (4 * d));
        b.setLayoutParams(l);
        return b;
    }

    void paint(int i, String s, boolean on, boolean can) {
        Button b = keys[i];
        set(b, s);
        b.setEnabled(can);
        b.setAlpha(can ? 1 : 0.4f);
        if (b.getBackground() instanceof GradientDrawable && b.isSelected() == on) return;
        b.setSelected(on); // also read aloud by TalkBack
        b.setTextColor(on ? Color.rgb(10, 20, 40) : Color.WHITE);
        GradientDrawable g = new GradientDrawable();
        g.setCornerRadius(12 * getResources().getDisplayMetrics().density);
        g.setColor(on ? Color.rgb(110, 160, 255) : Color.rgb(45, 50, 62));
        b.setBackground(g);
    }

    static void set(TextView t, String s) {
        if (!s.contentEquals(t.getText())) t.setText(s);
    }

    TextView line(LinearLayout v, String s, int sp, int color) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setGravity(Gravity.CENTER);
        t.setPadding(0, sp / 2, 0, sp / 2);
        v.addView(t);
        return t;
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

    /** Twice a second: what the service does now. */
    @Override
    public void run() {
        CamService s = CamService.live;
        String a = CamService.address();
        CamService.Client c = s == null ? null : s.client;
        Video w = c == null ? null : c.video;
        set(ip, a.isEmpty() ? text("nonet") : a);
        set(code, s == null ? "—" : s.code);
        set(state, text(Build.VERSION.SDK_INT < 31 ? "old" : s != null ? w != null && !c.on ? "paused" : s.state
                : has(Manifest.permission.CAMERA) ? "off" : "denied"));
        set(button, text(s == null ? "start" : "stop"));
        button.setEnabled(Build.VERSION.SDK_INT >= 31);
        help.setVisibility(w == null ? View.VISIBLE : View.GONE);
        panel.setVisibility(w == null ? View.GONE : View.VISIBLE);
        if (w != null) {
            boolean bad = c.sound && (c.micState.equals("denied") || c.micState.equals("error"));
            paint(0, text(c.on ? "on1" : "on0"), c.on, true);
            paint(1, text(bad ? "mic-" + c.micState : c.sound ? "mic1" : "mic0"), c.sound && !bad, true);
            paint(2, text("front"), c.cam.equals("front"), true);
            paint(3, text("back"), c.cam.equals("back"), true);
            paint(4, "720p", c.height == 720, true);
            paint(5, "1080p", c.height == 1080, true);
            paint(6, text("torch"), c.torch && w.hasTorch, w.hasTorch);
            paint(7, text("mirror"), c.mirror, true);
        }
        ui.postDelayed(this, 500);
    }

    @Override
    public void onClick(View v) {
        if (v.getTag() != null) {
            CamService s = CamService.live;
            CamService.Client c = s == null ? null : s.client;
            if (c != null) c.change(wish((String) v.getTag(), c));
            ui.removeCallbacks(this);
            run();
            return;
        }
        if (CamService.live != null) {
            stopService(new Intent(this, CamService.class));
        } else {
            asked = false;
            begin();
        }
    }
}
