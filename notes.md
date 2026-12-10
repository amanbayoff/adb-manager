### Tuzatildi
- "Процессы": ilova nomlari va ikonkalari "Приложения" bilan bir xil (helper'dan), paket alohida ustunda; Пользовательские / Системные guruhlari saqlandi.
### Tuzatildi (xavfsizlik)
- Telefondan kelgan paket nomlari tekshiriladi (`_pm`, `backup`): dushman telefon zaxira faylini kompyuterdagi boshqa papkaga yoza olmaydi; APK fayl nomida yo'l qismlari rad etiladi.
- Terminal "shell" rejimi endi xavfli buyruqlarda (`rm`, `pm clear`, `settings put`, fabrik reset...) tasdiq so'raydi; tekshiruv qo'shtirnoq ichidagi, `;`/`|` bilan ulangan so'zlarni, `wait-for-device shell ...`, `cmd`, `abb`, `restore`ni ham ushlaydi. Fastboot: `"flash"`, `erase:`, `--set-active=a`, `wipe-super`, `gsi` va boshqalar.
- Yangilash: zaxira yo'l (manifestsiz) faqat GitHub https manzilidan va shu repo release'idan yuklaydi; o'rnatuvchi (`adb-manager-setup.exe`) SHA-256 (`.sha256` fayli) bilan tekshiriladi, mos kelmasa ishga tushmaydi. Release'ga `adb-manager-setup.exe.sha256` qo'shiladi.
- `PKG_RE`/`ADDR_RE` oxirgi `\n` va `-` bilan boshlanishni rad etadi; `rm` himoyasi `/storage/self/primary`, `/data/media`, `/mnt/media_rw/...` ni ham to'sadi.
- Log 1 MB dan oshsa qayta boshlanadi, qatorlar bo'linmaydi; `adb pair` kodi logga yozilmaydi. Windows: joriy papkadan `adb`/`powershell` qidirilmaydi.
- CI: `platform-tools` versiyasi va hash'i qotirildi (r37.0.3); tag matni skriptga to'g'ridan-to'g'ri qo'yilmaydi.
