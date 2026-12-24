# ADB Manager

Windows uchun Android ADB dasturi (Python, Tkinter). Foydalanuvchi tilida javob ber.

## Tuzilishi
- `app.py` (oyna), `ui_*.py` (bo'limlar), `common.py` (konstantalar)
- `adbcore.py`, `tools.py` (adb mantiqi), `i18n.py` (ru/uz matnlar), `updater.py`
- `android-helper/` (Java), `tests/`

## Test
`xvfb-run -a python -m pytest -q` (tkinter, segno, tkinterdnd2 kerak)

## Ish tartibi
- «Boshla» demaguncha boshlama: avval maslahat va reja.
- Savollar variantli bo'lsin, tavsiya qilinganida (Recommended).
- Token tejash: qisqa javob, faqat kerakli fayllar, keraksiz subagent va qidiruv yo'q.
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
