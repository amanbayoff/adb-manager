# Xavfli amallar (tasdiq + log shart)

Dasturda quyidagilarni ishga tushirishdan oldin foydalanuvchidan aniq tasdiq so'ra va amalni logga yoz (`ai/RULES.md`). Muhim tizim ilovalarida ogohlantir.

| Amal | Oqibat | Qaytadimi |
|---|---|---|
| `pm uninstall PAKET` | ilova va ma'lumot o'chadi (`-k` ma'lumotni saqlaydi) | yo'q (ma'lumot) |
| `pm clear PAKET` | ilova ma'lumoti o'chadi | yo'q |
| `pm disable-user PAKET` | ilova o'chirib qo'yiladi (tizim ilovasi bo'lsa tizim buzilishi mumkin) | ha: `pm enable PAKET` |
| `pm revoke/grant` | ruxsat o'zgaradi | ha |
| `am force-stop` / `kill` | jarayon to'xtaydi | ha |
| `rm`, `adb shell rm -r` | fayl o'chadi | yo'q |
| `adb push` mavjud faylga | ustiga yozadi | yo'q |
| `adb logcat -c` | jurnal tozalanadi | yo'q |
| `adb reboot [bootloader|recovery]` | qayta yuklanadi | ha |
| `wm size/density`, `am display-*` | ekran sozlamasi o'zgaradi | ha: `reset` |
| `dumpsys battery set ...` | batareya ko'rsatkichi soxtalashadi | ha: `dumpsys battery reset` |
| `fastboot flash/erase/format/-w/wipe-super` | bo'lim/ma'lumot o'chadi | yo'q |
| `fastboot flashing unlock/lock` | qulf o'zgaradi, odatda ma'lumot o'chadi | qisman |
| `fastboot oem ...`, `snapshot-update cancel` | ishlab chiqaruvchiga xos; yuklanmay qolishi mumkin | noma'lum |

Qoidalar: buyruqni ro'yxat (list) ko'rinishida ber, `shell=True` ishlatma; paket nomi va yo'lni tekshirib (regex) ber; `fakeadb.py` haqiqiy xavfni ko'rsatmaydi, shuning uchun reviewer agent shu joylarni ko'rib chiqsin.
