# Holat

Versiya 2.2.0 RELIZ QILINDI (2026-12-25, teg `v2.2.0`, branch `claude/gallant-brown-f0u474`): CI yashil, 5 ta fayl yuklandi, 2.1.0 yangilovchisi haqiqiy havoladan yukladi (2.4 MB, SHA-256 mos). `main`ga qo'shildi. Tarix: `CHANGELOG.md`.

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

## Kamera va mikrofon (2.2.0, `main`da)
1. [x] **Windows qismi:** `native/` (virtual kamera, VB-CABLE jim o'rnatish/o'chirish). Windows Server 2025 x64 va Windows 11 ARM CI'da o'tdi.
2. [x] **Telefon qismi:** yordamchi v4 (`CamService`, `Cam`, `Video`). Emulyator: Android 14 va 17 da oqim, Android 10 da «eski» xabari.
3. [x] **Mantiq va sahifa:** `camera.py`, `qtui/camera.py`, ru/uz matnlar.
4. [x] **Yig'ish:** exe, zip, o'rnatgich; dastur o'chirilganda drayverlar ham o'chadi (`tests/camera_packed_check.py`).
5. [x] **Sinov va hujjatlar.**
6. [x] **Telefondan boshqarish:** ADB Helper oynasida kamera, mikrofon, old/orqa, sifat, chiroq, ko'zgu. Holatning egasi telefon, kompyuter unga moslanadi (`CONTRACT.md`, `set`). Telefonda bitta ilova, nomi «ADB Helper».
- Qarorlar: faqat Windows 11; Wi‑Fi IP + kod bilan, video shifrlanmaydi; VB-CABLE muallifdan so'ralmay qo'shilgan (readme va sayt shartlari bir-biriga zid); foydalanuvchining o'z VB-CABLE'i o'chirilmaydi.
- Tekshirilmagan: haqiqiy telefon, telefon → Windows to'liq zanjiri bitta joyda, haqiqiy Wi‑Fi, chiroq, UAC oynasi, Zoom/Teams/Telegram, Smart App Control, qayta yoqishdan keyingi holat.

## 2.3.0 rejasi: ADB Helper yangi ko'rinishi va ilovalar qismi (branch `claude/gallant-brown-f0u474`)
Hammasi foydalanuvchi bilan savol-javobda kelishilgan, qayta so'ralmasin. Bitta relizda chiqadi. Foydalanuvchi «Boshla» dedi, keyin limit sabab yangi sessiyaga ko'chdi: kod hali yozilmagan. 2.2.0 kamerasi uning haqiqiy telefonida ishladi.

