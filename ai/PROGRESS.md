# Jarayon (PROGRESS)

Uzoq ish shu yerda bosqichma-bosqich yoziladi. Yangi sessiya avval shu faylni o'qiydi va birinchi bajarilmagan qadamdan davom etadi.
Har bir qadamdan keyin yangilanadi va commit qilinadi. To'xtab qolsa, sababi "To'xtash" bo'limiga yoziladi.

## Oxirgi ish: v1.4.1 + v1.5.0 (3-bosqich ТЗ) — jarayonda (2026-12-09)
Egasi rejani tasdiqladi; hammasini so'ramay davom ettir, release ruxsat etilgan. Ish usuli: yolg'iz + xavfli joyga 1 tekshiruvchi.
- [x] Bosqich 1 (v1.4.1): ikonka xatosi, PR #31/#32 merge. Release avtomatik chiqmadi (tag push va release API 403): egasi qo'lda qiladi.
- [x] Bosqich 2 (v1.5.0), tekshiruvchi agent topgan 6 band tuzatildi: tijoriy nom, qayta yuklash menyusi, batareya "Подробнее", Приложения (yirik ko'rinish, "Колонки", Процессы tugmasi, legenda), fayl o'chirish, terminal `adb ...`.
- [x] Bosqich 3: sarlavha DWM orqali (native ramka, rang/qorong'i rejim/yumaloq burchak). To'liq o'z sarlavhasi (overrideredirect) qilinmadi: xavfli, Windows'siz sinab bo'lmaydi. Windows'da ko'rinishini egasi tekshiradi. PR va release kutmoqda.
Qarorlar: Приложения ustunlari: katak, nom, paket, hajm; Версия/Состояние "Колонки" orqali qo'shiladi; faqat yirik ko'rinish (almashtirgich yo'q); terminal bitta buyruqli.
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
