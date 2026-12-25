# ADB Helper (yordamchi Android ilova)

ADB Manager telefondagi ilovalarning nomi va ikonkasini shu kichik ilova orqali oladi. Bu qismning oynasi yo'q: kompyuter `am start` bilan ishga tushiradi, u `Android/data/io.github.amanbayoff.adbhelper/files/` ga `<paket>.png` (96×96) va oxirida `index.json` yozadi. Batafsil: [CONTRACT.md](CONTRACT.md).

Oynasi (`Cam`, ikki bo'lim: «Kamera» va «Ilovalar») dizayni: `docs/design/adb-helper/`. Vidjetlar `Ui.java`, ranglar `res/values` va `res/values-night`.

## Build
Gradle va kutubxonasiz, faqat Android SDK build-tools (aapt2, javac, d8, zipalign, apksigner) va JDK:
```
ANDROID_HOME=/yo'l/android-sdk ./build.sh   # natija: out/adb-helper.apk
```
Kerak: `build-tools;34.0.0` va `platforms;android-34` (`BUILD_TOOLS` bilan boshqa versiya). CI (`helper` job) shu skriptni ishlatadi va APKni Windows paketiga `helper\adb-helper.apk` qilib qo'yadi.

## Nega `QUERY_ALL_PACKAGES`
Android 11+ da busiz ilova boshqa ilovalarning ko'pini ko'rmaydi. Ilova Play'ga chiqmaydi, ADB orqali o'rnatiladi. Kamera, mikrofon va tarmoq ruxsatlari faqat kompyuter kamerasi uchun (`Cam`, `CamService`, `Video`).

## Imzo
Kalit repoda saqlanmaydi: `HELPER_KEYSTORE` berilmasa, har build'da yangi bir martalik kalit yaratiladi. Shuning uchun har versiyada imzo boshqacha bo'ladi; ADB Manager imzo mos kelmasa yordamchini o'chirib, qayta o'rnatadi.

## Sinalmagan
Telefonda (va emulyatorda) ishga tushirib ko'rilmagan: faqat build va `aapt2 dump badging` tekshirilgan. Ayniqsa: Android 11+ da `adb pull` `Android/data` dan o'qiy olishi, `finish()`dan keyin jarayon fon ishini tugatguncha o'ldirilmasligi.
