# adb-manager: loyiha haqida (holat: 2026-12-08)

Repo: https://github.com/amanbayoff/adb-manager (ochiq)
Ishda: v1.2.0 (dizayn bo'yicha yangi interfeys, rus+o'zbek tili, yangi ikonka), `ai/PROGRESS.md`ga qarang. 1-bosqich (qobiq, i18n) , 2–5-bosqichlar (Обзор, Приложения, Файлы, Инструменты/Журнал) merge qilindi.
Oxirgi release: v1.1.0 (2026-12-08), unda `adb-manager-setup.exe`, `adb-manager.exe`, `adb-manager.exe.json` (delta manifest) va `adb-manager-windows.zip` bor.
Kod qoidasi: Ponytail skill (github.com/DietrichGebert/ponytail, MIT), repo ichida `ai/skills/ponytail/`.

## Dastur nima qiladi
- v1.1.0 (chiqdi): chap yon panel + 5 bo'lim (Приложения, Инструменты, Консоль, Настройки, О программе), tungi mavzu birlamchi, aksent #f59e0b; Wi‑Fi ulanish (`adb connect`, tarix); ro'yxatda "Nom (paket)"; "Инструменты" (ma'lumot, skrinshot, ekran yozish, qayta yuklash, tugmalar, wm size, scrcpy); "Консоль" (Shell, LogCat, Fastboot, tezkor buyruqlar); "Настройки" (shrift 8–10, shaffoflik, tihiy rejim, adb manbai va b.), MIT LICENSE; delta yangilanish (`updater.py`, release'da `adb-manager.exe.json`) va "Что нового" (`updater.WHATS_NEW`, release'da shart). Jarayon: `ai/PROGRESS.md` (5 bosqich + "Что нового" + release).
- Ulangan telefonni topadi va holatini ko'rsatadi (подключено / нет разрешения / не в сети).
- Ilovalar ro'yxati: 5 ta filtr (foydalanuvchi, tizim, o'chirilgan, olib tashlangan, hammasi) va qidiruv.
- Ilovani o'chiradi (`pm uninstall -k --user 0`) va qaytaradi (`cmd package install-existing`).
- Ilovani muzlatadi (`pm disable-user`) va yoqadi (`pm enable`).
- APK o'rnatadi (bir nechta fayl yoki split APK bo'lsa, `install-multiple`) va APK nusxasini saqlaydi.
- Xavfli amaldan oldin tasdiq so'raydi; muhim tizim ilovasida kuchli ogohlantirish (default "Нет"); hamma amallar logga yoziladi.
- Tungi va kunduzgi rejim (sozlama saqlanadi).
- Yangilanishni GitHub Releases'dan tekshiradi va yuklab, o'zini almashtiradi.
- adb.exe avval dastur papkasidan, keyin PATH'dan qidiriladi.
- Dastur papkasiga yozib bo'lmasa, sozlama va log `%APPDATA%\adb-manager` papkasiga yoziladi.

## Texnik tuzilma
- `adbcore.py` (~210 qator): adb bilan ishlash mantiqi, yangilanish.
- `app.py` (~430 qator): tkinter GUI.
- `tests/`: 140 pytest testi; `updater.py`: delta yangilanish (adb soxta qilinadi).
- `.github/workflows/build.yml`: windows-latest'da testlar, PyInstaller exe, Inno Setup o'rnatuvchisi va zip; teg bo'lsa Release (matn CHANGELOG.md'dan olinadi).
- `installer.iss`: o'rnatuvchi, administrator huquqisiz (`%LOCALAPPDATA%\Programs\adb-manager`).
- `ai/`: AI uchun qoidalar, 3 agent vazifasi, Ponytail va prompt engineering skill'lari (MIT), soxta adb, maslahatchi materiallari (`ai/advisor/`, `ai/PROMPT.md`). O'chirilsa ham dastur ishlaydi.
- Claude Code maslahatchi yozgan promptni bajarishdan oldin tekshiradi va kamchiliklarini aytadi.

## Qanday ishlab chiqildi
1. Recon: forumlardagi foydalanuvchi shikoyatlari o'rganildi (bootloop, qaytarib bo'lmaslik, "unauthorized", tushunarsiz xatolar).
2. 1-agent dasturni yozdi.
3. 2-agent 10 ta xatoni tuzatdi (timeout'lar, yangilanish .bat'idagi qavslar, tugmalar holati, eskirgan natijalar va boshqalar).
4. 3-agent oddiy foydalanuvchi sifatida 15 ta muammo topdi. 13 tasi tuzatildi: holat matni kesilishi, tugmalar sig'maslik, xatolar faqat logda ko'rinishi, progress yo'qligi, split APK va boshqalar.
5. Qayta sinovda yana 3 ta muammo topildi va tuzatildi.
6. Inno Setup o'rnatuvchisi, CHANGELOG va AI qoidalari qo'shildi.

## Ma'lum cheklovlar va sinalmaganlar
- Haqiqiy telefonda sinalmagan; hamma narsa soxta adb bilan sinalgan.
- Delta yangilanish, exe almashtirish, selftest va rollback Windows'da sinalmagan (Linux PyInstaller'da ishladi); haqiqiy delta 1.1.0 → keyingi versiyada ko'rinadi.
- Ushbu sessiyada teg push va release API bloklangan; release `workflow_dispatch` (tag) bilan chiqariladi.
- Windows'dagi ko'rinish (shriftlar), o'rnatuvchining o'rnatishi va o'chirishi sinalmagan.
- Yangilanish orqali o'zini almashtirish ikkinchi release chiqmaguncha sinalmaydi.
- Ilova nomlari ko'rsatilmaydi, faqat paket nomlari chiqadi (masalan, `com.facebook.katana`); buning uchun aapt kerak.
- Bir vaqtda faqat bitta qurilma bilan ishlaydi; Wi‑Fi ulanish va root amallari yo'q.
- Exe imzolanmagan, Windows SmartScreen ogohlantirishi mumkin.
- Claude sessiyasidan teg push qilish bloklangan; release API yoki qo'lda ishga tushirish orqali chiqariladi.
