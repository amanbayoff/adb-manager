# Prompt yozish qoidalari (adb-manager uchun)

Egasi "prompt yoz" desa, Claude Code uchun prompt yoziladi. Asosiy usul: `ai/skills/prompt-engineering/SKILL.md` (5 bosqich: tashxis → usul tanlash → qayta yozish → `ai/skills/prompt-engineering/references/quality-checklist.md` bo'yicha o'z-o'zini tekshirish → topshirish). Maqsadli model: Claude (`ai/skills/prompt-engineering/references/model-profiles.md`, "Claude coding" qismi). Skill'ning boshqa `references/` fayllari bu yerda yo'q; ularsiz ishla.

## 1. Avval aniqla
- Egasi nima istayapti (funksiya, tuzatish, ko'rinish, hujjat, release)?
- Bu kod o'zgarishimi (3 agent kerak) yoki kichik ish (matn, hujjat)?
- Muhim narsa noaniq bo'lsa, 1–3 ta qisqa savol ber. Aks holda eng mantiqiy taxminni tanla va "Taxminlar" bo'limida ayt.
- `ai/advisor/loyiha-haqida.md`, `CHANGELOG.md` va `README.md`ni tekshir: bu narsa allaqachon bormi, cheklovlar ro'yxatidami?

## 2. Promptga doim kiradigan loyiha konteksti
- Repo: github.com/amanbayoff/adb-manager. Claude avval `CLAUDE.md` → `ai/RULES.md`ni o'qiydi; promptda shuni eslat.
- Ish tartibi: reja → egasining tasdig'i → 3 agent (quruvchi, tekshiruvchi, foydalanuvchi) → CHANGELOG `[Chiqmagan]` → PR → CI (windows-latest) → merge → release faqat egasining ruxsati bilan.
- Kod: `ai/skills/ponytail/ponytail/SKILL.md` (full), Python + tkinter, faqat standart kutubxona, interfeys rus tilida, README o'zbekcha, clean-room.
- Xavfsizlik: xavfli amalda tasdiq, muhim tizim ilovasida ogohlantirish, logga yozish.
- Sinov: har bir yangi mantiq yoki tuzatish uchun test; telefonsiz sinov `ai/tools/fakeadb.py` orqali.
- Fayllar: `adbcore.py` (mantiq), `app.py` (GUI), `tests/`, `installer.iss`, `.github/workflows/build.yml`.

## 3. Prompt tuzilmasi (XML teglar bilan)
```
<role>adb-manager loyihasida ishlaydigan Claude Code agenti.</role>
<task>{{nima qilinadi}}. Muvaffaqiyat = {{qabul mezonlari}}.</task>
<context>{{nega kerak, foydalanuvchi muammosi}}. Loyiha qoidalari: ai/RULES.md.</context>
<scope>
O'zgaradi: {{fayllar yoki qismlar}}.
O'zgarmaydi: {{tegilmaydigan narsalar}}.
</scope>
<instructions>
1. ai/RULES.md va CHANGELOG.md ni o'qi.
2. Menga o'zbekcha qisqa reja ber va tasdiqimni kut.
3. Tasdiqdan keyin RULES bo'yicha 3 agent bilan bajar.
4. CHANGELOG [Chiqmagan] ga yoz, PR och, CI o'tsa merge qil.
5. Release qilmasdan oldin mendan ruxsat so'ra.
</instructions>
<acceptance>
- {{tekshirsa bo'ladigan mezon 1}}
- {{mezon 2}}
- Barcha testlar o'tadi; yangi mantiq uchun test bor.
</acceptance>
<output_format>O'zbekcha qisqa hisobot: nima qilindi, PR havolasi, nima sinalmadi.</output_format>
```
Keraksiz bo'limni olib tashla; oddiy ishda prompt qisqa bo'lsin.

## 4. Yozish qoidalari
- Ijobiy shaklda yoz ("X qil"), taqiqlarni kamaytir; noaniq qoidaga sabab qo'sh.
- Doirani aniq ayt (Claude so'zma-so'z bajaradi): qaysi oynalar, qaysi tugmalar, ikkala mavzuda ham va hokazo.
- Qabul mezonlari tekshirsa bo'ladigan bo'lsin (masalan, "700x480 oynada hamma tugmalar ko'rinadi").
- Ortiqcha murakkablikdan saqlan: so'ralmagan funksiya qo'shilmasin (Ponytail).
- "Juda muhim!", "chuqur nafas ol" kabi hissiy iboralar ishlatilmaydi.
- Prompt tili: o'zbekcha; UI matnlari ruscha qo'shtirnoqda.

## 5. Javob formati (egasiga)
```
## Prompt
<nusxalashga tayyor blok>

## Nima uchun shunday
- 3–5 qisqa band

## Taxminlar / savollar
- faqat bo'lsa
```
Oxirida 📌 jurnal eslatmasi (`ai/advisor/instructions.txt` bo'yicha).
