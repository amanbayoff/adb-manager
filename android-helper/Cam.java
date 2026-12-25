package io.github.amanbayoff.adbhelper;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.KeyguardManager;
import android.content.DialogInterface;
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
import android.widget.SeekBar;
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
public class Cam extends Activity implements Runnable, View.OnClickListener, Ui.Pick, SeekBar.OnSeekBarChangeListener, DialogInterface.OnClickListener {
    final Handler ui = new Handler(Looper.getMainLooper());
    Ui make;
    LinearLayout[] sections = new LinearLayout[2], tabs = new LinearLayout[2];
    int section;
    Apps apps;
    boolean front; // on the screen
    LinearLayout conn, values, panel, ask, trusted, more;
    ImageView arrow;
    TextView askText, zoomText, lightText;
    SeekBar zoom, light, held; // held: under a finger now
    View dot;
    TextView title, sub, connTitle, ip, code, help;
    Button button;
    Ui.Row on, mic, torch, mirror, lock;
    Ui.Seg facing, quality;
    boolean asked, started, refused; // refused: Android does not ask again, only its settings help
    String mode = "", shown = "", forget; // shown: the names in the list; forget: the one the question is about

    static final String[][] TEXT = { // key, Russian, Uzbek
        {"title", "Камера для ПК", "Kompyuter uchun kamera"},
        {"notif", "Камера доступна компьютеру по коду", "Kamera kompyuterga kod bilan ochiq"},
        {"tab-cam", "Камера", "Kamera"},
        {"tab-apps", "Приложения", "Ilovalar"},
        {"apps-sub", "Приложения телефона", "Telefondagi ilovalar"},
        {"part-list", "Список", "Ro‘yxat"},
        {"part-perms", "Разрешения", "Ruxsatlar"},
        {"find", "Поиск приложения", "Ilova qidirish"},
        {"filter0", "Установленные", "O‘rnatilgan"},
        {"filter1", "Забытые", "Ishlatilmagan"},
        {"filter2", "Системные", "Tizim"},
        {"months", "%d мес.", "%d oy"},
        {"by-size", "По размеру", "Hajm bo‘yicha"},
        {"by-used", "Давно не открывались", "Ko‘p vaqt ochilmagan"},
        {"by-name", "По названию", "Nomi bo‘yicha"},
        {"by-date", "Новые сверху", "Yangilari tepada"},
        {"count", "Приложений: %d", "%d ta ilova"},
        {"loading", "Читаю список…", "Ro‘yxat o‘qilmoqda…"},
        {"unused-for", "Не открывались %d мес.", "%d oydan beri ochilmagan"},
        {"none", "Ничего не найдено", "Hech narsa topilmadi"},
        {"none-unused", "Все приложения недавно открывались", "Hamma ilova yaqinda ochilgan"},
        {"access", "Размер и время последнего запуска не видны", "Hajm va oxirgi ishlatilgan vaqt ko‘rinmayapti"},
        {"access-sub", "Подключите телефон к ADB Manager: он даст разрешение сам. Или включите «ADB Helper» в настройках.",
            "Telefonni ADB Manager’ga ulang: ruxsatni o‘zi beradi. Yoki sozlamada «ADB Helper»ni yoqing."},
        {"danger", "Осторожно", "Ehtiyot bo‘ling"},
        {"danger-sub", "Без приложений с пометкой «Важно» телефон может перестать работать.", "«Muhim» ilovalar o‘chirilsa, telefon ishlamay qolishi mumkin."},
        {"why-system", "Важно: нужно для работы телефона", "Muhim: telefon ishlashi uchun kerak"},
        {"why-apps", "Важно: нужно другим приложениям", "Muhim: boshqa ilovalarga kerak"},
        {"why-calls", "Важно: нужно для звонков", "Muhim: qo‘ng‘iroqlar uchun kerak"},
        {"why-home", "Важно: главный экран", "Muhim: bosh ekran"},
        {"why-keys", "Важно: клавиатура", "Muhim: klaviatura"},
        {"frozen", "Заморожено", "Muzlatilgan"},
        {"installed", "Установлено: %s", "O‘rnatilgan: %s"},
        {"never", "Ни разу не открывалось", "Hech qachon ochilmagan"},
        {"today", "Сегодня", "Bugun"},
        {"yesterday", "Вчера", "Kecha"},
        {"days-ago", "%d дн. назад", "%d kun oldin"},
        {"months-ago", "%d мес. назад", "%d oy oldin"},
        {"gb", "ГБ", "GB"},
        {"mb", "МБ", "MB"},
        {"kb", "КБ", "KB"},
        {"tick", "Отметить: %s", "Belgilash: %s"},
        {"picked", "Отмечено: %d", "%d ta belgilandi"},
        {"picked-sub", "Удалить или заморозить можно в ADB Manager на компьютере", "O‘chirish yoki muzlatish kompyuterda, ADB Manager’da tanlanadi"},
        {"clear", "Сбросить", "Tozalash"},
        {"perm0", "Камера", "Kamera"},
        {"perm0-sub", "Могут снимать фото и видео", "Rasm va video olishi mumkin"},
        {"perm1", "Микрофон", "Mikrofon"},
        {"perm1-sub", "Могут записывать звук", "Ovoz yozishi mumkin"},
        {"perm2", "Местоположение", "Joylashuv"},
        {"perm2-sub", "Могут узнать, где вы", "Qayerdaligingizni bilishi mumkin"},
        {"perm3", "SMS", "SMS"},
        {"perm3-sub", "Могут читать и отправлять сообщения", "Xabarlarni o‘qishi va yuborishi mumkin"},
        {"perms-hint", "Какие приложения получили важные разрешения. Забрать разрешение сразу у нескольких можно в ADB Manager.",
            "Qaysi ilovalar muhim ruxsatlarni olgan. Ruxsatni bir nechta ilovadan birdan olish ADB Manager’da."},
        {"perm-hint", "Нажмите на приложение: откроются настройки Android, там разрешение можно забрать.",
            "Ilovani bossangiz, Android sozlamasi ochiladi, ruxsatni o‘sha yerda olasiz."},
        {"perm-count", "Приложений с разрешением: %d", "%d ta ilovaga ruxsat berilgan"},
        {"system-too", "Системных приложений: %d", "Tizim ilovalari: %d ta"},
        {"show", "Показать", "Ko‘rsatish"},
        {"hide", "Скрыть", "Yashirish"},
        {"unused-months", "Не открывалось %d мес.", "%d oydan beri ochilmagan"},
        {"in-use", "Только во время использования", "Faqat ishlatilganda"},
        {"always", "Всегда, даже когда закрыто", "Doim, yopiq bo‘lsa ham"},
        {"granted", "Разрешено", "Ruxsat berilgan"},
        {"go-back", "Назад", "Orqaga"},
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
        {"paused", "Камера выключена, связь с компьютером есть", "Kamera o‘chiq, kompyuter bilan aloqa bor"},
        {"pc", "Компьютер", "Kompyuter"},
        {"live-short", "Камера передаётся", "Kamera uzatilmoqda"},
        {"paused-short", "Камера выключена", "Kamera o‘chiq"},
        {"cam-off", "Выкл. камеру", "Kamerani o‘chirish"},
        {"cam-on", "Вкл. камеру", "Kamerani yoqish"},
        {"mic-off", "Выкл. микрофон", "Mikrofonni o‘chirish"},
        {"mic-on", "Вкл. микрофон", "Mikrofonni yoqish"},
        {"ask", "Запомнить компьютер «%s»?", "«%s» kompyuterini eslab qolaymi?"},
        {"ask-sub", "В следующий раз он подключится без кода. Забыть его можно здесь же, когда камера не передаётся.",
            "Keyingi safar u kodsiz ulanadi. Uni shu yerda, kamera uzatilmayotganda unutish mumkin."},
        {"yes", "Запомнить", "Eslab qolish"},
        {"no", "Нет", "Yo‘q"},
        {"trusted", "ДОВЕРЕННЫЕ КОМПЬЮТЕРЫ", "ISHONCHLI KOMPYUTERLAR"},
        {"since", "Без кода с %s", "%s dan beri kodsiz"},
        {"forget", "Забыть", "Unutish"},
        {"forget-ask", "Забыть компьютер «%s»? Для подключения ему снова понадобится код.", "«%s» kompyuteri unutilsinmi? Ulanishi uchun yana kod kerak bo‘ladi."},
        {"cancel", "Отмена", "Bekor qilish"},
        {"more", "Настройки изображения", "Tasvir sozlamalari"},
        {"zoom", "Приближение", "Yaqinlashtirish"},
        {"light", "Яркость", "Yorug‘lik"},
        {"lock", "Фиксация фокуса", "Fokusni qotirish"},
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
        apps = new Apps(this);
        if (b != null) apps.load(b);
        sections[1] = apps.root;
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
        apps.save(b);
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
        if (front && n == 1) apps.shown();
        else apps.hidden();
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

        ask = make.card(true, 14, 12);
        askText = make.text("", 14, R.color.text, true);
        make.add(ask, askText, 0);
        make.add(ask, make.text(text("ask-sub"), 12, R.color.muted, false), 4);
        LinearLayout answers = make.box(false);
        answers.addView(small("yes", "yes", true));
        answers.addView(small("no", "no", false));
        make.add(ask, answers, 10);
        make.add(v, ask, 12);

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
        trusted = make.card(true, 14, 12);
        make.add(v, trusted, 12);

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
        make.add(panel, picture(), 10);
        make.add(v, panel, 12);

        LinearLayout p = page(v), bottom = make.box(true);
        button = make.button(this);
        bottom.setPadding(make.dp(16), make.dp(6), make.dp(16), make.dp(12));
        bottom.addView(button, Ui.size(Ui.FULL, Ui.WRAP, 0));
        p.addView(bottom, Ui.size(Ui.FULL, Ui.WRAP, 0));
        return p;
    }

