# ADB Manager

Windows uchun oddiy dastur: Android telefonni kompyuterdan boshqarish. Root kerak emas, bepul va ochiq.

Nima qila oladi:
- **Приложения**: o'rnatish (APK, split APK, XAPK), o'chirish, muzlatish, qaytarish, APK nusxasini saqlash, ruxsatlar;
- **Лишние приложения**: keraksiz ilovalarni izohi va xavf darajasi bilan ko'rsatadi, qaytarib bo'ladi;
- **Перенос телефона**: eski telefondan yangisiga ilovalar, rasmlar, hujjatlar, musiqa, kontaktlar; kontakt, SMS va qo'ng'iroqlarni kompyuterga saqlash;
- **Трансляция экрана**: telefon ekrani yoki bitta ilova kompyuterda alohida oynada (scrcpy);
- **Камера**: telefon kompyuterga veb-kamera va mikrofon bo'ladi (Windows 11, Android 12+), USB yoki Wi‑Fi orqali;
- **Действия с телефоном**: ekranni yoqish/o'chirish, qayta yuklash, o'chirish;
- **Файлы**, skrinshot, ekran yozuvi, terminal, LogCat, diagnostika, jonli grafiklar;
- **Сценарии**: bir necha qadamni bitta yoki bir nechta telefonda birdaniga bajarish.

Interfeys ikki tilda: rus (birlamchi) va o'zbek (lotin). Til **Настройки → Общие** (**Sozlamalar → Umumiy**) bo'limida almashtiriladi va saqlanadi; dasturni qayta ishga tushirish shart emas.

## Yuklab olish

**O'rnatuvchi (tavsiya etiladi):** [Releases](https://github.com/amanbayoff/adb-manager/releases) sahifasidan `adb-manager-setup.exe` ni yuklab oling va ishga tushiring. Administrator huquqi kerak emas; dastur `%LOCALAPPDATA%\Programs\adb-manager` ga o'rnatiladi, `adb.exe` ham birga keladi. Windows SmartScreen ogohlantirsa: **Подробнее → Выполнить в любом случае**.

