# ADB va Fastboot hujjatlari (agent uchun)

**Qoida:** ADB yoki fastboot bilan bog'liq har qanday yangi funksiya, vazifa yoki tuzatishdan OLDIN shu indeksni o'qi, so'ng kerakli faylni oching. Hujjatda yo'q buyruq yoki bayroqni o'ylab topma: avval shu yerdan tekshir; topilmasa, asl havolani o'qi (pastda) yoki egasiga ayt.

Bu fayllar — qisqa o'zbekcha konspekt (asl matn nusxalanmagan). Aniqlik uchun har faylning oxirida asl manba havolasi bor. Olingan sana: 2026-12-09. Diqqat: konspektning katta qismi asl sahifalardan, lekin ba'zi qatorlar (masalan `logcat` qo'shimcha opsiyalari, `-v` formatlarining to'liq ro'yxati, `settings/input/wm`, `dumpsys` maydon izohlari, fastboot'da `reboot recovery`) umumiy bilimdan qo'shilgan va fayllarda "tekshirilmagan" yoki versiyaga bog'liq deb belgilangan; ularni ishlatishdan oldin haqiqiy `--help` bilan tekshir.

| Vazifa | Fayl |
|---|---|
| Qurilmani ulash/aniqlash (`devices`, `-s`, USB, Wi-Fi, `pair`, `tcpip`), `install`, `push/pull`, `forward`, `kill-server`, `reboot`, shell argument qoidalari | [adb-asoslar.md](adb-asoslar.md) |
| Qurilma ichidagi buyruqlar: `am`, `pm`, `dpm`, `screencap`, `screenrecord`, `settings`, `getprop` | [adb-shell.md](adb-shell.md) |
| Tizim xizmatlari holati: batareya, xotira, tarmoq, UI, input (`dumpsys`) | [dumpsys.md](dumpsys.md) |
| Jurnal o'qish va filtrlash (`logcat`) | [logcat.md](logcat.md) |
| Bootloader rejimi: `fastboot` buyruqlari, bayroqlar, protokol | [fastboot.md](fastboot.md) |
| Xavfli amallar (qaysi buyruq nimani o'chiradi/qaytarib bo'lmaydi) | [xavfli-amallar.md](xavfli-amallar.md) |

## Yangi vazifa qo'shishda tartib
1. Vazifaga mos faylni o'qi (jadval).
2. Buyruq sintaksisi, bayroqlari va chiqish formatini shu fayldan ol; qurilma/Android versiyasiga bog'liq joylarni `shortcut:` izohi bilan belgila.
3. Xavfli bo'lsa `xavfli-amallar.md` bo'yicha tasdiq va log talab qil (`ai/RULES.md`).
4. Hujjatda yo'q yoki "tekshirilmagan" deb belgilangan narsa haqiqiy qurilmada sinalmaganini hisobotda ayt (`ai/tools/fakeadb.py` haqiqiy qurilmani almashtirmaydi).
5. Yangi bilim topsang (haqiqiy buyruq chiqishi, versiya farqi), tegishli faylga qisqa qo'sh.

## Asl manbalar
- adb: https://developer.android.com/tools/adb
- logcat: https://developer.android.com/tools/logcat
- dumpsys: https://developer.android.com/tools/dumpsys
- bmgr: https://developer.android.com/tools/bmgr
- Dasturchi parametrlari (USB/Wireless debugging): https://developer.android.com/studio/debug/dev-options
- Platform-tools yangiliklari: https://developer.android.com/tools/releases/platform-tools
- fastboot (AOSP): `system/core/fastboot` — README.md (protokol) va fastboot.cpp (`fastboot --help` matni), https://github.com/aosp-mirror/platform_system_core/tree/main/fastboot
- Eslatma: `source.android.com` va AOSP `adb` manba kodi (adb.1.md, SERVICES.TXT) bu muhitdan olinmadi; `adb --help` matni konspektga kirmagan. Aniq versiya uchun haqiqiy `adb help` / `fastboot --help` chiqishiga ishon.