    /** Zoom, light and focus: folded until somebody needs them. */
    LinearLayout picture() {
        LinearLayout c = make.card(true, 12, 0), top = make.box(false);
        top.setMinimumHeight(make.dp(60));
        top.addView(make.icon(R.drawable.tune, R.color.muted, 23));
        TextView t = make.text(text("more"), 14, R.color.text, true);
        t.setPadding(make.dp(12), 0, make.dp(8), 0);
        top.addView(t, Ui.size(0, Ui.WRAP, 1));
        arrow = make.icon(R.drawable.down, R.color.muted, 20);
        top.addView(arrow);
        top.setTag("more");
        top.setOnClickListener(this);
        make.add(c, top, 0);
        more = make.box(true);
        zoomText = make.add(more, make.text("", 14, R.color.text, false), 0);
        zoom = make.add(more, slider("zoom"), 0);
        lightText = make.add(more, make.text("", 14, R.color.text, false), 4);
        light = make.add(more, slider("light"), 0);
        lock = new Ui.Row(make, "lock", R.drawable.focus, text("lock"), false, this);
        lock.card.setPadding(0, 0, 0, 0);
        lock.card.setBackground(make.touch(make.shape(make.color(R.color.card), 0, 0)));
        make.add(more, lock.card, 0);
        more.setVisibility(View.GONE);
        make.add(c, more, 0);
        return c;
    }

