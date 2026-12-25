# ADB Manager

Windows uchun Android ADB dasturi (Python, PySide6). Foydalanuvchi tilida javob ber.

## Kod xaritasi
- Kirish: `main_qt.py`; oyna, menyu, fon ishlar: `qtui/window.py`; vidjetlar: `qtui/widgets.py`; ranglar: `qtui/theme.py`
- Sahifalar: `qtui/` (`overview`, `devices`, `apps` + `appwindows` + `procs`, `files`, `mirror`, `transfer`, `toolspage` + `console` + `scenarios`, `diag` + `chart`, `journal`, `settings`, `updates`)
- Telefon amallari menyusi: `qtui/phone.py`; ilova alohida oynada: `qtui/appwin.py`, ish stoli yorlig'i: `shortcut.py`
- Mantiq: `tools.py` (diagnostika, DNS, ruxsatlar, tarix, QR), `debloat.py`, `phonedata.py` (kontakt/SMS), `transfer.py`, `scenario.py`
- adb, ikonka, batareya, rasm, versiya: `adbcore.py`
- Matnlar (ru/uz): `i18n.py`; konstantalar: `common.py`; yangilanish: `updater.py`; scrcpy/adb yangilash: `components.py`, oynasi `qtui/parts.py`
- Telefon kamera/mikrofon sifatida: `camera.py`, sahifa `qtui/camera.py`, Windows qismi `native/` (C++), sinov `tests/camera_check.py`
- Telefondagi yordamchi kod: `android-helper/`

## Test
- Bosqichda faqat tegishli fayl: `python -m pytest -q tests/test_X.py`
- Commit va release oldidan hammasi: `python -m pytest -q`
- Emulyatorda: `.github/workflows/device.yml` (`tests/device/check.py`), push'da o'zi ishlaydi.
- Chiqishdan faqat oxirgi qatorlarni o'qi (`| tail -5`).

## Token tejash
- Qisqa javob. Avval qidir, faylning faqat kerakli qatorlarini o'qi, qayta o'qima.
- Subagent va veb-qidiruv faqat so'ralsa yoki zarur bo'lsa.
- Katta ishdan oldin 3 qatorlik reja ber va ruxsat kut.

## Ish tartibi
- «Boshla» demaguncha boshlama: avval maslahat va reja.
- Noaniq yoki yangi ishda variantli savol ber va to'liq tushunmaguncha so'ra; tavsiya qilingan variantda (Recommended) yozuvi bo'lsin. Aniq oddiy buyruqda ortiqcha so'rama.
- Har bosqich: test, commit, push, `PROGRESS.md`ni yangilash.
- Har ishdan keyin 3 qator: Qilindi / Holat (masalan 2/5) / Keyingi qadam. Uzoq ishda jarayonni ham ayt.
- O'chirish, pul, parol, akkaunt sozlamalari: avval ruxsat so'ra.
- `main`ga qo'shish faqat so'ralganda.

## Release
«Relizga chiqar» deyilsa ham, darhol chiqarma:
1. Hamma narsani test qil: barcha testlar, CI (Windows build), o'zgargan funksiyalar (iloji bo'lsa emulyatorda).
2. Hisobot ber: nima tekshirildi, nima topildi, qaysi xatolar tuzatildi, nima tekshirilmadi (haqiqiy telefon, Windows).
3. Ishlamaydigan narsa relizga kirmasin: tuzat yoki nima qilishni so'ra.
4. Release uchun alohida ruxsat so'ra. Ruxsatdan keyingina chiqar.
5. Chiqqach, yangilanish (update) yuklanishini tekshir.

Versiya: `adbcore.VERSION`, `updater.WHATS_NEW`, `CHANGELOG.md` bir xil bo'lsin.

## Yangi sessiya
`PROGRESS.md`ni o'qi, qolgan ishni ayt va ruxsat kut.
