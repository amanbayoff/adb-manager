# Jarayon (PROGRESS)

Uzoq ish shu yerda bosqichma-bosqich yoziladi. Yangi sessiya avval shu faylni o'qiydi va birinchi bajarilmagan qadamdan davom etadi.
Har bir qadamdan keyin yangilanadi va commit qilinadi. To'xtab qolsa, sababi "To'xtash" bo'limiga yoziladi.

## Joriy ish: v1.1.0 (yangi interfeys, asboblar, konsol, ulanish)
Egasi hammasini tasdiqlagan, release'ga ham ruxsat bor (2026-12-08).

Qarorlar (egasi tasdiqlagan):
- fakeadb kengaytiriladi; CI testlari unga bog'lanmaydi (monkeypatch).
- Ilova ikonkalari sozlamasi yo'q (manba yo'q).
- "Тихий режим": tasdiqsiz faqat oddiy ilovani o'chirish/muzlatish; muhim ilovalar, qayta yuklash, `wm size` doim so'raydi.
- Drag-drop yo'q (tkinter'da yo'q); bir nechta APK o'rnatish allaqachon bor ("Установить APK" → "Нет" = har biri alohida).
- fastboot va scrcpy topilmasa, tugma o'chiriladi va sababi yoziladi.
- Bitta aksent: #f59e0b, tungi fon grafit.
- Branch: `ccr-6df4c358-mk4y1c` (sessiya faqat shunga push qila oladi); har bosqich alohida PR, merge'dan keyin branch main'dan qayta boshlanadi.

## Bosqichlar
- [x] 1. Qobiq (yon panel, 5 bo'lim, palitra), Wi-Fi ulanish va tarix, ilova nomlari
- [x] 2. Инструменты (qurilma kartochkasi, skrinshot, ekran yozish, qayta yuklash, tugmalar, wm size, scrcpy)
- [x] 3. Консоль (Shell, LogCat, Fastboot, tezkor buyruqlar, qidiruv)
- [x] 4. Настройки va О программе
- [x] 5. Delta yangilanish (CDC bo'laklar + HTTP Range, manifest CI'da, resume, SHA-256, rollback, progress bar)
- [x] 5b. "Что нового": yangilanishdan keyin bir marta ruscha oyna (adbcore.WHATS_NEW, settings seen_version), CI tekshiradi, RULES release qadamiga qo'shiladi
- [x] Release v1.1.0

## Jurnal
- 2026-12-08: reja tasdiqlandi, 1-bosqich boshlandi.
- 2026-12-08: egasi delta yangilanishni qo'shdi (5-bosqich). Tajriba: 12.6 MB onefile exe, kichik o'zgarishda CDC bo'yicha 0.47 MB kerak (6 s). Yaxlit reja tasdiqlandi.
- 1-bosqich WIP commit qilindi: adbcore.py (NAMES, app_name, connect, disconnect) tayyor; app.py qobig'i yarim: connect/disconnect/set_keep/clear_history metodlari va yangi apply_theme (Side/Nav/NavSel/State/Dim/Link uslublari) hali yozilmagan, testlar moslanmagan.

- 1-bosqich: kod + 2-agent (5 tuzatish) + 3-agent (8 muammo, muhim yo'q; 7 tasi tuzatildi, uzun nomlarning kesilishi qoldi) tugadi; README/CHANGELOG yozildi. PR #11 merge qilindi (CI o'tdi).
- 2-bosqich: kod va testlar commit qilindi (312af12). 2-agent 3 xato + 3-agent 6 muammo (muhim yo'q) tuzatildi. PR #12 merge qilindi.
- 3-bosqich: kod; 2-agent 6 xato, 3-agent 5 muammo (1 muhim — fastboot tasdiqni chetlab o'tish, 2-agent tuzatgan) tuzatildi. PR #13 merge qilindi.
- 4-bosqich: kod, LICENSE; 2-agent 3 xato, 3-agent 5 muammo (1 muhim: katta shriftda tugmalar yo'qolardi → shrift 8–10) tuzatildi. updater.py + testlar + build.yml manifest ham shu PR'da (app'ga hali ulanmagan). Keyingi: PR, CI, merge, so'ng 5-bosqich (app'ga ulash, Что нового).

- 5-bosqich (stage5 lokal branch, PR #14 merge'dan keyin ccr branch'ga): updater app'ga ulandi, Что нового, README/CHANGELOG/RULES. Real Linux PyInstaller e2e: delta 4.1% (0.53/13 MB), selftest va rollback ishladi. PR #14 merge qilindi. 2-agent 4 xato, 3-agent 6 muammo (muhim yo'q) tuzatildi. PR #15 merge qilindi.
- Release: VERSION 1.1.0, CHANGELOG [1.1.0] commit qilindi. Keyingi: release PR, merge, teg v1.1.0, CI, assetlarni tekshirish.

- 2026-12-08: v1.1.0 chiqdi (teg push va release API bloklangan, workflow_dispatch bilan). 4 asset bor, manifest sha256 exe bilan mos, Range 206. Ish TUGADI.

## To'xtash
(hozircha yo'q)
