# Holat

Versiya 1.9.0 release qilingan (2026-12-24). Tarix: `CHANGELOG.md`.

## 1.10.0 rejasi (bosqichma-bosqich, `[Chiqmagan]`ga yig'ilyapti)
1. [x] **1-bosqich — ichki:** kod tozalash + "Barcha keshlarni tozalash" kengaytirildi (trim-caches + tashqi kesh + eskiz + log buferi).
2. **2-bosqich — dizayn:**
   - [x] Tema sayqallandi (sv-ttk EMAS — u mavjud dizaynni buzardi; palitra/accent/radius yangilandi). Windows'da ko'rish qoldi.
   - [ ] O'ngdan chiqadigan panel (barcha Toplevel oynalar shunga ko'chadi).
3. [ ] **3-bosqich — funksiyalar:** bir bosishda Wi-Fi'ga o'tish, ishlatilmayotgan ilovalar, scrcpy sozlamalari.
4. [ ] **4-bosqich — reset:** akkauntlarni aniqlash + to'g'ri ekranlarga olib borish (yarim-avto) + ixtiyoriy uiautomator avto-urinish. Root'siz FRP "sehr" bilan ochilmaydi; akkaunt reset'dan oldin o'chirilgani uchun FRP chiqmaydi.
   Helper'ga tegilmaydi.

## Qoldi: haqiqiy telefon va Windows'da sinash
- [ ] Ilova ikonkalari
- [ ] Telefon rasmi / ekrani
- [ ] Batareya sikli (chiqmasa: "Подробнее" → xom ma'lumotni saqlash)
- [ ] APK sudrab tashlash, QR bilan ulash
- [ ] Ruxsatlar, xotira tahlili, rasm zaxirasi, matn yuborish, Диагностика

## Oxirgi hisobotlar (yangisi tepada, ko'pi bilan 5 ta)
- Qilindi: Tema sayqallandi (sv-ttk mavjud dizaynni buzgani uchun undan voz kechildi; palitra/accent/radius yangilandi, mockup tasdiqlandi). Eslatma: bu Linux konteynerda Tkinter yo'q, UI faqat Windows'da render bo'ladi. Holat: 2-bosqich 1/2. Keyingi: o'ngdan chiqadigan panel.
- Qilindi: 1-bosqich (kod tozalash + "Barcha keshlarni tozalash" kengaytirildi, 2 yangi test). Holat: 1/4. Keyingi: 2-bosqich — zamonaviy tema + o'ngdan chiqadigan panel.
- Qilindi: `CLAUDE.md` yozildi. Holat: 1/1. Keyingi: telefonda sinash natijasini kutish.
