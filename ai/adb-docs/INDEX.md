# ADB va Fastboot hujjatlari (agent uchun)

**Qoida:** ADB yoki fastboot bilan bog'liq har qanday yangi funksiya, vazifa yoki tuzatishdan OLDIN shu indeksni o'qi, so'ng kerakli faylni to'liq o'qi. Hujjatda yo'q buyruq yoki bayroqni o'ylab topma; topilmasa egasiga ayt.

Bu fayllar rasmiy hujjatlarning to'liq, o'zgartirilmagan nusxasi (HTML'dan Markdown'ga o'tkazilgan; murakkab jadvallar HTML ko'rinishida qolgan). Har fayl boshida manba va olingan sana bor. Matn tilida (ingliz) qoldirilgan.

| Vazifa | Fayl |
|---|---|
| adb: ulanish, USB/Wi-Fi, `devices`, `-s`, `install`, `push/pull`, `forward`, shell, `am`, `pm`, `dpm`, `screencap`, `screenrecord` | [android-dev/adb.md](android-dev/adb.md) |
| Jurnal (`logcat`): filtr, format, buferlar | [android-dev/logcat.md](android-dev/logcat.md) |
| `dumpsys`: batareya, xotira, tarmoq, input, UI | [android-dev/dumpsys.md](android-dev/dumpsys.md) |
| `bmgr` (zaxira nusxa menejeri) | [android-dev/bmgr.md](android-dev/bmgr.md) |
| Telefonda USB/Wireless debugging va dasturchi parametrlari | [android-dev/dev-options.md](android-dev/dev-options.md) |
| Platform-tools versiyalari va o'zgarishlar | [android-dev/platform-tools-releases.md](android-dev/platform-tools-releases.md) |
| fastboot protokoli (rasmiy README) | [fastboot/README-protocol.md](fastboot/README-protocol.md) |
| `fastboot --help` matni (buyruqlar va bayroqlar, AOSP manba kodidan) | [fastboot/help-source.txt](fastboot/help-source.txt) |

## Yangi vazifa qo'shishda tartib
1. Vazifaga mos faylni (jadval) to'liq o'qi.
2. Buyruq sintaksisi va bayroqlarini faqat shu fayllardan ol; versiya/qurilmaga bog'liq joyni `shortcut:` izohi bilan belgila.
3. Xavfli amal (o'chirish, flash, unlock, qayta yuklash) bo'lsa `ai/RULES.md` bo'yicha tasdiq va log.
4. Hujjatda yo'q narsa haqiqiy qurilmada sinalmasa, hisobotda ayt (`ai/tools/fakeadb.py` haqiqiy qurilmani almashtirmaydi).
5. Yangi bilim (haqiqiy chiqish, versiya farqi) topsang, alohida `ai/adb-docs/eslatmalar.md` fayliga manbasi bilan yoz; rasmiy nusxalarni o'zgartirma.

## Litsenziya
developer.android.com matnlari: Creative Commons Attribution 4.0, kod namunalari: Apache 2.0 (https://developer.android.com/license). AOSP fastboot manbasi: Apache 2.0. Mualliflik: Google / Android Open Source Project.

## Olinmagan
- `source.android.com` (fastboot bo'yicha rasmiy sahifalar) va AOSP `adb` manba hujjatlari (`adb.1.md`, `SERVICES.TXT`, `OVERVIEW.TXT`) bu muhitdan yopiq edi (404/ulanish yo'q). `adb --help` to'liq matni yo'q: qurilmada `adb --help` / `fastboot --help` chiqishiga qara.
