# fastboot

Fastboot — bootloader bilan USB (yoki TCP/UDP) orqali gaplashuvchi protokol/vosita. ADB'dan farqi: telefon bootloader (yoki fastbootd) rejimida bo'ladi, Android ishlamaydi; protokol sinxron, host boshqaradi. Kirish: `adb reboot bootloader` yoki tugmalar kombinatsiyasi. `adb devices` bu rejimda qurilmani ko'rmaydi — `fastboot devices` kerak.

Shakl: `fastboot [OPSIYA...] BUYRUQ...` (manba: `fastboot --help`, AOSP).

## Asosiy
- `devices [-l]` — bootloaderdagi qurilmalar.
- `getvar NOM` (masalan `getvar product`, `getvar all`, `getvar current-slot`, `getvar unlocked`, `getvar is-userspace`) — o'zgaruvchi; noma'lum bo'lsa `FAIL`.
- `reboot [bootloader]` (yangi versiyalarda `reboot recovery|fastboot` ham bor — tekshirilmagan).

## Flash (XAVFLI)
- `flash PARTITION [FAYL]` — bo'limga yozish (FAYL yo'q bo'lsa `$ANDROID_PRODUCT_OUT`'dan).
- `flash vendor_boot:RAMDISK [FAYL]` (+ `--dtb DTB`), `flash:raw PARTITION KERNEL [RAMDISK [SECOND]]`.
- `flashall`, `update ZIP` — hamma bo'limlar; A/B da yozilgan slot faol bo'ladi.
- `boot KERNEL [RAMDISK [SECOND]]` — RAMdan yuklash, flash qilmaydi.
- `fetch PARTITION OUT_FILE` — bo'limni qurilmadan olish.

## Qulf (XAVFLI)
`flashing lock|unlock`, `flashing lock_critical|unlock_critical`, `flashing get_unlock_ability` (1 = mumkin, 0 = yo'q). Unlock odatda butun ma'lumotni o'chiradi va kafolat/DRM'ga ta'sir qilishi mumkin (ishlab chiqaruvchiga bog'liq).

## Kengaytirilgan (XAVFLI)
`erase PARTITION`, `format[:FS_TYPE[:SIZE]] PARTITION`, `set_active SLOT`, `oem [BUYRUQ...]` (ishlab chiqaruvchiga xos), `gsi wipe|disable|status` (faqat fastbootd), `wipe-super [SUPER_EMPTY]`, `create-logical-partition NOM HAJM`, `delete-logical-partition NOM`, `resize-logical-partition NOM HAJM`, `snapshot-update cancel|merge` (`cancel` qurilmani yuklanmaydigan qilishi mumkin).
Boot image bayroqlari: `--cmdline`, `--base`, `--kernel-offset`, `--ramdisk-offset`, `--tags-offset`, `--dtb-offset`, `--page-size`, `--header-version`, `--os-version`, `--os-patch-level`.

## Global opsiyalar
`-w` (userdata'ni o'chiradi!), `-s SERIAL` yoki `-s tcp|udp:HOST[:PORT]`, `-S SIZE[K|M|G]` (sparse), `--force`, `--slot SLOT|all|other`, `--set-active[=SLOT]`, `--skip-secondary`, `--skip-reboot`, `--disable-verity`, `--disable-verification` (vbmeta), `--disable-super-optimization`, `--exclude-dynamic-partitions`, `--disable-fastboot-info`, `--fs-options=...`, `--unbuffered`, `-v/--verbose`, `--version`, `-h/--help`.

## Protokol (qisqa; dastur yozilsa kerak bo'ladi)
Host ASCII buyruq yuboradi (≤4096 bayt); javob ≤256 bayt, birinchi 4 belgi: `OKAY` (muvaffaqiyat), `FAIL` (xato, matn bilan), `DATA` (ma'lumot bosqichi, `DATA%08x` hajm), `INFO` (`(bootloader) matn`, davom etadi), `TEXT` (xom matn). Buyruqlar: `getvar:`, `download:%08x`, `flash:`, `erase:`, `boot`, `continue`, `reboot`, `reboot-bootloader`, `powerdown`, `upload`. Kichik harf bilan boshlanuvchi buyruqlar spetsifikatsiyaga ajratilgan; OEM buyruqlar kichik harf bilan boshlanmaydi.

## Loyiha uchun eslatma
- Fastboot qurilmalar ADB ro'yxatida ko'rinmaydi: alohida `fastboot devices` kerak; `fastboot.exe` platform-tools bilan keladi.
- Qaytarib bo'lmaydigan amallar (`flash`, `erase`, `format`, `flashing`, `-w`, `oem`) faqat aniq tasdiq + logdan keyin; `xavfli-amallar.md`.
- `fastboot` chiqishi ko'pincha stderr'ga yoziladi (`getvar` natijasi ham) — ikkala oqimni o'qi.

Manba: https://github.com/aosp-mirror/platform_system_core/tree/main/fastboot (README.md, fastboot.cpp). Versiya yangilanganda opsiyalar o'zgaradi: haqiqiy `fastboot --help` bilan solishtir.
