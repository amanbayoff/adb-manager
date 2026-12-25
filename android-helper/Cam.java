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
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** "ADB Manager Camera": the address and the code for the computer. Opened by hand or by `am start -n`. */
public class Cam extends Activity implements Runnable, View.OnClickListener {
    final Handler ui = new Handler(Looper.getMainLooper());
    TextView ip, code, state;
    Button button;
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
        line(v, text("help"), 14, Color.LTGRAY);
        button = new Button(this);
        button.setOnClickListener(this);
        v.addView(button);
        setContentView(v);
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
        ip.setText(a.isEmpty() ? text("nonet") : a);
        code.setText(s == null ? "—" : s.code);
        state.setText(text(Build.VERSION.SDK_INT < 31 ? "old" : s != null ? s.state : has(Manifest.permission.CAMERA) ? "off" : "denied"));
        button.setText(text(s == null ? "start" : "stop"));
        button.setEnabled(Build.VERSION.SDK_INT >= 31);
        ui.postDelayed(this, 500);
    }

    @Override
    public void onClick(View v) {
        if (CamService.live != null) {
            stopService(new Intent(this, CamService.class));
        } else {
            asked = false;
            begin();
        }
    }
}
