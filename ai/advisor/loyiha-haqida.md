# adb-manager: loyiha haqida (holat: 2026-12-10, v1.8.2)

Repo: https://github.com/amanbayoff/adb-manager (ochiq)
Ishda: yangi ТЗ yo'q.
v1.8.2: ikonkalar goh yo'qolardi (yordamchi fonda muzlatilardi) — yordamchi v2 ish tugaguncha shaffof oynada turadi, eski yordamchi yangilanadi, oxirgi ikonkalar diskdan darhol ko'rsatiladi. v1.8.1: xavfsizlik yamoqlari, Процессы nomlari/ikonkalari.
v1.8.0: oddiy ilova to'liq o'chadi (`pm uninstall`), tizim ilovasi yashiriladi (`-k --user 0`); Приложения'da amal/preset tugmalari tepada, "Колонки" olib tashlandi; Процессы → Удалить; Подозрительные (installer, maxsus imkoniyatlar, bildirishnoma o'qish, g'alati nom; faqat maslahat, `installer=` formati haqiqiy telefonda sinalmagan); qayta yuklash menyusi tugma tagida; batareya "Подробнее" xatosi tuzatildi.
v1.7.0: Wi‑Fi `adb pair` (Сопряжение) va "Перезапустить adb" tugmasi (ADB-docs bo'yicha; haqiqiy telefonda sinalmagan).
v1.6.1: batareya "Подробнее" sikl/ASOH endi dumpsys battery va uevent'dan ham o'qiladi (haqiqiy telefonda sinalmagan).
v1.6.0: yumaloq dizayn (`ui.py`: Card, yumaloq tugmalar, faol band tabletkasi, robot/monitor rasmi), Трансляция экрана sahifasi (scrcpy holati, yo'riqnoma), Обзор'da tezkor tugma belgilari va bo'sh holat matni.
v1.5.0: tijoriy nom (market nomi, Samsung jadvali), Обзор'da qayta yuklash menyusi va batareya "Подробнее", Приложения'da yirik ro'yxat (48 px), Процессы tugmasi, Колонки, legenda; Файлы'da Удалить (tasdiq, ildizlar bloklanadi), Терминал'da `adb ...` buyruqlari, Windows 11 sarlavha (DWM).
v1.4.1: ikonkalar ba'zan chiqmasdi (yordamchi qayta uriniladi, muvaffaqiyatsiz natija qayta so'raladi, sabab jurnalda).
Oxirgi release: v1.8.2 (2026-12-10). Avvalgi: v1.3.0 (2026-12-09): 14 yangi imkoniyat, yordamchi ilova, scrcpy birga. Oldingisi v1.2.0 (2026-12-08): yangi dizayn (8 bo'lim), rus+o'zbek tili, Fayllar, yangi ikonka; `adb-manager-setup.exe`, `adb-manager.exe`, `adb-manager.exe.json` va `adb-manager-windows.zip`.
Kod qoidasi: Ponytail skill (github.com/DietrichGebert/ponytail, MIT), repo ichida `ai/skills/ponytail/`.

## Dastur nima qiladi
- v1.4.0 (main'da, chiqmagan): avto-aniqlash (fon oqimi har ~2 s `adb devices`, ulash/uzishda ro'yxat o'zi yangilanadi, amal paytida to'xtaydi); Приложения'da ikonka/nom yig'ilayotganda kutish oynasi (60 s chegara, "Продолжить без иконок"); ikonka 32 px, shrift kattaroq, 700x480 da tor oynada Версия/Размер ustuni yashiriladi; rasm manbalari Wikipedia → Wikidata P18 → Commons (qat'iy moslik), topilmasa siluet (NanoReview ishlatilmadi: proksi 403, shartlar tekshirilmadi); Обзор'da "Очистить все кеши" (`pm trim-caches`, `df` oldin/keyin, hisobot X MB / Y GB / Z GB), Tools'dagi tugma ham shu.
- v1.3.0 (chiqdi): "Найти телефон" (↻), USB/Wi‑Fi belgisi; Обзор'da telefon rasmi (en.wikipedia, qat'iy moslik, bir marta, kesh `cache/images`; Samsung'da odatda topilmaydi); Приложения: yordamchi ilova (`android-helper/`, Java, Gradle'siz, `QUERY_ALL_PACKAGES`, imzo har build'da yangi) bergan belgi va nomlar, avtomatik o'rnatish; bir nechta APK ketma-ket; Обновить данные; tashqi keshni tozalash (`pm clear` yo'q); Мастер отключения (4 daraja, `pm disable-user`, muhim paketlar kodda chiqariladi); presetlar (JSON). Инструменты: Процессы (force-stop), Сброс до заводских (root'siz buyruq yo'q: sozlamalar ekrani ochiladi, "СБРОС" yoziladi); `wm size` olib tashlandi. Настройки → Кэш. scrcpy v5.0.1 birga (`scrcpy\`). 1.2.0 dan exe-yangilanishda `scrcpy\`/`helper\` yo'q bo'lsa, o'rnatuvchini yuklab ishga tushirish taklif qilinadi.
- v1.2.0: dizayn `docs/design/design.png` bo'yicha. Chap panelda 8 bo'lim (Обзор, Устройства, Приложения, Файлы, Трансляция экрана, Инструменты, Журнал, Настройки) va "Статус ADB"; yuqorida qurilma, holat, yangilash, qidiruv (Ctrl+K), mavzu tugmasi. Til: rus (birlamchi) yoki o'zbek lotin, hamma matn `i18n.py`da. Mavzu: yorug'/qorong'i/tizim, 7 ta aksent rangi. Обзор: batareya, xotira, Android, ma'lumot, tezkor va so'nggi amallar. Приложения: vkladkalar, versiya, hajm, ☐ belgilash, ⋮ menyu. Файлы: `/sdcard` daraxti, jadval, push/pull. Инструменты: Основные/Дополнительно/Информация/Терминал; ekranni yoqish, kesh tozalash, `logcat -d` saqlash. Журнал: amallar + LogCat tugmasi. Настройки: Общие (til, mavzu, Windows bilan ishga tushish), Внешний вид, ADB, О программе. Yangi ikonka (`icon.ico`, `icon.png`, `docs/design/make_icon.py`).
- v1.1.0 (chiqdi): chap yon panel + 5 bo'lim (Приложения, Инструменты, Консоль, Настройки, О программе), tungi mavzu birlamchi, aksent #f59e0b; Wi‑Fi ulanish (`adb connect`, tarix); ro'yxatda "Nom (paket)"; "Инструменты" (ma'lumot, skrinshot, ekran yozish, qayta yuklash, tugmalar, wm size, scrcpy); "Консоль" (Shell, LogCat, Fastboot, tezkor buyruqlar); "Настройки" (shrift 8–10, shaffoflik, tihiy rejim, adb manbai va b.), MIT LICENSE; delta yangilanish (`updater.py`, release'da `adb-manager.exe.json`) va "Что нового" (`updater.WHATS_NEW`, release'da shart). Jarayon: `ai/PROGRESS.md` (5 bosqich + "Что нового" + release).
- Ulangan telefonni topadi va holatini ko'rsatadi (подключено / нет разрешения / не в сети).
- Ilovalar ro'yxati: 5 ta filtr (foydalanuvchi, tizim, o'chirilgan, olib tashlangan, hammasi) va qidiruv.
- Ilovani o'chiradi (oddiy: `pm uninstall` to'liq; tizim: `pm uninstall -k --user 0` yashirish) va tizim ilovasini qaytaradi (`cmd package install-existing`).
- Ilovani muzlatadi (`pm disable-user`) va yoqadi (`pm enable`).
- APK o'rnatadi (bir nechta fayl yoki split APK bo'lsa, `install-multiple`) va APK nusxasini saqlaydi.
- Xavfli amaldan oldin tasdiq so'raydi; muhim tizim ilovasida kuchli ogohlantirish (default "Нет"); hamma amallar logga yoziladi.
- Tungi va kunduzgi rejim (sozlama saqlanadi).
- Yangilanishni GitHub Releases'dan tekshiradi va yuklab, o'zini almashtiradi.
- adb.exe avval dastur papkasidan, keyin PATH'dan qidiriladi.
- Dastur papkasiga yozib bo'lmasa, sozlama va log `%APPDATA%\adb-manager` papkasiga yoziladi.

## Texnik tuzilma
- `adbcore.py` (~480 qator): adb bilan ishlash mantiqi, yangilanish.
- `app.py` (~1760 qator): tkinter GUI.
- `i18n.py`: rus va o'zbek matnlari (bir xil kalitlar, test tekshiradi).
- `tests/`: 277 pytest testi; `updater.py`: delta yangilanish (adb soxta qilinadi).
- `.github/workflows/build.yml`: windows-latest'da testlar, PyInstaller exe, Inno Setup o'rnatuvchisi va zip; teg bo'lsa Release (matn CHANGELOG.md'dan olinadi).
- `installer.iss`: o'rnatuvchi, administrator huquqisiz (`%LOCALAPPDATA%\Programs\adb-manager`).
- `ai/`: AI uchun qoidalar, 3 agent vazifasi, Ponytail va prompt engineering skill'lari (MIT), soxta adb, ADB/fastboot hujjatlari (`ai/adb-docs/`, agent yangi vazifadan oldin o'qiydi), maslahatchi materiallari (`ai/advisor/`, `ai/PROMPT.md`). O'chirilsa ham dastur ishlaydi.
- Claude Code maslahatchi yozgan promptni bajarishdan oldin tekshiradi va kamchiliklarini aytadi.

