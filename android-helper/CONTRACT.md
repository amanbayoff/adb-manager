# Yordamchi ilova shartnomasi (v1)

## Asosiy usul (oynasiz, v3)
APK telefonga o'rnatilmaydi: `/data/local/tmp/adbm-helper.apk` ga yuboriladi va
`CLASSPATH=... app_process /system/bin io.github.amanbayoff.adbhelper.Cli /data/local/tmp/adbm_out` bilan ishlaydi.
Muvaffaqiyatda `ADBM_OK` chiqaradi. Natija fayllari quyidagi bilan bir xil (ikonka 48×48). Bu ishlamasa,
pastdagi eski usul (o'rnatish + `.Dump`) ishlatiladi. `.Check` — ekran va sensor testi.

ADB Manager (Python) va yordamchi Android ilova shu shartnomaga tayanadi. O'zgarsa, `version` oshiriladi.

- Paket: `io.github.amanbayoff.adbhelper`, faoliyat: `.Dump` (oynasiz, `Theme.NoDisplay`).
- APK fayli: `adb-helper.apk` (o'rnatilgan dasturda: `<dastur papkasi>\helper\adb-helper.apk`).
- minSdk 21, targetSdk 34. Ruxsatlar: faqat `QUERY_ALL_PACKAGES` (Android 11+ da busiz boshqa ilovalarning ko'pi ko'rinmaydi). Internet yo'q, uchinchi tomon kutubxonasi yo'q.

## Ishga tushirish (kompyuter tomoni)
1. `adb -s S shell rm -f /sdcard/Android/data/io.github.amanbayoff.adbhelper/files/index.json`
2. `adb -s S shell am start -W -n io.github.amanbayoff.adbhelper/.Dump`
3. `index.json` paydo bo'lguncha kutish (`ls`, har 1 s, ko'pi bilan 60 s).
4. `adb -s S pull /sdcard/Android/data/io.github.amanbayoff.adbhelper/files <lokal papka>`

## Natija (`Android/data/io.github.amanbayoff.adbhelper/files/`)
- `<paket>.png`: ilova ikonkasi, 48×48 PNG. Ikonka chizilmasa fayl bo'lmaydi.
- `index.json` OXIRIDA yoziladi (avval `index.json.tmp`, keyin nomini o'zgartirish), shuning uchun uning borligi "tayyor" degani:
  ```json
  {"version": 1, "apps": {"com.example.app": "Example", "...": "..."}}
  ```
- Har ishga tushganda papkadagi eski `.png` fayllar o'chiriladi.

## Telefonda sinalmagan
Android 11+ da `adb pull` `Android/data` dan o'qiy olishi (shell foydalanuvchisi uchun odatda ruxsat bor).
