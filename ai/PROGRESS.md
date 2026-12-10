# Jarayon (PROGRESS)

Uzoq ish shu yerda bosqichma-bosqich yoziladi. Yangi sessiya avval shu faylni o'qiydi va birinchi bajarilmagan qadamdan davom etadi.
Har bir qadamdan keyin yangilanadi va commit qilinadi. To'xtab qolsa, sababi "To'xtash" bo'limiga yoziladi.

## Oxirgi ish: v1.8.2 ikonkalar (2026-12-10)
Sabab: Dump faoliyati darhol finish() qilardi -> jarayon cached -> Android 11+/14 freezer ish oqimini muzlatadi; index.json goh yozilmasdi. Tuzatish: shaffof NOT_TOUCHABLE oyna ish tugaguncha ochiq (helper v2, versionCode 2), eski helper qayta o'rnatiladi, force-stop, 120 s, disk keshi fallback, .new papkaga pull, image() None'ni keshlamaydi. Sinalmagan: haqiqiy telefon (ayniqsa qulflangan ekran), APK build faqat CI'da.

## Oldingi ish: xavfsizlik yamoqlari (2026-12-10, v1.8.1)
Branch `claude/eloquent-lamport-hb667d`. Hujumchi audit (11 topilma) -> hammasi yamaldi, 3 agent tekshirdi, ikkinchi raund bypass'lar yopildi. Sinalmagan: Windows (NoDefaultCurrentDirectoryInExePath, .sha256 CI, pwsh), haqiqiy telefon. Qarz: `shell_dangerous` so'z ro'yxati (allowlist emas).

## Oldingi ish: v1.8.0 (2026-12-10)
Branch `claude/peaceful-cray-u1ny8l` (boshqa branch'ga push ruxsati yo'q), bitta PR.
- [x] A. To'liq o'chirish (oddiy: `pm uninstall`, tizim: `-k --user 0`). B. Interfeys (tugmalar tepada, "Колонки" yo'q, Процессы → Удалить). C. Подозрительные. Reboot menyusi. Batareya `; true`.
- [x] Tekshiruv: 303 test o'tdi; tizim/oddiy ajratish (ro'yxat, Процессы, Подозрительные, presetlar) va critical himoya kodda ko'rib chiqildi.
- [x] README, CHANGELOG, VERSION 1.8.0, WHATS_NEW.
- Sinalmagan: haqiqiy telefon, Windows ko'rinishi, `pm uninstall` Samsung/Xiaomi'da, `installer=` formati va shubhali evristika.
- Qarz: `suspicious()` formati va `odd_name` evristikasi (`shortcut:`).

## Oldingi ish: v1.7.0 (2026-12-09)
ADB-docs bo'yicha tekshiruv: mavjud buyruqlar hujjatga mos; yetishmagani qo'shildi: `adb pair`, adb qayta ishga tushirish. 298 test. Sinalmagan: haqiqiy telefonda pair.

