# adb shell: qurilma ichidagi buyruqlar

Bitta buyruq: `adb [-s S] shell BUYRUQ`. Interaktiv: `adb shell` (chiqish: Ctrl+D / `exit`). Ko'p buyruq toybox'dan; yordam: `BUYRUQ --help`, ro'yxat: `adb shell ls /system/bin`.

## am (Activity Manager)
`am start [opts] intent`, `am startservice`, `am force-stop PAKET`, `am kill [opts] PAKET`, `am kill-all`, `am broadcast [opts] intent`, `am instrument`, `am profile start|stop`, `am dumpheap`, `am set-debug-app`, `am clear-debug-app`, `am monitor`, `am screen-compat {on|off} PAKET`, `am display-size [reset|WxH]`, `am display-density DPI`.
Intent argumentlari: `-a ACTION`, `-d DATA_URI`, `-t MIME`, `-c CATEGORY`, `-n PAKET/KOMPONENT`, `-e|--es KEY VALUE` (extra), `-f FLAGS`.
Ilovani ishga tushirish: `am start -n paket/.Activity` yoki `monkey -p PAKET -c android.intent.category.LAUNCHER 1`.

## pm (Package Manager)
Ro'yxat: `pm list packages [-f] [-d] [-e] [-s] [-3] [-i] [-u] [--user ID] [filtr]` (`-f` fayl yo'li, `-d` o'chirilgan, `-e` yoqilgan, `-s` tizim, `-3` uchinchi tomon, `-i` o'rnatuvchi, `-u` o'chirilganlarni ham). Boshqalari: `pm list permission-groups|permissions [-g -f -s -d -u]|features|libraries|users|instrumentation`.
- `pm path PAKET` — APK yo'li.
- `pm install [opts] yol`, `pm uninstall [-k] [--user ID] [--versionCode N] PAKET`.
- `pm clear PAKET` — ilova ma'lumotini tozalash (QAYTARIB BO'LMAYDI).
- `pm enable|disable PAKET_YOKI_KOMPONENT`, `pm disable-user [--user ID] PAKET` (root'siz o'chirib qo'yish; qaytarish `pm enable`).
- `pm grant|revoke PAKET RUXSAT`.
- `pm set-install-location 0|1|2`, `pm get-install-location`, `pm trim-caches HAJM`, `pm create-user`, `pm get-max-users`.
- `shortcut:` ba'zi opsiyalar Android versiyasiga bog'liq; ishlatishdan oldin `adb shell pm help` bilan tekshir.

## dpm (Device Policy Manager)
`dpm set-active-admin`, `dpm set-profile-owner`, `dpm set-device-owner`, `dpm remove-active-admin` — faqat test/boshqaruv uchun; tasdiqsiz ishlatma.

## Ekran
- Skrinshot: `adb shell screencap /sdcard/screen.png` + `adb pull`; yoki to'g'ridan-to'g'ri: `adb exec-out screencap -p > screen.png`.
- Yozish: `adb shell screenrecord [--time-limit S] [--size WxH] [--bit-rate N] [--verbose] /sdcard/demo.mp4` (Android 4.4+; standart chegara 3 daqiqa; so'ng `pull`).

## Boshqa foydali
- `getprop [kalit]` (`ro.product.model`, `ro.build.version.release`, `ro.build.version.sdk`), `setprop`.
- `settings get|put|list global|secure|system KALIT [QIYMAT]`.
- `input tap X Y`, `input swipe ...`, `input keyevent KOD`, `input text`.
- `wm size`, `wm density`.
- `dumpsys` — qarang `dumpsys.md`; `logcat` — `logcat.md`.
- `sqlite3` (faqat debuggable ilovalar/ba'zi build'lar), `cmd package ...`, `cmd battery ...`.
- ART profil: `cmd package dump-profiles PAKET`; test qurilmani tiklash: `adb shell` ichida ART/`pm` buyruqlari (batafsil asl sahifada).

Manba: https://developer.android.com/tools/adb (bo'limlar: Issue shell commands, Call activity manager, Call package manager, Take a screenshot, Record a video)
Tekshirilmagan: `settings`, `input`, `wm`, `cmd` qatorlari asl sahifadan emas, umumiy bilim; versiyaga bog'liq, `--help` bilan tekshir.
