# dumpsys

Sintaksis: `adb shell dumpsys [-t TIMEOUT] [--help | -l | --skip XIZMATLAR | XIZMAT [argumentlar] | -c | -h]`.
- Argumentsiz — hamma xizmat (juda katta). `-l` — xizmatlar ro'yxati. `-t` soniya (standart 10). `--skip a,b` — o'tkazib yuborish. `-c` — mashina o'qiydigan chiqish (ba'zi xizmatlarda). `XIZMAT -h` — shu xizmatning yordami.

## Foydali xizmatlar
| Maqsad | Buyruq |
|---|---|
| Batareya (daraja, harorat, quvvatlash holati) | `dumpsys battery` |
| Batareya statistikasi (UID bo'yicha) | `dumpsys batterystats [--charged PAKET]` (`-h` yordam) |
| Xotira bir lahzada | `dumpsys meminfo [PAKET]` |
| Xotira vaqt bo'yicha | `dumpsys procstats [--hours N]` |
| UI unumdorligi | `dumpsys gfxinfo PAKET [framestats]` |
| Tarmoq statistikasi | `dumpsys netstats detail` |
| Input qurilmalari/hodisalari | `dumpsys input` |
| Ilovalar/paketlar | `dumpsys package PAKET` |
| Faol oyna/activity | `dumpsys window`, `dumpsys activity` |

## Eslatmalar
- Chiqish formati Android versiyasi va ishlab chiqaruvchiga qarab farq qiladi; tahlil qilganda (parse) maydon yo'qligiga chidamli bo'l.
- `battery` bo'limi qiymatlari: `level`, `status`, `health`, `plugged`, `temperature` (o'ndan bir °C), `voltage` (mV) — asl sahifada tavsiflanmagan, umumiy bilim; haqiqiy qurilmada tekshir.
- Katta chiqish uchun timeout oshir (`-t`).
- Vaqtinchalik holat (battery) sinab ko'rish: `dumpsys battery set level 50`, `dumpsys battery reset` — o'zgartiradi, qaytarishni unutma.

Manba: https://developer.android.com/tools/dumpsys ; bmgr (zaxira nusxa) — https://developer.android.com/tools/bmgr (`adb shell bmgr`, argumentsiz yordam chiqadi).
