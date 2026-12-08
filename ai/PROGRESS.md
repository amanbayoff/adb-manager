# Jarayon (PROGRESS)

Uzoq ish shu yerda bosqichma-bosqich yoziladi. Yangi sessiya avval shu faylni o'qiydi va birinchi bajarilmagan qadamdan davom etadi.
Har bir qadamdan keyin yangilanadi va commit qilinadi. To'xtab qolsa, sababi "To'xtash" bo'limiga yoziladi.

## Joriy ish: v1.2.0 (dizayn bo'yicha yangi interfeys, ikki til, yangi ikonka)
Egasi rejani va barcha tavsiyalarni tasdiqlagan; release'ni ham o'zim chiqarishga ruxsat bor (2026-12-08, egasi uxlayapti).
Rasmlar: docs/design/design.png (7 ekran), docs/design/icon.png.

Qarorlar:
- i18n.py: T = {kalit: (ru, uz)}, t(kalit). adbcore/updater xabarlari ham kalitga o'tdi; updater.WHATS_NEW[ver] = {ru, uz}.
- Til, mavzu, accent o'zgarsa butun oyna qayta quriladi (rebuild), holat saqlanadi; qayta ishga tushirish shart emas.
- Mavzu: light/dark/system (Windows winreg AppsUseLightTheme, aks holda light). Ranglar app.THEMES/ACCENTS (rasmdan o'lchangan).
- Ctrl+K: yuqori qidiruv; joriy bo'lim ro'yxatini filtrlaydi (hozircha Ilovalar).
- Ilovalar: versiya bitta `dumpsys package`dan, hajm faqat tanlangan ilova uchun.
- Ikonka: stdlib skripti bilan .ico (PNG ichida) va kichik PNG; burchaklar shaffof.
- Sinov: python3.12 + xvfb (konteynerda python3.13'da tkinter yo'q).

## Bosqichlar (v1.2.0)
- [x] 1. Qobiq, dizayn tizimi, i18n (8 bo'lim, yuqori panel, mavzu, accent, Устройства, Журнал, Трансляция, Настройки sub-bo'limlar)
- [x] 2. Обзор (PR #19 merge)
- [x] 3. Приложения (PR #20 merge)
- [x] 4. Файлы (PR #21 merge)
- [x] 5. Инструменты (vkladkalar) va Журнал (LogCat) (PR #22 merge)
- [x] 6. Настройки (Запускать вместе с Windows) (PR #23 merge)
- [x] 7. Трансляция экрана (tekshirildi, o'zgarish kerak emas)
- [x] 8. Ikonka (oyna, exe, o'rnatuvchi) (6 bilan bitta PR)
- [x] Release v1.2.0 (PR #24, workflow_dispatch, 4 fayl bor)

## Jurnal
- 2026-12-08: v1.2.0 rejasi tasdiqlandi. 1-bosqich: kod yozildi, 155 test o'tadi (xvfb).

- 1-bosqich: 2-agent 4 xato, 3-agent 1 major + 4 minor tuzatildi. PR #18 merge qilindi (CI o'tdi).
- 2-bosqich: Обзор, adbcore battery/storage/ls/push/pull, fakeadb kengaytirildi (dumpsys battery, df, ls, push; scope'dan farq, hisobotda aytiladi). 163 test.

## Oldingi ish: v1.1.0 — TUGADI (2026-12-08), tafsilot git tarixida.

## To'xtash
(hozircha yo'q)
- 2-bosqich: PR #19 merge qilindi (CI o'tdi).
- 3-bosqich: adbcore versions/apk_size, vkladkalar, ustunlar, ⋮ menyu. 169 test.
- 3-bosqich: 2-agent 3 xato (versiya/hajm keshi), 3-agent 3 major (bekor qilish matni, ustun kengligi, muhim belgisi) tuzatildi. 173 test.
- 3-bosqich: PR #20 merge qilindi.
- 4-bosqich: Файлы sahifasi, 175 test.
- 4-bosqich: 2-agent 4 xato, 3-agent 2 major (tushunarsiz xato, natija xabari yo'q) tuzatildi; fakeadb pull papkaga. 8-bosqich ikonka fayllari, build.yml, installer.iss qo'shildi (oyna ikonkasi hali yo'q). 178 test.
- 4-bosqich: PR #21 merge (CI: pyinstaller --icon va Inno Setup o'tdi).
- 5-bosqich: Инструменты vkladkalari, wake/kesh/jurnal saqlash, Журнал LogCat tugmasi. 179 test.
- 5-bosqich: 2-agent 1 xato, 3-agent major yo'q, 5 minor tuzatildi (LogCat filtri, timeout matni, tugma nomi, o'lcham maydoni); fakeadb logcat -d va trim-caches. 181 test.
- 5-bosqich: PR #22 merge. 6+8: autostart (winreg), iconphoto, chap panel logotipi. 183 test.
- 6+8: 2-agent 3 xato (reyestr kaliti yo'q/ruxsat yo'q, o'chirishda yozuv qolishi), 3-agent major yo'q; Reset tilni saqlaydi. 186 test.
- 6–8: PR #23 merge. Release v1.2.0 tayyorlanmoqda (VERSION, WHATS_NEW, CHANGELOG).
- Release v1.2.0 chiqdi: https://github.com/amanbayoff/adb-manager/releases/tag/v1.2.0 (teg push va release API bloklandi; workflow_dispatch tag=v1.2.0 ishladi). v1.2.0 ishi tugadi.
