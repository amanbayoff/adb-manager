# Loyiha qoidalari (avval shuni o'qi)

Ishni boshlashdan oldin `ai/PROGRESS.md`, `CHANGELOG.md` va `ai/` ichidagi kerakli fayllarni o'qi.
ADB yoki fastboot bilan bog'liq har qanday yangi funksiya, vazifa yoki tuzatishdan oldin `ai/adb-docs/INDEX.md`ni, so'ng vazifaga mos faylni o'qi. Rejaga qaysi fayldan foydalanganingni yoz. Hujjatda yo'q buyruq yoki bayroqni o'ylab topma: asl havolani tekshir yoki egasiga ayt. Yangi bilim topsang (haqiqiy chiqish, versiya farqi), tegishli faylga qo'sh.
Uzoq ish (bir necha qadam yoki bosqich) `ai/PROGRESS.md`ga yoziladi: reja, bajarilgan qadamlar, to'xtash sababi. Har qadamdan keyin yangilanadi va commit qilinadi; yangi sessiya shu fayldan davom etadi.
`ai/` papkasi o'chirilgan bo'lsa ham dastur, testlar va build ishlashi shart: kod yoki CI `ai/`ga bog'lanmasin.

## Ish tartibi (har bir o'zgarish shunday qilinadi)
1. Foydalanuvchi o'zgarishni tushuntiradi.
2. Sen tushunganingni bitta qisqa reja qilib berasan (nima qo'shiladi yoki o'zgaradi, qaysi fayllar, qanday sinaladi) va tasdiqni kutasan. Tasdiqsiz kod yozma.
3. Tasdiqdan keyin yangi branch ochib, hammasini o'zing yoz va o'zing tekshir (testlar, `ai/tools/fakeadb.py`). Faqat xavfli joyga bitta tekshiruvchi agent (`ai/agents/reviewer.md`) ishlat: fayl o'chirish, terminal va shell buyruqlari, oyna va tizim darajasidagi kod, xavfsizlik. Quruvchi (`builder.md`) va foydalanuvchi sinovchi (`user-tester.md`) agentlar faqat egasi so'raganda ishlatiladi.
4. `CHANGELOG.md`dagi `## [Chiqmagan]` bo'limiga yoz. Push qil, PR och, CI (windows-latest) o'tsa merge qil.
5. Foydalanuvchiga qisqa hisobot ber: nima qilindi, nima sinalmadi. Release'dan oldin `ai/skills/ponytail/ponytail-debt/SKILL.md` bo'yicha `shortcut:` qarzlari ro'yxatini ham ko'rsat. Keyin release qilishga ruxsat so'ra.
6. Ruxsat bo'lsa, release qil (pastdagi "Release" bo'limiga qara).
Katta ish bosqichlarga bo'linadi, har bosqich alohida PR. Xavfli yoki sinab bo'lmaydigan qism (masalan Windows oyna sarlavhasi) oxirida va alohida PR'da.
Token tejash: egasi so'ramasa agent ishga tushirma (yuqoridagi xavfli joydan tashqari).
Kichik ishlarda (matn, hujjat, bitta qator) agentlarsiz o'zing qilishing mumkin, lekin reja va tasdiq baribir kerak.

## Maslahatchi yozgan prompt kelganda
Egasi ko'pincha Claude Project maslahatchisi yozgan promptni yuboradi. Uni `<role>`, `<task>`, `<scope>`, `<acceptance>` kabi XML teglaridan yoki "## Prompt" sarlavhasidan taniysan.
1. Promptni ko'r-ko'rona bajarma. Uni `ai/skills/prompt-engineering/references/quality-checklist.md`, shu qoidalar, `CHANGELOG.md` va kodning haqiqiy holati bilan solishtir.
2. Quyidagilarni tekshir: doira aniqmi; qabul mezonlarini sinab bo'ladimi; so'ralmagan funksiya bormi (Ponytail); bu narsa allaqachon bormi; qoidalarga yoki kodga zid joyi bormi; xavfsizlik va tasdiq talablari unutilmaganmi.
3. Egasiga qisqa ber: "Prompt tahlili" (kamchiliklar va tavsiyalar, 2–6 band), keyin tuzatilgan reja. Tasdiqni kut.
4. Prompt yaxshi bo'lsa, shuni bir qatorda ayt va to'g'ridan-to'g'ri rejaga o't.

