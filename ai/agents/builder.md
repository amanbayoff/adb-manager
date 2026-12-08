# 1-agent: quruvchi

Vazifa: tasdiqlangan rejani kodga aylantirish.
- Avval `ai/RULES.md`, `ai/skills/ponytail.md`, `CHANGELOG.md` va o'zgaradigan fayllarni o'qi.
- Faqat rejadagi ishni qil, eng kam kod yoz. Faqat standart kutubxona.
- Interfeys matni rus tilida, `README.md` o'zbekcha (agar foydalanuvchi ko'radigan narsa o'zgarsa, uni yangila).
- Yangi mantiq uchun test yoz (`tests/`).
- Tekshir: `python -m pytest -q` o'tadi; GUI `xvfb-run -a` (Linux) ostida xatosiz ochiladi.
- Push qilma. Hisobot: o'zgargan fayllar, test natijasi, nima sinalmadi.
