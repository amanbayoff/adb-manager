# Jarayon (PROGRESS)

Uzoq ish shu yerda bosqichma-bosqich yoziladi. Yangi sessiya avval shu faylni o'qiydi va birinchi bajarilmagan qadamdan davom etadi.
Har bir qadamdan keyin yangilanadi va commit qilinadi. To'xtab qolsa, sababi "To'xtash" bo'limiga yoziladi.

## Joriy ish: v1.3.0 (14 band + android-helper)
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
- [x] 2–4. A1–A3: 1, 2, 5–13 (quruvchi, 226 test; tekshiruv va foydalanuvchi sinovi hali)
- [x] 5. A4: 3, 14, 4 (quruvchi, 247 test; scrcpy v5.0.1; tekshiruv va foydalanuvchi sinovi hali)
- [ ] 6. VERSION, WHATS_NEW, CHANGELOG, loyiha-haqida, PR, CI, merge
- [ ] Release v1.3.0 (egasi ruxsati bilan)

## Jurnal
- 2026-12-09: reja tasdiqlandi, branch claude/adb-manager-v1-3-0-hvmalv.
- B: android-helper APK lokalda yig'ildi (12.7 KB), CI job qo'shildi.
- Quruvchi: 1, 2, 5–13 bandlar, 226 test. Keyingi: 3, 4, 14.
- Quruvchi: 3 (Wikipedia rasmi), 14 (yordamchi: o'rnatish, belgilar), 4 (scrcpy v5.0.1 CI'da, SHA-256), 247 test. Keyingi: tekshiruvchi + foydalanuvchi sinovi (1–14).

## Oldingi ish: v1.2.0 — TUGADI (2026-12-08), tafsilot git tarixida.

## To'xtash
(hozircha yo'q)