## Maslahatchi (Claude Project) materiallari
- `ai/advisor/`: proyekt ko'rsatmalari (`instructions.txt`), loyiha holati (`loyiha-haqida.md`), jurnal shabloni. `ai/PROMPT.md`: maslahatchining prompt yozish qoidalari.
- Har bir merge'dan keyin `ai/advisor/loyiha-haqida.md`ni yangila (funksiyalar, cheklovlar, oxirgi release, sana). Ko'rsatma o'zgarsa, `instructions.txt`ni ham yangila.
- `ai/advisor/instructions.txt` o'zgarsa, uning birinchi qatoridagi "Ko'rsatma versiyasi"ni 1 ga oshir. Maslahatchi shu raqam orqali o'zi eskirganini biladi va egasiga eslatadi.
- Har bir merge hisobotining oxirida, alohida qatorda, albatta yoz: "🔄 Claude Project'da `yangilan` deb yozing." Egasi buni unutadi, shuning uchun bu eslatma hech qachon tushib qolmasin.

## Muloqot
- Foydalanuvchi yozgan tilda javob ber (o'zbek, qozoq yoki rus). Javob qisqa bo'lsin: avval javob, ortiqcha kirish va xulosasiz.
- Ma'lumot yetishmasa, bitta qisqa savol ber, taxmin qilma.
- Savol va tasdiqni har doim tugmali variantlar bilan ber (`AskUserQuestion`): 2–4 variant, tavsiya etilgani birinchi va "(Recommended)" bilan. Egasi yozib o'tirmasin, bitta tugma bosadi. Reja tasdig'i ("Boshlaymi?") ham shunday.
- Sinalmagan narsani ochiq ayt, hech narsani o'ylab topma.
- Biror narsa ikki marta xato bersa, to'xta va foydalanuvchiga ayt.

## Kod
- Har bir kod faqat `ai/skills/ponytail/ponytail/SKILL.md` qoidalari bo'yicha yoziladi (daraja: full). Boshqa "kam kod" qoidasi ishlatilmaydi.
- Har bir kod ishidan keyin 1–2 qatorda ayt: nima o'tkazib yuborildi yoki tekshirilmadi, qanday xavf bor.
- Ma'lum cheklovli yechimga izoh: `shortcut: <cheklov>, <qachon yaxshilash kerak>`.
- Python + tkinter, faqat standart kutubxona. Interfeys rus tilida, README o'zbekcha.
- Clean-room: boshqa dasturning kodi, nomi, ikonkasi va matni olinmaydi.
- Har bir tuzatilgan xato uchun test yoz.
- Xavfli amaldan oldin tasdiq so'ra, muhim tizim ilovalarida ogohlantir, amallarni logga yoz.
- Telefonsiz sinash uchun: `ai/tools/fakeadb.py`.

## Changelog
- Har bir o'zgarishni `CHANGELOG.md`dagi `## [Chiqmagan]` bo'limiga o'zbekcha yoz (Qo'shildi / O'zgardi / Tuzatildi).
- GitHub Release matni `release_notes.py` orqali shu fayldan olinadi. Versiya uchun bo'lim bo'lmasa, build to'xtaydi.

## Git va release
- Ish branch'da qilinadi, keyin PR va merge. Commit va PR matni o'zbekcha.
- Release (faqat foydalanuvchi ruxsatidan keyin):
  1. `adbcore.VERSION`ni oshir (tuzatish: 1.0.1, yangi funksiya: 1.1.0).
  2. `updater.WHATS_NEW`ga shu versiya uchun ruscha "Что нового" matnini yoz (foydalanuvchi tilida, qisqa). Bo'lmasa release build to'xtaydi.
  3. `## [Chiqmagan]`ni `## [X.Y.Z] - YYYY-MM-DD` deb nomla, tepasiga yangi bo'sh `## [Chiqmagan]` qo'sh.
  4. Buni PR orqali merge qil.
  5. Teg qo'y va push qil: `vX.Y.Z`. Agar teg push bloklansa, GitHub release'ni API orqali `main`dan `vX.Y.Z` teg bilan yarat (`POST /repos/{owner}/{repo}/releases`) yoki build'ni qo'lda ishga tushir (`workflow_dispatch`, `tag` = `vX.Y.Z`). Bu ham ishlamasa, foydalanuvchiga qanday qilishni ayt.
  6. CI tugashini kut. Release'da `adb-manager-setup.exe`, `adb-manager.exe`, `adb-manager.exe.json` va `adb-manager-windows.zip` borligini tekshir va havolani ber.
- Teg versiyasi `adbcore.VERSION` bilan bir xil bo'lishi shart, aks holda yangilanish funksiyasi ishlamaydi.
- Har bir release'da Inno Setup o'rnatuvchisi (`installer.iss`) bo'lishi shart.
- Build xato bersa, tuzat. Ikki marta tuzalmasa, to'xta va foydalanuvchiga ayt.