    SeekBar slider(String name) {
        SeekBar s = new SeekBar(this);
        s.setMinimumHeight(make.dp(48));
        s.setContentDescription(text(name));
        s.setOnSeekBarChangeListener(this);
        return s;
    }

    /** A button inside a card. */
    TextView small(String name, String tag, boolean main) {
        TextView t = make.text(text(name), 13, main ? R.color.ink : R.color.text, true);
        t.setGravity(Gravity.CENTER);
        t.setMinHeight(make.dp(48));
        t.setPadding(make.dp(16), 0, make.dp(16), 0);
        t.setBackground(make.touch(main ? make.shape(make.color(R.color.accent), 0, 10) : make.shape(make.color(R.color.card), make.color(R.color.border), 10)));
        t.setTag(tag);
        t.setOnClickListener(this);
        LinearLayout.LayoutParams l = Ui.size(Ui.WRAP, Ui.WRAP, 0);
        l.rightMargin = make.dp(8);
        t.setLayoutParams(l);
        return t;
    }

    /** Computers that need no code; made anew only when they change. */
    void list(boolean visible) {
        List<Trust.Pc> all = visible ? Trust.all(this) : new ArrayList<Trust.Pc>();
        StringBuilder names = new StringBuilder();
        for (Trust.Pc p : all) names.append(p.name).append('\n').append(p.since).append('\n');
        Ui.show(trusted, !all.isEmpty());
        if (shown.contentEquals(names)) return;
        shown = names.toString();
        trusted.removeAllViews();
        make.add(trusted, make.text(text("trusted"), 12, R.color.muted, false), 0);
        for (Trust.Pc p : all) {
            LinearLayout row = make.box(false), words = make.box(true);
            row.addView(make.icon(R.drawable.pc, R.color.muted, 23));
            words.setPadding(make.dp(12), 0, make.dp(8), 0);
            words.addView(make.text(p.name, 14, R.color.text, true));
            words.addView(make.text(String.format(text("since"), new java.text.SimpleDateFormat("dd.MM.yyyy", Locale.ROOT).format(p.since)), 12, R.color.muted, false));
            row.addView(words, Ui.size(0, Ui.WRAP, 1));
            TextView b = small("forget", "forget:" + p.name, false);
            ((LinearLayout.LayoutParams) b.getLayoutParams()).rightMargin = 0;
            row.addView(b);
            make.add(trusted, row, 10);
        }
    }

    @Override
    public void onClick(DialogInterface d, int which) { // "forget" was confirmed
        Trust.forget(this, forget);
    }