**Portativ variant:**
1. Releases sahifasidan `adb-manager-windows.zip` faylini yuklab oling.
2. Arxivni istalgan papkaga oching (ichida `adb-manager.exe`, `adb.exe`, `AdbWinApi.dll`, `AdbWinUsbApi.dll`, `helper\adb-helper.apk`, `scrcpy\` va `qt\` papkalari bor).
3. `adb-manager.exe` ni ishga tushiring.

Agar faqat `adb-manager.exe` ni yuklasangiz, `adb.exe` va ikki DLL faylni (Google Platform-Tools) shu papkaga qo'ying yoki PATH ga qo'shing.

## Telefonda USB orqali tuzatishni yoqish

1. **Sozlamalar → Telefon haqida** bo'limini oching.
2. **Build raqami** (Номер сборки) ustiga **7 marta** bosing — "Siz dasturchisiz" degan xabar chiqadi.
3. **Sozlamalar → Dasturchi sozlamalari** ga kiring.
4. **USB orqali tuzatish** (USB debugging) ni yoqing.
5. Telefonni kabel bilan kompyuterga ulang va telefonda chiqqan oynada **ruxsat bering** ("Doim ruxsat berish" belgisini qo'yish mumkin).

Agar qurilma yonida "нет разрешения" va "Нет разрешения: подтвердите запрос на экране телефона…" yozuvi chiqsa — telefon ekranidagi so'rovni tasdiqlang va yuqoridagi **Найти телефон** tugmasini bosing. "не в сети" bo'lsa — kabelni qayta ulang.

## Foydalanish

Chapda bo'limlar, tepada qidiruv (Ctrl+K), chap yuqorida telefon tanlanadi.

- **Обзор**: telefon holati, batareya, xotira, tezkor amallar, «Действия с телефоном» menyusi.
- **Устройства**: ulangan telefonlar, Wi‑Fi (IP, juftlash kodi yoki QR), «Перейти на Wi‑Fi», «Несколько телефонов». Avval Wi‑Fi orqali ulangan telefon o'zi qayta ulanadi.
- **Приложения**: ro'yxatdan ilovalarni belgilang va amalni tanlang; o'ng tugma menyusi ham bor. Oddiy ilova to'liq o'chadi (oldin APK nusxasi saqlanadi), tizim ilovasi yashiriladi va «Удалённые» → «Восстановить» orqali qaytadi (Android 17 va yangisida muzlatiladi: «Отключённые» → «Включить»). Hajm, kesh, sana va oxirgi ochilgan vaqt bo'yicha saralanadi. «Ещё» → «Разрешения»: bitta ruxsatni ko'p ilovadan birdan olish (qaytarish «Журнал»da).
- **Лишние приложения** (Приложения ichida): «Безопасные» ro'yxatini bitta tugma bilan belgilash mumkin. Ro'yxat internetdan olinadi ([Universal Android Debloater](https://github.com/Universal-Debloater-Alliance/universal-android-debloater-next-generation)).
- **Файлы**: telefon xotirasi, ikki tomonga nusxalash, xotira tahlili, rasm va videolar nusxasi.
- **Трансляция экрана**: ekranni boshqarish va ilovani alohida oynada ochish (Android 10+), «Клавиатура для всех языков» (kirill harflari uchun). Ilovani o'ng tugma → «Ярлык на рабочем столе» bilan ish stoliga chiqarish mumkin.
- **Инструменты**: skrinshot, ekran yozuvi, tugmalar, DNS orqali reklamani bloklash, ssenariylar, terminal.
- **Диагностика**: telefon tekshiruvi, sensorlar, ekran testi, monitor grafiklari, tezlashtirish. Kadrlar soni faqat Android hisoblaydigan ilovalarda ko'rinadi (ko'p o'yinlarda «—»).
- **Журнал**: amallar tarixi va qaytarish.

### Telefon kamera va mikrofon o'rnida

1. **Камера** sahifasida **Установить** ni bosing: Windows'ga kamera va (xohlasangiz) VB-CABLE mikrofon drayveri o'rnatiladi. VB-CABLE'dan keyin kompyuterni qayta yoqing.
2. Telefonni USB yoki QR orqali ulab, **Включить камеру** ni bosing. Telefonga kichik «ADB Helper» ilovasi o'rnatiladi.
3. Zoom, Teams, Telegram yoki brauzerda «ADB Manager (Windows Virtual Camera)» kamerasini va «CABLE Output» mikrofonini tanlang. Kamera ADB Manager ochiq paytda ko'rinadi.

Kabelsiz: telefonda «ADB Helper»ni oching, ekrandagi IP va kodni kompyuterga kiriting (bitta Wi‑Fi). Video tarmoqda shifrlanmaydi. Old/orqa kamera, 720p/1080p, tasvir, mikrofon, ko'zgu va chiroq uzatish paytida ham kompyuterdan, ham telefondagi ADB Helper oynasidan boshqariladi. Telefon kompyuterni eslab qolsa, keyingi safar kod kerak emas.

### Telefonni ko'chirish

1. Ikkala telefonni kabel bilan ulang va USB orqali tuzatishni yoqing.
2. **Перенос телефона** da eski va yangi telefonni tanlang, kerakli narsalarni belgilang, **Перенести** ni bosing.
3. Yangi telefon kontaktlarni qayerga saqlashni so'raydi: tasdiqlang.

Eski telefondan hech narsa o'chmaydi, yangisidagi fayllar ustiga yozilmaydi. Uzilib qolsa, tugmani qayta bosing: ko'chirilganlari o'tkazib yuboriladi.

Ko'chmaydi: WhatsApp/Telegram yozishmalari, ilovalar ichidagi ma'lumotlar, parollar, akkauntlar. SMS va qo'ng'iroqlar faqat kompyuterga saqlanadi.

**Сохранить на компьютер** hosil qiladigan fayllar: `contacts.vcf`, `messages.html` (brauzerda o'qish), `sms.xml` va `calls.xml` (bepul SMS Backup & Restore ilovasi bilan qaytarish). Ular parolsiz: ehtiyot joyda saqlang. MMS, RCS va kontakt rasmlari saqlanmaydi. Ba'zi telefonlar SMS yoki qo'ng'iroqlarni o'qishga ruxsat bermasligi mumkin: dastur buni aytadi.

## Ogohlantirish

Ba'zi tizim ilovalari (SystemUI, Sozlamalar, launcher, telefon, Google Play xizmatlari, klaviatura, `com.android.providers.*` va boshqalar) telefon ishlashi uchun zarur. Ro'yxatda ular qizil rangda ko'rsatiladi. Ularni o'chirsangiz yoki muzlatsangiz, telefon **yuklanmay qolishi** (bootloop) mumkin — tanlanganlar orasida shunday ilova bo'lsa, dastur darhol "ВНИМАНИЕ" ogohlantirishini chiqaradi (standart javob — **Нет**). Nima qilayotganingizni bilmasangiz, ularga tegmang. Barcha amallar o'z xavf-xataringizga.

## Настройки

Til (rus/o'zbek), mavzu, rang, shrift, adb manbai, Windows bilan ishga tushish, kesh, yangilanish. **Компоненты** da scrcpy, adb va keraksiz ilovalar ro'yxatini yangilash. **О программе** da versiya va litsenziyalar.

Dastur MIT litsenziyasida. Birga keladi: Qt/PySide6 (LGPL-3.0, `qt\` papkasi), scrcpy (Apache-2.0, `scrcpy\` papkasi), VB-CABLE (VB-Audio, `vb-cable\` papkasi).

VB-CABLE is a donationware, all participations are welcome. Manba: www.vb-cable.com. Tashkilotlar dasturni xodimlariga tarqatsa, VB-CABLE litsenziyasini sotib olishi kerak.

## Log va sozlamalar

`adb-manager.log` (amallar tarixi) va `settings.json` (sozlamalar, Wi‑Fi tarixi, tezkor buyruqlar) dastur papkasida saqlanadi. Agar u papkaga yozib bo'lmasa (masalan, `C:\Program Files`), ular `%APPDATA%\adb-manager` papkasiga yoziladi (Windows'da Win+R → `%APPDATA%\adb-manager`).

## Yangilash

Dastur ishga tushganda yangi versiyani o'zi tekshiradi. Qo'lda: **Настройки → О программе** dagi **Проверить сейчас** — "у вас последняя версия", "нет соединения" yoki GitHub xatosi haqida aniq javob beradi. Rozilik bersangiz, yangilanish yuklab olinadi va dastur qayta ishga tushadi.

**Faqat o'zgargan qismlar yuklanadi (delta).** Har bir release'da `adb-manager.exe.json` manifesti bor: exe bo'laklarga bo'lingan va har birining SHA-256 qiymati yozilgan. Dastur o'z exe faylini xuddi shunday bo'laklaydi, bor bo'laklarni qayta ishlatadi va faqat yetishmaganlarini yuklaydi (1.x dan 2.0 ga o'tishda deyarli hammasi, chunki dastur ichi yangi). Yuklash uzilsa, keyingi safar qolgan joyidan davom etadi. Har bir bo'lak va yig'ilgan fayl tekshiriladi, mos kelmasa hech narsa o'rnatilmaydi. Yangi versiya avval o'zini sinaydi (`--selftest`); ishga tushmasa, eski versiya qaytariladi. Delta yuklash faqat GitHub'ning HTTPS manzillaridan bo'ladi. Uzilish bo'lsa, "Проверить сейчас" bilan qayta urinib ko'ring: yuklangan qismlar saqlangan. Manifest bo'lmagan eski release'lar uchun butun fayl yuklanadi (1.0.0 dan 1.1.0 ga o'tishda ham shunday).

Yangilangandan keyin birinchi ishga tushishda bir marta "Что нового" oynasi chiqadi.

## Manba koddan ishga tushirish

Python 3.12 kerak:

```
pip install -r requirements.txt
python main_qt.py
```

Testlar (exe yig'ish buyrug'i `.github/workflows/build.yml` da):

```
pip install -r requirements-dev.txt
pytest -q

```

Yangi reliz: `v1.0.1` kabi tag qo'ying va push qiling — GitHub Actions exe, o'rnatuvchi (Inno Setup) va zip faylni Releases ga joylaydi (`adbcore.py` dagi `VERSION` ni ham yangilang).
