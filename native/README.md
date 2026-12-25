# Windows qismi: virtual kamera va mikrofon

- `vcam.cpp` → `vcam.dll`: Media Foundation virtual kamera manbasi. Uni Windows'ning kamera xizmati (Frame Server) yuklaydi. Kadrni `adbm-cam.exe`dan nomli kanal (`\\.\pipe\adbm-camera`) orqali so'raydi.
- `host.cpp` → `adbm-cam.exe`: H.264 ni ochadi, tasvirni buradi va sig'diradi, ovozni VB-CABLE'ga («CABLE Input») beradi, kamerani yaratadi (`MFCreateVirtualCamera`, Session), drayverlarni o'rnatadi va o'chiradi.
- `build.cmd x64|arm64` → `out\<arch>\`: Visual Studio C++ va Windows 11 SDK. Dasturga faqat x64 qo'shiladi, arm64 CI'dagi Windows 11 da sinash uchun.
- Sinov: `tests/camera_check.py` (`.github/workflows/camera.yml`, haqiqiy Windows'da).

## Talablar
- Kamera: Windows 11 (build 22000+). Nomi: «ADB Manager (Windows Virtual Camera)», qavsdagi qismni Windows o'zi qo'shadi.
- `vcam.dll` `Program Files\ADB Manager Camera` da va HKLM'da ro'yxatdan o'tadi: xizmat foydalanuvchi papkasini o'qiy olmaydi. Shuning uchun administrator ruxsati kerak. DLL imzosiz ham yuklanadi (CI'da tekshirilgan).
- `vcam.cpp` o'zgarsa, `common.h` dagi `CAM_VERSION` oshirilsin: dastur qayta o'rnatishni taklif qiladi.

## Buyruqlar
`run`, `state`, `setup --camera DLL [--mic PAPKA]`, `remove --camera --mic`; sinov uchun: `devices`, `probe`, `listen`.
Chiqish kodi: 0 tayyor, 3010 qayta yoqish kerak, 1223 foydalanuvchi rad etdi, 10 kamera, 11 VB-CABLE xatosi.
VB-CABLE faqat uni ADB Manager o'rnatgan bo'lsa o'chiriladi (`HKLM\SOFTWARE\ADB Manager Camera`, `mic`).

## Paketlar (stdin, stdout, telefon oqimi)
Bosh qism 16 bayt, big-endian: tur (1), bayroq (1), burilish gradusi (2), hajm (4), vaqt mks (8).

| Tur | Kim | Ma'nosi |
|---|---|---|
| 1 | telefon | video boshlandi: eni, bo'yi (2+2) |
| 2 | telefon | H.264 kadr; bayroq 1: kalit kadr |
| 3 | telefon | ovoz: 48 kHz, 16 bit, mono |
| 4 | telefon | holat, JSON (kompyuterda Python o'qiydi) |
| 5 | telefon | aloqa bor |
| 10 | dastur | bayroq 1: ko'zgu, 2: jonli ko'rinish; matn: to'xtatilgan rasm yozuvi |
| 11 | dastur | oqim tugadi |
| 20 | exe | xabar: `camera=ok NOM`, `mic=none` ... |
| 21 | exe | jonli ko'rinish, RGB, eni va bo'yi burilish hamda vaqt o'rnida |
