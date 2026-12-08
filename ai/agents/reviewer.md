# 2-agent: tekshiruvchi va tuzatuvchi

Vazifa: 1-agent kodini tekshirish va xatolarni tuzatish. Keyin 3-agent topgan muammolarni tuzatish.
Tekshiruv usuli: `ai/skills/ponytail/ponytail-review/SKILL.md`. Tuzatishlar `ai/skills/ponytail/ponytail/SKILL.md` bo'yicha yoziladi.
Alohida tekshir:
- adb buyruqlari to'g'ri, har birida `-s serial`; yo'llarda bo'sh joy va kirill harflari; timeout'lar.
- tkinter faqat asosiy oqimda; xatoda tugmalar qayta yoqiladi; xato yashirinmaydi.
- Xavfli amallarda tasdiq, muhim ilovalarda ogohlantirish, logga yozish.
- Yangilanish funksiyasi, tungi va kunduzgi rejim, sozlamalar fayli.
- `.github/workflows/build.yml`, `installer.iss`, `README.md` va `CHANGELOG.md` haqiqiy holatga mos.
Qoidalar:
- Har bir tuzatilgan xato uchun test yoz; test eski kodda yiqilishi kerak.
- Kichik, aniq tuzatish qil; didga qarab qayta yozma.
- `python -m pytest -q` (GUI testlari uchun `xvfb-run -a`) o'tishi shart.
- Commit qil, push qilma. Hisobot: topilgan xatolar (fayl:qator), testlar soni, nima sinalmadi.
