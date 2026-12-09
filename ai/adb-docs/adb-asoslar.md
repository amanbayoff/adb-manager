# ADB asoslari

Umumiy shakl: `adb [-d | -e | -s SERIAL] buyruq`. To'liq ro'yxat: `adb --help`.

## Arxitektura
Uchta qism: mijoz (kompyuterdagi `adb`), server (fon jarayoni, 5037-port, qurilmalarni boshqaradi) va qurilmadagi `adbd`. Birinchi `adb` buyrug'i serverni o'zi ishga tushiradi. Emulyator portlari: juft = konsol, toq = adb.

## Qurilmalarni ko'rish
- `adb devices -l` — ro'yxat. Holatlar: `device` (ulangan; tizim to'liq yuklanganini bildirmaydi), `offline` (javob bermaydi), `unauthorized` (telefonda RSA ruxsat berilmagan), `no device`. `-l` model/product/device ni qo'shadi.
- Bir nechta qurilma bo'lsa target majburiy: `-s SERIAL`, yoki `-d` (yagona USB qurilma), `-e` (yagona emulyator). Aks holda xato: `adb: more than one device/emulator`.
- `ANDROID_SERIAL` muhit o'zgaruvchisi serialni beradi; `-s` uni bekor qiladi.

## Wi-Fi orqali ulash
- Android 11+ : telefonda "Wireless debugging" → "Pair device with pairing code"; kompyuterda `adb pair IP:PORT` (kodni so'raydi), keyin `adb connect IP:PORT` (port juftlash portidan boshqa).
- Android 10 va undan eski (yoki 11+ da USB orqali): USB ulab `adb tcpip 5555`, USB'ni uzib `adb connect TELEFON_IP:5555`. Uzilsa `adb connect` ni qaytar.
- `adb disconnect [IP:PORT]`, `adb usb` (USB rejimiga qaytish).
- Muammo bo'lsa: kompyuter va telefon bir tarmoqda, `adb kill-server` + `adb start-server`, `adb mdns check` / `adb mdns services`; tarmoq mDNS'ni bloklashi mumkin.

## Ilova o'rnatish
`adb install [-r] [-t] [-d] [-g] [-i INSTALLER] [--user ID] yol.apk` (`-r` qayta o'rnatish, ma'lumot saqlanadi; `-t` test APK; `-d` versiyani pasaytirish; `-g` hamma ruxsatni berish). Bir nechta APK (split): `adb install-multiple`. Olib tashlash: `adb uninstall [-k] paket` (`-k` ma'lumotni saqlaydi).

## Fayllar
- `adb push LOKAL QURILMA` / `adb pull QURILMA [LOKAL]` — fayl yoki papka (ichkarisi bilan).
- Misol: `adb push myfile.txt /sdcard/myfile.txt`.
- Telefon yo'llari `/sdcard/...` yoki `/storage/emulated/0/...`.

## Port yo'naltirish
`adb forward tcp:6100 tcp:7100` (kompyuter 6100 → telefon 7100); `adb forward --list`, `adb forward --remove-all`. Teskari: `adb reverse`.

## Server
`adb kill-server` (to'xtatish; keyingi buyruq qayta ishga tushiradi), `adb start-server`.

## Boshqa tez-tez kerak bo'ladigan
- `adb reboot [bootloader|recovery|sideload]` — fastboot rejimiga o'tish: `adb reboot bootloader`.
- `adb wait-for-device`, `adb get-state`, `adb get-serialno`.
- `adb bugreport [yo'l]`, `adb logcat` (qarang `logcat.md`).
- `adb exec-out BUYRUQ` — xom (binar) chiqish, masalan `adb exec-out screencap -p > screen.png` (`shell` CRLF buzishi mumkin).

## Shell argumentlari (muhim)
Platform-tools 23+ da adb argumentlarni `ssh` kabi uzatadi: qo'shtirnoqni LOKAL shell yeydi. Qurilmaga bo'sh joyli qiymat uchun ikki marta o'rash kerak: `adb shell setprop key "'two words'"`. Python'da `subprocess.run([...])` ro'yxat ko'rinishida ber, `shell=True` ishlatma (injection xavfi).

## Cheklovlar / eslatmalar
- `adb devices` ba'zi ketma-ketliklarda ishlayotgan emulyatorni ko'rsatmay qolishi mumkin (server qayta ishga tushirilsa tuzaladi).
- `shortcut:` yuqoridagi `mdns` buyruqlari va `adb pair` faqat yangi platform-tools'da bor; versiyani `adb version` bilan tekshir.

Manba: https://developer.android.com/tools/adb
