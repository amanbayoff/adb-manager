# Holat

Versiya 1.10.0 RELIZ QILINDI (2026-12-24): CI yashil (362 test), reliz fayllari (exe, manifest, o'rnatgich, zip) yuklandi, update tekshirildi (SHA-256 mos, 1489 chunk). Tarix: `CHANGELOG.md`.

## 2.0.0 rejasi (oddiy odamlar uchun, bitta to'liq reliz, beta yo'q; UI: PySide6, Fluent)
1. [ ] **Maket:** `docs/design/maket-2.0/` (Обзор, menyu, tasdiq, Приложения, Перенос телефона; och/qorong'i). Tayyor, foydalanuvchi TASDIG'I KUTILYAPTI.
2. [ ] **Asos:** PySide6 oynasi, yon menyu, mavzu, ru/uz. Qt (LGPL) va UAD bazasi (GPL-3.0, loyiha MIT) litsenziyalari, exe hajmi tekshiriladi.
3. [ ] **Eski sahifalarni ko'chirish** + «Действия с телефоном» (Выключить, Перезагрузить: обычная/Recovery/Bootloader/Fastbootd, ekran yoqish/o'chirish). Shu bosqichdan boshlab CI'da sinov exe'si (relizsiz).
4. [ ] **Aqlli debloat:** izoh + xavf darajasi (UAD bazasi), «xavfsizlarini tanlash».
5. [ ] **Ilovani alohida oynada ochish** (scrcpy `--new-display --start-app`).
6. [ ] **Kontakt, SMS, qo'ng'iroqlar zaxirasi** (SMS: avval faqat kompyuterga saqlash).
7. [ ] **Telefon ko'chirish ustasi** (sinash uchun 2 ta telefon kerak).
8. [ ] **Bir nechta telefon, ssenariylar, jonli grafiklar** (CPU, RAM, FPS, harorat).
9. [ ] **Yakun:** Tkinter kodi almashtiriladi, testlar, Windows build, 1.10.0 dan yangilanish sinovi, hisobot, reliz ruxsati.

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

## Oxirgi hisobotlar (yangisi tepada, ko'pi bilan 5 ta)
- Qilindi: 2.0 maketi (PySide6, namuna ma'lumot bilan, 8 surat). Dastur kodiga tegilmadi. 362 test o'tdi. Holat: 1/9, tasdiq kutilyapti. Keyingi: 2-bosqich — asos.
- Qilindi: 4-bosqich — "Сброс" oynasi bosqichli (FRP): Google akkaunt aniqlash + o'chirish ekranini ochish; akkaunt qolguncha reset bloklangan; keyin so'z-tasdiq + reset ekrani. uiautomator yo'q (faqat ekran ochish). 7 yangi test. BARCHA 4 BOSQICH TUGADI. Keyingi: to'liq test + reliz (1.10.0) ruxsati.
- Qilindi: scrcpy sozlamalari (o'lcham/fps/bitreyt/ekran o'chirish/uxlamaslik/teginish; cfg'ga saqlanadi; scrcpy 1.x/2.x bayrog'i avto). 9 yangi test. 3-bosqich tugadi (3/3). Keyingi: 4-bosqich reset ERTALABGA qoldirildi (akkaunt). Reliz tayyorgarligi.
- Qilindi: "Неиспользуемые приложения" (App Standby rare/restricted/never, bitta shell skan; Android 9+). Ещё ▾ menyusida. 5 yangi test, jami 351. Holat: 3-bosqich 2/3. Keyingi: scrcpy sozlamalari.
- Qilindi: Bir bosishli "Перейти на Wi‑Fi" (USB->Wi‑Fi: IP o'qish + tcpip + connect). 6 yangi test, jami 346. Holat: 3-bosqich 1/3. Keyingi: ishlatilmayotgan ilovalar.