## Qanday ishlab chiqildi
1. Recon: forumlardagi foydalanuvchi shikoyatlari o'rganildi (bootloop, qaytarib bo'lmaslik, "unauthorized", tushunarsiz xatolar).
2. 1-agent dasturni yozdi.
3. 2-agent 10 ta xatoni tuzatdi (timeout'lar, yangilanish .bat'idagi qavslar, tugmalar holati, eskirgan natijalar va boshqalar).
4. 3-agent oddiy foydalanuvchi sifatida 15 ta muammo topdi. 13 tasi tuzatildi: holat matni kesilishi, tugmalar sig'maslik, xatolar faqat logda ko'rinishi, progress yo'qligi, split APK va boshqalar.
5. Qayta sinovda yana 3 ta muammo topildi va tuzatildi.
6. Inno Setup o'rnatuvchisi, CHANGELOG va AI qoidalari qo'shildi.

## Ma'lum cheklovlar va sinalmaganlar
- Haqiqiy telefonda sinalmagan; hamma narsa soxta adb bilan sinalgan. v1.4.0: umumiy kesh tozalashning haqiqiy hajmi, avto-aniqlash Windows'da, Wikidata/Commons haqiqiy javoblari sinalmagan (GUI testlari xvfb ostida o'tdi, ilgari bu muhitda tkinter yo'qligi uchun o'tkazib yuborilgan edi). v1.3.0: yordamchi ilova, Factory Reset, kesh tozalash, jarayonlar, scrcpy, Windows'da JPEG→PNG va o'rnatuvchini yuklash sinalmagan.
- Delta yangilanish, exe almashtirish, selftest va rollback Windows'da sinalmagan (Linux PyInstaller'da ishladi); haqiqiy delta 1.1.0 → keyingi versiyada ko'rinadi.
- Ushbu sessiyada teg push va release API bloklangan; release `workflow_dispatch` (tag) bilan chiqariladi.
- Windows'dagi ko'rinish (shriftlar), o'rnatuvchining o'rnatishi va o'chirishi sinalmagan.
- Yangilanish orqali o'zini almashtirish ikkinchi release chiqmaguncha sinalmaydi.
- Ilova nomlari faqat mashhur ilovalar uchun (lug'atda); qolganlarida paket nomi.
- Tkinter cheklovi: dumaloq burchak, soya, gradient yo'q; ikonkalar Unicode/Segoe MDL2.
- Fayllar va xotira faqat Android 6+ (toybox `ls`/`df`) formatini tushunadi.
- Bir vaqtda faqat bitta qurilma bilan ishlaydi; Wi‑Fi ulanish va root amallari yo'q.
- Exe imzolanmagan, Windows SmartScreen ogohlantirishi mumkin.
- Claude sessiyasidan teg push qilish bloklangan; release API yoki qo'lda ishga tushirish orqali chiqariladi.
