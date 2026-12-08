# O'zgarishlar tarixi

Har bir yangi versiya shu yerga yoziladi. Release matni shu fayldan avtomatik olinadi.

## [Chiqmagan]
### O'zgardi
- Maslahatchi jurnalni o'zi yozadi (ko'rsatma versiyasi 3); faylni qo'lda almashtirish shart emas.
- Yangilash eslatmasi: Claude Code har bir merge'dan keyin, maslahatchi esa repoda yangi ko'rsatma versiyasini ko'rganda `yangilan` deb yozishni eslatadi.
- Claude Project maslahatchisi uchun materiallar (`ai/advisor/`, `ai/PROMPT.md`) va prompt engineering skill'i (MIT) qo'shildi; Claude Code maslahatchi yozgan promptni tekshirib, kamchiliklarini aytadi.
- Kod yozish qoidasi sifatida asl Ponytail skill'i (MIT) `ai/skills/ponytail/`ga qo'shildi; agentlar shu bo'yicha ishlaydi.
- AI uchun barcha qoidalar, agentlar va vositalar `ai/` papkasiga jamlandi; README'ga "AI bilan ishlash" bo'limi qo'shildi.

## [1.0.0] - 2026-12-08
### Qo'shildi
- Release build `v1.0.0`, `V1.0.0` va `1.0.0` teglarida ham ishlaydi, qo'lda ham ishga tushiriladi.
- Windows o'rnatuvchisi `adb-manager-setup.exe` (Inno Setup, administrator huquqisiz).
- Qurilmani aniqlash (ulangan / ruxsat yo'q / tarmoqda emas holatlari).
- Ilovalar ro'yxati: foydalanuvchi, tizim, o'chirilgan, olib tashlangan, hammasi; qidiruv.
- Ilovani o'chirish (`pm uninstall --user 0`) va qaytarish.
- Ilovani muzlatish va yoqish.
- APK o'rnatish va APK nusxasini saqlash.
- Xavfli amaldan oldin tasdiq, muhim tizim ilovalarida ogohlantirish, amallar logi.
- Tungi va kunduzgi rejim.
- Yangilanishni tekshirish va o'rnatish (GitHub Releases).
- Split APK: bir nechta faylni birga o'rnatish va saqlash.
- Xato bo'lsa, sababi bilan oyna chiqadi; uzoq amallarda "Выполняется…" holati ko'rinadi.
- Dastur papkasiga yozib bo'lmasa, sozlamalar va log %APPDATA%\adb-manager papkasiga yoziladi.
- Muhim ilova ogohlantirishida tanlangan barcha ilovalar ko'rsatiladi, muhimlari belgilangan; adb ishlamasa qurilma ro'yxati tozalanadi va nima qilish kerakligi yoziladi; xato oynasida xato kodi uzun yo'l sababli kesilmaydi.