    void answer(boolean yes) {
        CamService s = CamService.live;
        CamService.Client c = s == null ? null : s.client;
        if (c == null) return;
        if (!yes) {
            c.asked = true;
            return;
        }
        if (Build.VERSION.SDK_INT >= 27) { // the window stands over the lock screen: only the owner may decide for long
            KeyguardManager k = (KeyguardManager) getSystemService(KEYGUARD_SERVICE);
            if (k.isKeyguardLocked()) {
                k.requestDismissKeyguard(this, null);
                return;
            }
        }
        new Remember(c).start();
    }

    /** Off the window's thread: it calculates and sends. */
    static class Remember extends Thread {
        final CamService.Client c;

        Remember(CamService.Client c) {
            this.c = c;
        }

        @Override
        public void run() {
            c.remember();
        }
    }

    @Override
    public void onProgressChanged(SeekBar b, int n, boolean mine) {
        CamService s = CamService.live;
        CamService.Client c = s == null ? null : s.client;
        Video w = c == null ? null : c.video;
        if (!mine || w == null) return;
        try {
            JSONObject j = new JSONObject();
            if (b == zoom && w.zooms != null) j.put("zoom", w.zooms.getLower() + n / 10.0);
            if (b == light && w.lights != null) j.put("light", w.lights.getLower() + n);
            c.change(j);
        } catch (JSONException e) {
            // never with these values
        }
        words(c, w);
    }

    @Override
    public void onStartTrackingTouch(SeekBar b) {
        held = b;
    }

    @Override
    public void onStopTrackingTouch(SeekBar b) {
        held = null;
    }

    void words(CamService.Client c, Video w) {
        Ui.set(zoomText, text("zoom") + ": " + String.format(Locale.ROOT, "%.1f×", c.zoom));
        Ui.set(lightText, text("light") + ": " + String.format(Locale.ROOT, c.light == 0 ? "%.1f" : "%+.1f", c.light * w.lightStep));
    }

    /** The folded card: only what this camera can. */
    void picture(CamService.Client c, Video w) {
        android.util.Range<Float> z = w.zooms;
        android.util.Range<Integer> l = w.lights;
        boolean on = c.on;
        Ui.show(zoom, z != null);
        Ui.show(zoomText, z != null);
        Ui.show(light, l != null);
        Ui.show(lightText, l != null);
        zoom.setEnabled(on);
        light.setEnabled(on);
        if (z != null && held != zoom) {
            zoom.setMax((int) Math.round((Math.min(10, z.getUpper()) - z.getLower()) * 10)); // further only a blur
            zoom.setProgress((int) Math.round((c.zoom - z.getLower()) * 10));
        }
        if (l != null && held != light) {
            light.setMax(l.getUpper() - l.getLower());
            light.setProgress(c.light - l.getLower());
        }
        lock.set(c.lock && w.canLock, text(!w.canLock ? "torch-none" : c.lock ? "sw1" : "sw0"), w.canLock && on);
        words(c, w);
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
            else if (key.equals("lock")) j.put("lock", !c.lock);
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
        front = true;
        if (section == 1) apps.shown();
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
        front = false;
        apps.hidden();
        ui.removeCallbacks(this);
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (section == 1 && apps.back()) return;
        super.onBackPressed();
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
        Ui.set(sub, talk ? c.who() + " · " + time(c.time()) : text(m + "-sub"));
        boolean stranger = talk && c.stranger();
        if (stranger) Ui.set(askText, String.format(text("ask"), c.pc));
        Ui.show(ask, stranger);
        list(!talk);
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
            picture(c, w);
            mirror.set(c.mirror, text(c.mirror ? "sw1" : "sw0"), true);
        }
        ui.postDelayed(this, 500);
    }

    static String time(long ms) {
        long s = ms / 1000;
        return s < 3600 ? String.format(Locale.ROOT, "%02d:%02d", s / 60, s % 60) : String.format(Locale.ROOT, "%d:%02d:%02d", s / 3600, s / 60 % 60, s % 60);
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
        } else if ("more".equals(tag)) {
            boolean open = more.getVisibility() != View.VISIBLE;
            Ui.show(more, open);
            arrow.setRotation(open ? 180 : 0);
        } else if ("yes".equals(tag) || "no".equals(tag)) {
            answer(tag.equals("yes"));
            ui.removeCallbacks(this);
            run();
        } else if (tag != null && tag.startsWith("forget:")) {
            forget = tag.substring(7);
            new AlertDialog.Builder(this).setMessage(String.format(text("forget-ask"), forget))
                    .setPositiveButton(text("forget"), this).setNegativeButton(text("cancel"), null).show();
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