1. [x] **«Ilovalar» maketi:** `kamera.html` uslubida (quyida) ro'yxat, filtrlar, belgilash, ruxsatlar ekranlari. Suratini ko'rsatib, TASDIQ KUTILADI, keyin kod. **Tasdiqlandi:** `docs/design/adb-helper/ilovalar.html` (yorug'i `#light`, 6 ekran).
2. [x] **Yangi dizayn va ikki bo'lim:** (`Cam.java`, qismlari `Ui.java`, ranglar `res/values*`; «Ilovalar» bo'limi hozircha bo'sh, 4-bandda to'ladi) `docs/design/adb-helper/kamera.html` (ranglar, o'lchamlar, A–E holatlar ichida). Pastda ikki tugma: «Kamera» va «Ilovalar»; ilova Kamera'dan ochiladi. Dizayndan farqlar (tasdiqlangan):
   - Kutish holatida tugma «To'xtatish» (xizmat allaqachon ishlayapti); to'xtatilganda IP va kod ko'rinmaydi; ruxsat xatosida katta «Ruxsat berish» tugmasi.
   - Chiroq va Ko'zgu yonma-yon; eng kichik yozuv 12 sp; «o'chirse» emas «o'chirsa»; bir tarmoq haqidagi yozuv faqat Wi-Fi uchun.
   - Yorug'/qorong'i mavzu telefonga qarab. Til hozirgidek telefonga qarab (uz, aks holda ru). Kutubxonasiz, oddiy Android Views, nomli klasslar (anonim klass d8'ni yiqitadi).
3. [x] **Kamera qo'shimchalari:** (telefon: `Trust.java`, `CamTile.java`, `Cam.java`; kompyuter: `camera.py`, `qtui/camera.py`; protokol `CONTRACT.md` v5)
   - Bildirishnomada kamera va mikrofonni yoqish/o'chirish.
   - Ishonchli kompyuter: birinchi to'g'ri koddan keyin telefon «eslab qolaymi?» deydi, keyin kodsiz; muddatsiz, telefonda ro'yxat va «Unutish». ADB Helper ishlab turmasa ulanib bo'lmaydi.
   - Holat kartasida kompyuter nomi, USB yoki Wi-Fi, uzatish vaqti.
   - Tezkor sozlamalar tugmasi (Quick Settings): faqat Kamera oynasini ochadi.
   - Zoom, yorug'lik, fokusni qotirish: yig'iladigan «Tasvir sozlamalari» kartasida, ADB Manager'da ham; ikki tomon mos (`set`, `CONTRACT.md`).
4. [x] **Ilovalar, telefonda:** (`Apps.java`, ma'lumot `Info.java`; kompyuterda `tools.usage_access/usage_grant`, `AppsPage.usage`; belgilar `files/marks.json`; emulyator tekshiruvi `phone_apps`) ikonkali ro'yxat, qidiruv, hajm, oxirgi ishlatilgan vaqt; bosilsa Android sozlamasi ochiladi.
   - Boshida faqat foydalanuvchi o'rnatganlari; tizim ilovalari alohida filtrda, muhimlari ogohlantirish bilan.
   - Ishlatilmayotganlar: 1, 3 yoki 6 oy (boshida 3).
   - Belgilash: telefonda faqat belgilanadi; o'chirish yoki muzlatish ADB Manager'da tanlanadi va tasdiqlanadi.
   - Ruxsatlar nazorati: kamera, mikrofon, joylashuv, SMS ruxsatini olgan ilovalar; bosilsa Android sozlamasi ochiladi.
   - «Foydalanish ma'lumotlari» ruxsatini kompyuter bir marta so'rab, ADB orqali beradi; bo'lmasa telefon yo'l ko'rsatadi (emulyatorda tekshirilsin).
5. [x] **Ilovalar, kompyuterda:** (`core.read_info/fresh_info/apps_state`, `AppsPage.watch/show_ticked`, `AppWindows.holders/unused`, Jurnalda `revoke`) hajm, kesh, o'rnatilgan sana, manba, oxirgi ishlatilgan vaqt va saralash; ishlatilmayotganlar; tiniq ikonkalar (hozir 48 px, `Dump.SIZE`); telefonda ilova o'zgarsa, ro'yxat o'zi yangilanadi; telefonda belgilanganlar.
   - Ruxsatni bir bosishda olish: ruxsat turi tanlanadi, olgan ilovalar belgilangan holda chiqadi (tizim ilovalari belgilanmagan), keraksiz belgi olinadi, bitta tugma; qaytarish Jurnalda.
6. [ ] **Sinov:** testlar, emulyator (telefondagi tugmalar bosib), Windows yig'ilishi. `HELPER_VER` 5 qilindi. Windows `build` va emulyator (Android 10, 17 ×2) hammasi o'tdi; Android 14 da faqat `phone_apps` qayta ishga tushirildi (ish 40 daqiqalik chegaraga urilgan edi, xato emas). Haqiqiy telefon va Windows'da tekshirilmagan; 4–5-band tekshiruvlari: `phone_apps`, `icons`, `app_changes_and_permissions`.
7. [x] **Relizdan oldin:** (`build.yml` tayyor: `HELPER_KEYSTORE_B64`, `HELPER_KEYSTORE_PASS` secret'lari bo'lsa doimiy kalit, teg bilan kalitsiz yig'ilmaydi; foydalanuvchi secret'larni qo'shdi, CI shu kalit bilan imzoladi: SHA-256 `958165e9…cb4d5`, har yig'ilishda shu bo'lishi kerak) doimiy imzo kaliti (hozir har yig'ilishda yangi, ilova o'chirilib qayta o'rnatiladi). Foydalanuvchi GitHub Secrets'ga o'zi qo'shadi, qadamma-qadam ko'rsatiladi, kalit chatga yozilmaydi. Reliz tegini sessiya qo'ya olmaydi (403): relizni foydalanuvchi GitHub'da yaratadi, **Target**: ish branchi.
- Qo'shilmaydi (kelishilgan): telefonda jonli ko'rinish, qizish ogohlantirishi, fayl yuborish, chat, akkaunt.

## Oxirgi hisobotlar (yangisi tepada, ko'pi bilan 5 ta)
- Qilindi: 6-band sinovlari, helper v5, doimiy imzo kaliti (GitHub Secrets). Holat: 7/7. Keyingi: haqiqiy telefonda sinash; reliz faqat ruxsat bilan (versiya 2.3.0, `WHATS_NEW`, `CHANGELOG.md` tayyor, to'liq CI kutilmoqda).
- Qilindi: kompyuterda ilovalar hajmi, keshi, sanalari, manbasi, saralash, ishlatilmaganlar (1/3/6 oy), telefonda belgilanganlar, ro'yxat o'zi yangilanadi, ruxsatni birdan olish va Jurnaldan qaytarish. Holat: 5/7. Keyingi: 6-band, `device.yml` va `build` natijasi.
- Qilindi: telefonda «Ilovalar» bo'limi (ro'yxat, qidiruv, ishlatilmagan, tizim, belgilash, ruxsatlar), «Foydalanish ma'lumotlari» ruxsatini kompyuter bir marta so'rab beradi. Holat: 4/7. Keyingi: `device.yml` natijasi, keyin 5-band.
- Qilindi: ishonchli kompyuter, bildirishnomadagi tugmalar, tezkor tugma, kompyuter nomi va vaqt, zoom/yorug'lik/fokus ikki tomonda. Holat: 3/7. Keyingi: emulyator natijasi (`device.yml`), keyin 4-band.
- Qilindi: ADB Helper'ning yangi Kamera ekrani va pastki ikki tugma (yorug'/qorong'i, uz/ru). Holat: 2/7. Keyingi: 3-band, kamera qo'shimchalari.
