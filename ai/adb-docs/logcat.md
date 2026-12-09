# logcat

Shakl: `adb logcat [opsiya] ... [filtr] ...` (`adb logcat` = `adb shell logcat`). Opsiyalar qurilma OT versiyasiga bog'liq: `adb logcat --help`. Ko'p opsiya faqat root'da ishlaydi.

## Filtr
Xabar: `PRIORITET/TAG(PID): matn`. Prioritetlar (pastdan yuqoriga): `V` Verbose, `D` Debug, `I` Info, `W` Warning, `E` Error, `F` Fatal, `S` Silent.
Filtr ifodasi: `tag:prioritet` (shu tag uchun minimal daraja). Misol: `adb logcat ActivityManager:I MyApp:D *:S` (`*:S` — qolganini o'chiradi, ya'ni oq ro'yxat). Hammasi W+: `adb logcat *:W`. `*` ni ba'zi shellar yeydi — qo'shtirnoq ichiga ol. `ANDROID_LOG_TAGS` o'zgaruvchisi kompyuterdagi logcat uchun standart filtr (shell ichida ishlamaydi).

## Format (`-v`)
`brief`, `long`, `process`, `raw`, `tag`, `thread`, `threadtime` (standart: sana, vaqt, prioritet, tag, PID, TID), `time`, `epoch`, `monotonic`, `uid`, `usec`, `UTC`, `year`, `zone`. Modifikatorlar `-v threadtime -v year` kabi qo'shiladi (asl sahifada "Format modifiers").

## Buferlar (`-b`)
`main`, `system`, `radio`, `events`, `crash`, `all`, `default` (`-b main,system,crash`). Ro'yxat: `adb logcat -g` (hajm), tozalash: `adb logcat -c` (qaytarilmaydi).

## Ko'p ishlatiladigan
- `-d` joriy jurnalni chiqarib tugatadi (bloklamaydi) — dasturdan chaqirishda shu kerak, aks holda cheksiz oqim.
- `-t N` oxirgi N qator; `-f FAYL` faylga (qurilmada); `-e REGEX`/`--regex` qidiruv (versiyaga bog'liq).
- `--pid=PID` (yangi Android'larda), `--uid`.

Manba: https://developer.android.com/tools/logcat
