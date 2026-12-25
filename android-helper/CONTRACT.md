# Yordamchi ilova shartnomasi (v1)

## Asosiy usul (oynasiz, v3)
APK telefonga o'rnatilmaydi: `/data/local/tmp/adbm-helper.apk` ga yuboriladi va
`CLASSPATH=... app_process /system/bin io.github.amanbayoff.adbhelper.Cli /data/local/tmp/adbm_out` bilan ishlaydi.
Muvaffaqiyatda `ADBM_OK` chiqaradi. Natija fayllari quyidagi bilan bir xil (ikonka 96×96). Bu ishlamasa,
pastdagi eski usul (o'rnatish + `.Dump`) ishlatiladi. `.Check` — ekran va sensor testi.

ADB Manager (Python) va yordamchi Android ilova shu shartnomaga tayanadi. O'zgarsa, `version` oshiriladi.

- Paket: `io.github.amanbayoff.adbhelper`, faoliyat: `.Dump` (oynasiz, `Theme.NoDisplay`).
- APK fayli: `adb-helper.apk` (o'rnatilgan dasturda: `<dastur papkasi>\helper\adb-helper.apk`).
- minSdk 21, targetSdk 34. Ruxsatlar: `QUERY_ALL_PACKAGES` (Android 11+ da busiz boshqa ilovalarning ko'pi ko'rinmaydi), v5 dan tezkor sozlamalar tugmasi (`.CamTile`), v4 dan kamera, mikrofon, tarmoq va fon xizmati. Uchinchi tomon kutubxonasi yo'q.

## Ishga tushirish (kompyuter tomoni)
1. `adb -s S shell rm -f /sdcard/Android/data/io.github.amanbayoff.adbhelper/files/index.json`
2. `adb -s S shell am start -W -n io.github.amanbayoff.adbhelper/.Dump`
3. `index.json` paydo bo'lguncha kutish (`ls`, har 1 s, ko'pi bilan 60 s).
4. `adb -s S pull /sdcard/Android/data/io.github.amanbayoff.adbhelper/files <lokal papka>`

## Natija (`Android/data/io.github.amanbayoff.adbhelper/files/`)
- `<paket>.png`: ilova ikonkasi, 96×96 PNG. Ikonka chizilmasa fayl bo'lmaydi.
- `index.json` OXIRIDA yoziladi (avval `index.json.tmp`, keyin nomini o'zgartirish), shuning uchun uning borligi "tayyor" degani:
  ```json
  {"version": 1, "apps": {"com.example.app": "Example", "...": "..."}}
  ```
- v5: `"info": {"paket": [ilova, ma'lumot (kesh bilan), kesh, o'rnatilgan, yangilangan, oxirgi ochilgan, "o'rnatgan paket"]}`: hajm baytda, vaqt ms'da; `-1` noma'lum, oxirgi ochilgan `0` hech qachon. Hajm Android 8+ da. `Cli <papka> info` ikonkasiz, faqat `index.json` yozadi.
- Har ishga tushganda papkadagi eski `.png` fayllar o'chiriladi.

## Telefonda sinalmagan
Android 11+ da `adb pull` `Android/data` dan o'qiy olishi (shell foydalanuvchisi uchun odatda ruxsat bor).

## Kamera va mikrofon (v4, Android 12+)
- `.Cam` oynasi IP manzil va 6 xonali kodni ko'rsatadi va `CamService`ni (fon xizmati) ishga tushiradi. Ekran o'chsa ham ishlaydi. 15 daqiqa hech kim ulanmasa, o'zi tugaydi.
- Port: TCP 47123. Kod har ishga tushganda yangi; 5 marta xato kiritilsa, almashadi. USB'da kompyuter uni `files/cam.json` dan o'qiydi: `{"port": 47123, "code": "123456"}` (boshqa ilovalar bu papkani ko'rmaydi).
- Salomlashuv: telefon `ADBMCAM4` + 16 bayt tasodifiy son; kompyuter HMAC-SHA256(kod, son); telefon 1 bayt: 1 ruxsat, 0 kod xato, 2 band.
- Keyin telefon paketlar yuboradi (`native/README.md` dagi jadval), kompyuter esa JSON qatorlar: `{"cam": "front"|"back", "h": 720|1080, "on": true, "mic": true, "torch": false, "mirror": false, "zoom": 1.5, "light": 0, "lock": false}`; faqat berilgan kalitlar o'zgaradi. `on: false`: tasvir yo'q, ovoz va aloqa davom etadi. Bo'sh qator: aloqa bor (har 2 s). `{"quit": true}`: xizmat tugasin.
- Holatning egasi telefon: kompyuter yoki telefondagi tugma nimani o'zgartirsa ham, `{"set": {...hamma kalit}}` keladi va kompyuter shunga moslanadi. `mirror`ni kompyuter bajaradi.
- Boshqa holat paketlari: `{"video": {"on": false}}` (oxirgi kadrdan keyin), `{"video": {"cam", "w", "h", "torch", "has_torch", "zooms": [eng kam, eng ko'p], "lights": [eng kam, eng ko'p, bir qadam], "can_lock"}}` (kamera qila olmasa `zooms`/`lights` bo'lmaydi), `{"mic": "on"|"off"|"denied"|"error"}`, `{"error": "busy"|matn}`.
- v5: `zoom` o'ndan birgacha yaxlitlanadi, `light` ekspozitsiya qadami (butun son), `lock` fokusni qotiradi. `cam` almashsa, uchalasi boshlang'ich holatga qaytadi.
- v5: birinchi qatorda kompyuter o'zini tanitadi: `"pc": "NOMI", "usb": true|false`. Telefon buni holat kartasida va bildirishnomada ko'rsatadi.
- v5, ishonchli kompyuter: kod bilan (USB emas) ulangach telefon «eslab qolaymi?» deb so'raydi. «Ha» bo'lsa Diffie-Hellman (RFC 3526, 14-guruh): telefon `{"trust": {"half": hex, "id", "name"}}`, kompyuter `{"trust": hex}`; kalit = SHA-256(umumiy son, 512 hex belgi). Keyingi salomlashuvda HMAC kod o'rniga shu kalit bilan. Telefon kalitlarni `Trust.java`da, kompyuter `settings.json`da (`cam_phones`) saqlaydi. Telefonda «Unutish» bosilsa, kalit 0 (kod xato) javobini oladi.
- Kod tarmoqda ochiq ketmaydi, lekin video va ovoz shifrlanmaydi.

## Ilovalar bo'limi (`Apps`)
- Hajm va oxirgi ishlatilgan vaqt uchun «Foydalanish ma'lumotlari» ruxsati kerak: `cmd appops set io.github.amanbayoff.adbhelper GET_USAGE_STATS allow` (kompyuter foydalanuvchidan bir marta so'rab beradi).
- Telefonda belgilangan ilovalar: `files/marks.json`, `{"marks": ["paket", ...]}`. Har belgida qayta yoziladi. Telefon hech narsani o'zi o'chirmaydi.
- Muhim ilovalar ro'yxati (`Info.java`) `adbcore.py`dagi bilan bir xil bo'lishi shart (`tests/test_tools.py` tekshiradi).
