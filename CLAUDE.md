# Loyiha qoidalari (avval shuni o'qi)

Ishni boshlashdan oldin `CHANGELOG.md`ni ham o'qi.

## Muloqot
- Foydalanuvchi yozgan tilda javob ber (o'zbek, qozoq yoki rus). Javob qisqa bo'lsin: avval javob, ortiqcha kirish va xulosasiz.
- Katta ishdan oldin qisqa reja ber va ruxsat kut.
- Ma'lumot yetishmasa, bitta qisqa savol ber, taxmin qilma.
- Sinalmagan narsani ochiq ayt, hech narsani o'ylab topma.
- Biror narsa ikki marta xato bersa, to'xta va foydalanuvchiga ayt.

## Kod
- Ponytail rejimi: eng kam va sodda, lekin to'liq ishlaydigan kod. Ortiqcha fayl, kutubxona va uzun izoh yo'q.
- Python + tkinter, faqat standart kutubxona. Interfeys rus tilida, README o'zbekcha.
- Clean-room: boshqa dasturning kodi, nomi, ikonkasi va matni olinmaydi.
- Har bir tuzatilgan xato uchun test yoz.
- Xavfli amaldan oldin tasdiq so'ra, muhim tizim ilovalarida ogohlantir, amallarni logga yoz.

## Ish tartibi (3 agent)
1. Quruvchi yozadi.
2. Tekshiruvchi xatolarni topadi, test qiladi va tuzatadi.
3. Oddiy foydalanuvchi sinab ko'radi, topgan muammolarini tekshiruvchiga qaytaradi.
- Hammasi tuzatilgach, release qilishdan oldin foydalanuvchidan ruxsat so'ra.

## Changelog
- Har bir o'zgarishni `CHANGELOG.md`dagi `## [Chiqmagan]` bo'limiga o'zbekcha yoz (Qo'shildi / O'zgardi / Tuzatildi).
- Release paytida bu bo'limni o'zing `## [X.Y.Z] - YYYY-MM-DD` deb nomla va tepasiga yangi bo'sh `## [Chiqmagan]` qo'sh.
- GitHub Release matni shu bo'limdan avtomatik olinadi. Bo'lim bo'lmasa, build to'xtaydi.

## Git va release
- Ish branch'da qilinadi, keyin PR va merge.
- Release `vX.Y.Z` teg bilan chiqadi. Teg `adbcore.VERSION` bilan bir xil bo'lishi shart, aks holda yangilanish funksiyasi ishlamaydi.
- GitHub Actions `windows-latest`da testlarni o'tkazadi, `.exe`, Inno Setup o'rnatuvchisi (`adb-manager-setup.exe`, `installer.iss`) va zip'ni yig'ib, Releases'ga joylaydi. Har bir release'da o'rnatuvchi bo'lishi shart.
- Build xato bersa, tuzat. Ikki marta tuzalmasa, to'xta va foydalanuvchiga ayt.
