# Holat

Versiya 2.0.0 RELIZ QILINDI (2026-12-25, teg `v2.0.0`): CI yashil, fayllar yuklandi, 1.10.0 yangilovchisi haqiqiy havoladan yukladi (SHA-256 mos). `main`ga qo'shildi. Tarix: `CHANGELOG.md`.

## 2.0.0 rejasi (oddiy odamlar uchun, bitta to'liq reliz, beta yo'q; UI: PySide6, Fluent)
1. [x] **Maket:** `docs/design/maket-2.0/` (Обзор, menyu, tasdiq, Приложения, Перенос телефона; och/qorong'i). Tasdiqlandi.
2. [x] **Asos:** `main_qt.py`, `qtui/` (`window.py` oyna/menyu/telefon tanlash/fon ishlar, `pages.py` sahifalar, `widgets.py`, `theme.py`, `config.py`), test: `tests/test_qt.py` (PySide6 kerak: `requirements-qt.txt`). 1.x (`app.py`) tegilmagan. CI: `.github/workflows/qt.yml` (`claude/**` push'da sinov exe'si va Windows suratlari, artifact `adb-manager-2-trial`; relizsiz).
   - Exe: 36,5 MB (1.x: ~13 MB).
   - Qt LGPL-3.0: manba kod va yig'ish skripti ochiq, shuning uchun onefile mumkin; matn Настройки → Лицензии'da. RELIZGACHA: LGPL/GPL matnlari paketga qo'shilsin.
   - UAD bazasi GPL-3.0: exe/repo'ga QO'SHILMAYDI, foydalanuvchi kompyuteriga UAD GitHub'idan yuklanadi (4-bosqich). Bu mening talqinim, yurist xulosasi emas.
   - Artifact serveri bu konteynerdan yopiq: suratlarni foydalanuvchi ko'radi.
3. [x] **Eski sahifalar ko'chirildi** + «Действия с телефоном» (`qtui/phone.py`: ekran yoqish/o'chirish, o'chirish, qayta yuklash turlari). Sahifalar: `overview.py`, `devices.py`, `apps.py` + `appwindows.py` + `procs.py`, `files.py`, `mirror.py`, `toolspage.py` + `console.py`, `journal.py`, `diag.py`, `settings.py`; yangilanish: `updates.py`. «Перенос телефона» hali bo'sh (7-bosqich).
   - CI sinov paketi (`adb-manager-2-trial`) ichida adb va scrcpy bor: haqiqiy telefonda sinash mumkin.
   - Tekshirilmagan: Windows'dagi ko'rinish, haqiqiy telefon (`reboot -p`, Fastbootd va boshqalar).
4. [x] **Aqlli debloat:** «Лишние приложения» tugmasi (Приложения). `debloat.py`: UAD bazasi (haftada bir yuklanadi, `cache/uad/`), xavf: Безопасные / С осторожностью / Для опытных, xavflilari yashirin. «Безопасные»ga faqat ikonkasiz, hech kimga kerak bo'lmagan va himoyaga aloqasiz ilovalar kiradi. 60 ga yaqin mashhur ilovaga o'z ru/uz izohimiz (`i18n.APPS`), qolganlari inglizcha + «Перевести» (brauzerda Google Translate).
   - Tekshirilmagan: `cmd package query-activities` javobi haqiqiy telefonda (o'qilmasa, hech narsa «xavfsiz» deyilmaydi, faqat reklama/statistika ro'yxati).
5. [x] **Ilovani alohida oynada ochish:** `qtui/appwin.py`, `core.scrcpy_app` (scrcpy `--new-display --start-app --flex-display`; scrcpy 3+ va Android 10+ kerak). Kirish: Обзор'dagi tugma, Приложения (tugma va menyu), Трансляция. Ko'rinish: telefondagidek / keng. Ikkinchi oyna ovozsiz (ovoz ikki marta chiqmasin).
   - Tekshirilmagan: haqiqiy telefonda ochilishi (qulf, bank ilovalari, vendor cheklovlari).
6. [x] **Kontakt, SMS, qo'ng'iroqlar zaxirasi:** `phonedata.py` (`content query`, root'siz), kompyuterga: contacts.vcf, sms.xml, calls.xml, messages.html. Kontaktlar .vcf orqali qaytadi; SMS/qo'ng'iroq faqat saqlanadi; MMS/RCS/rasm yo'q.
7. [x] **Telefon ko'chirish:** `transfer.py` + `qtui/transfer.py`: ilovalar (APK), rasm/video, hujjat, musiqa, kontakt. Ustiga yozmaydi, qayta bosilsa davom etadi, hajm yangi telefonda tekshiriladi.
8. [x] **Bir nechta telefon, ssenariylar, jonli grafiklar:** `scenario.py`, `qtui/scenarios.py`, `qtui/chart.py`. FPS: `dumpsys gfxinfo` (ko'p o'yinlarda yo'q).
9. [x] **Yakun:** Tkinter kodi olib tashlandi, `build.yml` bitta (branch, main, tag): testlar, exe, o'rnatgich, 1.10.0 dan yangilanish sinovi (`tests/update_check.py`). Emulyator sinovi: `device.yml`. Foydalanuvchi ruxsati: hammasini o'zim sinayman, hammasi ishlasa relizga chiqaraman.

## 1.10.0 rejasi (bosqichma-bosqich, `[Chiqmagan]`ga yig'ilyapti)
1. [x] **1-bosqich — ichki:** kod tozalash + "Barcha keshlarni tozalash" kengaytirildi (trim-caches + tashqi kesh + eskiz + log buferi).
2. **2-bosqich — dizayn:**
   - [x] Tema sayqallandi (sv-ttk EMAS — u mavjud dizaynni buzardi; palitra/accent/radius yangilandi). Windows'da ko'rish qoldi.
   - [x] O'ngdan chiqadigan panel (drawer): `modal()`/`window()` endi `Panel` (Toplevel o'rniga). Barcha sub-oynalar panelga ko'chdi.
   - [x] Приложения tugmalari: "Действия ▾" + "Ещё ▾" + "Установить APK" (kontekstga qarab).
   - [x] Процессы: "Действия ▾" (kontekstli) + o'ng-tugma menyu.
   - [x] Инструменты va Обзор ko'rib chiqildi — allaqachon toza (yorliqli guruhlar, Notebook tablar); menyuga majburlash aniqlikni yomonlashtirardi, shuning uchun tegilmadi.
   - Muhim: bu Linux konteynerda GUI test + surat ishlaydi (python3.12 + tk venv: scratchpad/guivenv). 340 test o'tdi.
3. [ ] **3-bosqich — funksiyalar:**
   - [x] Bir bosishda Wi-Fi'ga o'tish ("Перейти на Wi‑Fi").
   - [x] Ishlatilmayotgan ilovalar (App Standby savatlari).
   - [x] scrcpy sozlamalari.
4. [x] **4-bosqich — reset:** akkauntlarni aniqlash + to'g'ri ekranlarga olib borish (yarim-avto) + ixtiyoriy uiautomator avto-urinish. Root'siz FRP "sehr" bilan ochilmaydi; akkaunt reset'dan oldin o'chirilgani uchun FRP chiqmaydi.
   Helper'ga tegilmaydi.

## Qoldi: haqiqiy telefon va Windows'da sinash
- [ ] Ilova ikonkalari
- [ ] Telefon rasmi / ekrani
- [ ] Batareya sikli (chiqmasa: "Подробнее" → xom ma'lumotni saqlash)
- [ ] APK sudrab tashlash, QR bilan ulash
- [ ] Ruxsatlar, xotira tahlili, rasm zaxirasi, matn yuborish, Диагностика

## 2.1.0 rejasi
1. [x] **Komponentlar:** «Настройки → Компоненты» (`components.py`, `qtui/parts.py`): scrcpy, adb, UAD ro'yxati; tanlab yangilash, summa tekshiruvi, eskisiga qaytish, haftalik tekshiruv va belgi. scrcpy'ning yangi katta versiyasi (`SCRCPY_TESTED`dan katta) oldindan belgilanmaydi.
2. [x] **Raqobatchilar va foydalanuvchi fikrlari** (4PDA, GitHub Issues, qidiruv parchalari; Reddit chiqmadi, Trustpilot va sayt sahifalarining o'zi ochilmadi). Topilgan, bizda ham bor:
   - A. Android 17: `pm uninstall --user 0` tizim ilovalarida rad etiladi ("Only root can delete system app"): `disable-user`ga o'tish. HyperOS 4'da u ham ishlamasligi mumkin (bitta manba).
   - B. Translyatsiyada kirillcha yozilmaydi: scrcpy `--keyboard=uhid` sozlamasi + raqamli yordam.
   - C. Xiaomi: «Отладка по USB (настройки безопасности)» yoqilmasa sichqoncha/klaviatura ishlamaydi: tushuntirish yo'q.
   - D. Wi-Fi port har safar o'zgaradi: mDNS orqali o'zi topib ulash.
   - E. Ilova uchun ish stoli yorlig'i (o'z ikonkasi bilan).
   - F. Telefonni mikrofon/kamera qilish.
3. [x] **Tuzatish:** A (`core.hide`), B (`scrcpy_uhid`), C (`core.input_blocked`), D (`tools.wifi_look`, `find_known`) qilindi. E (`shortcut.py`) ham qilindi; F (mikrofon) yo'q: kompyuterga drayver kerak. `device.yml`ga Android 17 (37.2) va scrcpy 5.2 qo'shildi.
   - Tekshirilmagan: haqiqiy Xiaomi/HyperOS, haqiqiy Wi-Fi'da qayta ulanish, kirillcha yozish.

## Kamera va mikrofon (branch `claude/gallant-brown-f0u474`, relizsiz, `main`ga qo'shilmagan)
1. [x] **Windows qismi:** `native/` (virtual kamera, VB-CABLE jim o'rnatish/o'chirish). Windows Server 2025 x64 va Windows 11 ARM CI'da o'tdi.
2. [x] **Telefon qismi:** yordamchi v4 (`CamService`, `Cam`, `Video`). Emulyator: Android 14 va 17 da oqim, Android 10 da «eski» xabari.
3. [x] **Mantiq va sahifa:** `camera.py`, `qtui/camera.py`, ru/uz matnlar.
4. [x] **Yig'ish:** exe, zip, o'rnatgich; dastur o'chirilganda drayverlar ham o'chadi (`tests/camera_packed_check.py`).
5. [x] **Sinov va hujjatlar.**
6. [x] **Telefondan boshqarish:** ADB Helper oynasida kamera, mikrofon, old/orqa, sifat, chiroq, ko'zgu. Holatning egasi telefon, kompyuter unga moslanadi (`CONTRACT.md`, `set`). Telefonda bitta ilova, nomi «ADB Helper».
- Qarorlar: faqat Windows 11; Wi‑Fi IP + kod bilan, video shifrlanmaydi; VB-CABLE muallifdan so'ralmay qo'shilgan (readme va sayt shartlari bir-biriga zid); foydalanuvchining o'z VB-CABLE'i o'chirilmaydi.
- Tekshirilmagan: haqiqiy telefon, telefon → Windows to'liq zanjiri bitta joyda, haqiqiy Wi‑Fi, chiroq, UAC oynasi, Zoom/Teams/Telegram, Smart App Control, qayta yoqishdan keyingi holat.
- Relizda: `VERSION`, `WHATS_NEW`, `CHANGELOG.md`ga kamera yozilsin.

## Oxirgi hisobotlar (yangisi tepada, ko'pi bilan 5 ta)
- Qilindi: kamerani telefondan boshqarish (ADB Helper), ikki tomon mos; 349 test o'tdi. Holat: 6/6. Keyingi: haqiqiy telefonda sinash, reliz faqat so'ralsa.
- Qilindi: telefon kamera va mikrofon o'rnida; testlar, 4 emulyator, Windows x64 va ARM, yig'ilgan dastur CI'da o'tdi. Holat: 5/5. Keyingi: haqiqiy telefonda sinash, reliz faqat so'ralsa.
- Qilindi: 2.1.0 reliz chiqdi, 5 ta fayl, nazorat summalari va 2.0.0 dan yangilanish yuklanishi (1.2 MB) tekshirildi. Holat: 3/3. Keyingi: haqiqiy telefonda sinash, so'ralsa `main`ga qo'shish.
- Qilindi: 2.1.0 to'liq sinaldi: Windows CI (komponentlar, yorliq, 2.0.0 va 1.10.0 dan yangilanish, o'rnatgich), Android 10, 14, 17 emulyatorlari 19/19. Tekshirilmagan: haqiqiy telefon, Xiaomi, Wi-Fi, kirillcha yozish. Bir marta (Android 17) ilova oynasi qayta ochilganda bo'sh qoldi, 32 urinishda qaytarilmadi. Holat: reliz qoldi: sessiyaga ruxsat yo'q (403), foydalanuvchi `v2.1.0` relizini shu branch'dan yaratadi. Keyingi: reliz fayllari va yangilanish yuklanishini tekshirish, so'ralsa `main`ga qo'shish.
- Qilindi: 3-bosqich, A–D tuzatishlari. Holat: 3/3. Keyingi: emulyator natijasi, keyin reliz haqida so'rash.