## Oldingi ish: v1.5.0 — CHIQDI (2026-12-09)
Release: https://github.com/amanbayoff/adb-manager/releases/tag/v1.5.0 (v1.4.1 alohida chiqmadi, v1.5.0 ichida). Yangi ТЗ yo'q.
- [x] v1.4.1: ikonka xatosi (yordamchi qayta uriniladi, muvaffaqiyatsiz natija qayta so'raladi, sabab jurnalda). PR #31, #32.
- [x] v1.5.0 (PR #33): tijoriy nom, qayta yuklash menyusi, batareya "Подробнее", Приложения (yirik ro'yxat, "Процессы" tugmasi, "Колонки", legenda), fayl o'chirish, terminal `adb ...`, sarlavha DWM orqali. Tekshiruvchi agent 6 band topdi, hammasi tuzatildi. 289 test.
- Release usuli: bu muhitda tag push va release API 403; `gh api -X POST repos/{owner}/{repo}/actions/workflows/build.yml/dispatches -f ref=main -f 'inputs[tag]=vX.Y.Z'` ishladi (workflow tag va release'ni o'zi yaratadi).
- Sinalmagan: Windows'da ko'rinish (ikonka/qator o'lchami, DWM sarlavha rangi), haqiqiy telefonda batareya sysfs va ikonkalar, hajmlar faqat tanlangan ilova uchun.
- Qarzlar (`shortcut:`): Samsung jadvali 8 model; batareya sysfs nomlari taxminiy; yolg'iz `adb shell` yo'q; `adb -s BOSHQA logcat` tanlangan telefonda; to'liq o'z sarlavhasi (overrideredirect) qilinmadi.
Test muhiti: `apt-get install python3-tk`, `/usr/bin/python3.12 -m venv /tmp/venv312`, `xvfb-run -a python -m pytest tests` (~2 daq).

## Oldingi ish: v1.4.0 — TUGADI (2026-12-09)
Egasi rejani tasdiqladi. 3-band (NanoReview) o'rniga: Wikipedia + Wikidata P18 + Commons, topilmasa silueti (NanoReview'ga proksi 403, shartlar tekshirilmadi; "o'z rasmi" tugmasi kerak emas).
- [x] Quruvchi: avto-aniqlash, kutish oynasi, Приложения kattaroq, kesh tugmasi va hisobot, rasm manbalari, VERSION/WHATS_NEW/CHANGELOG, testlar yozildi.
- [x] GUI testlari: bu muhitda tkinter yo'q edi (apt python3-tk, python3.12 venv); GUI testlari avval o'tkazib yuborilgan edi, endi ishlaydi (~277 test).
- [x] Tekshiruvchi: 2 xato (avto-aniqlashda tanlov sakrashi, Commons qisqa model). Foydalanuvchi sinovchi: 700x480 da Приложения kesilishi (tuzatildi: Версия/Размер ustuni yashirinadi, scrollbar birinchi pack), ruscha atama.
- [x] PR #28, CI o'tdi, merge, loyiha-haqida.
- [x] Egasi ruxsat berdi; CHANGELOG [1.4.0], PR, tag/workflow_dispatch.

## Oldingi ish: v1.3.0 — TUGADI (2026-12-09) (14 band + android-helper)
Egasi rejani tasdiqladi (2026-12-09). Release faqat egasi ruxsati bilan.
Qarorlar:
- Imzo: (b) har build'da CI vaqtincha kalit yaratadi; imzo mos kelmasa dastur yordamchini o'chirib qayta o'rnatadi.
- B: Gradle'siz, bitta Java fayl + SDK build-tools (javac, d8, aapt2, apksigner); QUERY_ALL_PACKAGES.
- 11 (Мастер): amal `pm disable-user` (qaytadi: `pm enable`).
- 9: "Обновить данные" joriy bo'lim ro'yxatini yangilaydi.
- 6: root'siz reset buyrug'i yo'q: sozlamalar ekrani + yo'riqnoma.
- 10: faqat tashqi kesh (`/sdcard/Android/data/<pkg>/cache`), ichki kesh root'siz tozalanmaydi.
- 12: force-stop faqat ilova paketlari; native jarayonlar to'xtatilmaydi.
- 3: Wikipedia API (pageimages), Wikimedia cloud IP'ni 429 bilan cheklaydi; UA'da repo havolasi shart.

## Bosqichlar (v1.3.0)
- [x] 0. Rasm qamrovi sinovi: 8 javobdan 3 aniq, 3 yaqin model, 1 noto'g'ri, 1 rasmsiz (4 tasi 429). Egasi 1-yo'lni tanladi: qat'iy moslik (sahifa nomi = model, fayl nomida model qismi), aks holda "Rasm topilmadi".
- [x] 1. B shartnomasi + android-helper (Java) + CI job
- [x] 2–4. A1–A3: 1, 2, 5–13
- [x] 5. A4: 3, 14, 4 (quruvchi, 247 test; scrcpy v5.0.1; tekshiruv va foydalanuvchi sinovi hali)
- [x] 6. VERSION, WHATS_NEW, CHANGELOG, PR #25 (CI o'tdi), merge, loyiha-haqida
- [x] Release v1.3.0 (workflow_dispatch, 4 fayl bor)

## Jurnal
- 2026-12-09: reja tasdiqlandi, branch claude/adb-manager-v1-3-0-hvmalv.
- B: android-helper APK lokalda yig'ildi (12.7 KB), CI job qo'shildi.
- Quruvchi: 1, 2, 5–13 bandlar, 226 test. Keyingi: 3, 4, 14.
- Quruvchi: 3 (Wikipedia rasmi), 14 (yordamchi: o'rnatish, belgilar), 4 (scrcpy v5.0.1 CI'da, SHA-256), 247 test. Keyingi: tekshiruvchi + foydalanuvchi sinovi (1–14).

## Oldingi ish: v1.2.0 — TUGADI (2026-12-08), tafsilot git tarixida.

## To'xtash
(hozircha yo'q)
