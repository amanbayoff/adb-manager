# O'zgarishlar tarixi

Har bir yangi versiya shu yerga yoziladi. Release matni shu fayldan avtomatik olinadi.

## [2.3.0] - 2026-12-25
### Qo'shildi
- ADB Helper (telefonda) «Ilovalar» bo'limi: ikonkali ro'yxat, qidiruv, hajm va oxirgi ochilgan vaqt, 1/3/6 oydan beri ochilmaganlar, tizim ilovalari (muhimlari ogohlantirish bilan), kamera, mikrofon, joylashuv va SMS ruxsatini olganlar. Ilova bosilsa, Android sozlamasi ochiladi. Telefonda faqat belgilanadi, o'chirish yoki muzlatish kompyuterda tasdiqlanadi.
- «Приложения» (kompyuterda): hajm, kesh, o'rnatilgan va yangilangan sana, manba, oxirgi ochilgan vaqt va saralash. Telefonda ilova o'rnatilsa yoki o'chirilsa, ro'yxat o'zi yangilanadi. Telefonda belgilangan ilovalar bitta tugma bilan ko'rsatiladi.
- «Разрешения»: bitta turdagi ruxsatni ko'p ilovadan birdan olish. Tizim ilovalari o'zi belgilanmaydi. Qaytarish: «Журнал» → «История действий».
- «Камера»: birinchi to'g'ri koddan keyin telefon kompyuterni eslab qoladi (telefonda «Unutish» mumkin). Yaqinlashtirish, yorug'lik va fokusni qotirish ikki tomonda, telefon bildirishnomasida kamera va mikrofon tugmalari, tezkor sozlamalar tugmasi, holatda kompyuter nomi va vaqt.
### O'zgardi
- ADB Helper yangi ko'rinishda: ikki bo'lim, yorug' va qorong'i mavzu.
- Ishlatilmayotgan ilovalar haqiqiy oxirgi ochilgan vaqt bo'yicha topiladi (telefon buni aytmasa, avvalgidek Android bahosi bo'yicha).
- Ilova ikonkalari tiniqroq.
- ADB Helper endi doimiy kalit bilan imzolanadi: 2.3.0 da eskisi oxirgi marta o'chirilib o'rnatiladi, keyin o'rniga yangilanadi. Hajm va vaqt uchun «Foydalanish ma'lumotlari» ruxsatini dastur bir marta so'raydi.

## [2.2.0] - 2026-12-25
### Qo'shildi
- «Камера» bo'limi: telefon Windows 11 da veb-kamera va mikrofon bo'ladi (Android 12+). Zoom, Teams, Telegram yoki brauzerda «ADB Manager (Windows Virtual Camera)» kamerasi va «CABLE Output» mikrofoni tanlanadi. Kamera ADB Manager ochiq paytda ko'rinadi.
- Ulanish: USB, QR yoki Wi‑Fi (telefondagi IP va kod bilan). Wi‑Fi'da video shifrlanmaydi, faqat o'z tarmog'ingizda ishlating.
- Old/orqa kamera, 720p/1080p, tasvir, mikrofon, ko'zgu va chiroq uzatish paytida ham kompyuterdan, ham telefondagi ADB Helper oynasidan boshqariladi. Telefon ekrani o'chsa ham uzatish davom etadi.
- Windows komponentlari bitta tugma bilan o'rnatiladi va o'chiriladi (administrator ruxsati kerak). Mikrofon ixtiyoriy, undan keyin kompyuterni qayta yoqish kerak.
- Mikrofon uchun VB-Audio kompaniyasining VB-CABLE drayveri qo'shilgan. VB-CABLE is a donationware, all participations are welcome: www.vb-cable.com. Tashkilotlar uni xodimlariga tarqatsa, litsenziya sotib olishi kerak.
### O'zgardi
- ADB Helper (telefondagi yordamchi) 4-versiya: kamera birinchi marta yoqilganda eskisi o'rniga o'rnatiladi, dastur buni oldindan aytadi.
- ADB Manager o'chirilganda kamera va u o'rnatgan VB-CABLE ham o'chadi.

## [2.1.0] - 2026-12-25
### Qo'shildi
- «Настройки → Компоненты»: scrcpy, adb va keraksiz ilovalar ro'yxatini dasturning o'zidan yangilash. Yondan chiqadigan oynada sizdagi va yangi versiya ko'rinadi, keraklisi belgilanadi va bitta tugma bilan yangilanadi. Fayllar faqat rasmiy saytlardan olinadi, nazorat summasi tekshiriladi, yangisi ishga tushmasa eskisi qoladi. Haftada bir marta yangi versiya bor-yo'qligi tekshiriladi (o'rnatish faqat tugma bilan).
- «Трансляция экрана → Клавиатура для всех языков»: kompyuter klaviaturasidan rus, qozoq, o'zbek tillarida yozish (telefonda tillar bir marta sozlanadi).
- Xiaomi, Oppo va shunga o'xshash telefonlar sichqoncha va klaviaturani bloklasa, dastur buni aniqlaydi va qaysi sozlamani yoqishni ko'rsatadi.
- Wi‑Fi orqali avval ulangan telefon porti o'zgargan bo'lsa ham o'zi topilib ulanadi («Настройки»da o'chirsa bo'ladi).
- Telefon ilovasi uchun ish stoli yorlig'i, ilovaning o'z ikonkasi bilan («Приложения» → «Ярлык на рабочем столе»).
### Tuzatildi
- Android 17: tizim ilovasini o'chirish root'siz taqiqlangan. Endi bunday ilova muzlatiladi va bu tushuntiriladi, tarixdan qaytarsa bo'ladi.
- O'rnatuvchi fonda ishlab turgan adb'ni o'zi to'xtatadi, avval u faylni almashtirishga xalaqit berishi mumkin edi.

## [2.0.0] - 2026-12-25
### Qo'shildi
- Butunlay yangi oyna: Windows 11 (Fluent) uslubi, yorug' va qorong'i mavzu, istalgan o'lchamda buzilmaydi. Ichki texnologiya Tkinter o'rniga PySide6 (Qt), shuning uchun dastur hajmi kattaroq (exe 15 MB o'rniga taxminan 38 MB).
- «Действия с телефоном» menyusi («Перезагрузка» o'rniga): ekranni yoqish va o'chirish, qayta yuklash (oddiy, Recovery, Bootloader, Fastbootd), telefonni o'chirish.
- «Перенос телефона»: eski telefondan yangisiga ilovalar, rasm va videolar, hujjatlar, musiqa va kontaktlar. Mavjud fayllar ustiga yozilmaydi, uzilib qolsa qolgan joyidan davom etadi. WhatsApp yozishmalari, parollar va akkauntlar ko'chmaydi (root'siz Android ruxsat bermaydi).
- Kontakt, SMS va qo'ng'iroqlarni kompyuterga saqlash: `contacts.vcf`, o'qish uchun `messages.html`, qaytarish uchun `sms.xml` va `calls.xml` (SMS Backup & Restore formati). Kontaktlarni fayldan qaytarish.
- «Лишние приложения»: ilova nima qilishi, olib tashlasa bo'lish-bo'lmasligi va xavf darajasi; barcha xavfsizlarini bitta tugma bilan belgilash; tarixdan qaytarish. Ro'yxat Universal Android Debloater loyihasidan internet orqali olinadi.
- Telefon ilovasini kompyuterda alohida oynada ochish (Android 10+).
- Ssenariylar: bir necha qadamni ketma-ket, bitta yoki birdaniga bir nechta telefonda bajarish. Bir nechta telefonga APK o'rnatish, skrinshot, kesh tozalash, qayta yuklash.
- «Диагностика → Монитор»: jonli grafiklar (protsessor, xotira, harorat, soniyadagi kadrlar).
### O'zgardi
- Sozlamalar 1.x versiyadan o'zi o'tadi.
- Paketga Qt litsenziyalari qo'shildi (`qt\` papkasi).

## [1.10.0] - 2026-12-24
### Qo'shildi
- "Сброс до заводских настроек" oynasi bosqichli bo'ldi (FRP himoyasi): 1-qadam — Google akkauntlari avto-aniqlanadi; bo'lsa, FRP ogohlantirishi va "akkaunt sozlamalarini ochish" + "qayta tekshirish". Akkaunt qolguncha reset bosqichi bloklanadi. 2-qadam — akkaunt 0 bo'lgachgina so'z-tasdiq va reset ekranini ochish ishlaydi. Shu tartibda reset'dan keyin FRP bloki chiqmaydi. (Root yo'q — avto-bosish yo'q, dastur faqat kerakli ekranlarni ochadi.)
- "Трансляция экрана" sahifasida "Настройки трансляции" tugmasi (panelда ochiladi): maksimal o'lcham, kadr/s, bitreyt, ekranni o'chirish, uxlamaslik, teginishlarni ko'rsatish. Sozlamalar saqlanadi va scrcpy keyingi ishga tushganда qo'llanadi (scrcpy 1.x/2.x bitreyt bayrog'i avtomatik tanlanadi).
- "Приложения" → "Ещё ▾" → "Неиспользуемые приложения": Android ancha ochmagan ilovalarni (App Standby savatlari — rare/restricted/never) bitta skan bilan topadi va belgilab o'chirish imkonini beradi. Android 9+ da ishlaydi.
- "Устройства" sahifasida "Перейти на Wi‑Fi" tugmasi: USB-telefonni bir bosishda simsizga o'tkazadi — IP avtomatik o'qiladi, TCP/IP yoqiladi (`tcpip 5555`) va Wi‑Fi orqali ulanadi, so'ng kabelni uzsa bo'ladi.

### O'zgardi
- Barcha qo'shimcha oynalar (batareya tafsiloti, xotira, ruxsatlar, tarix, QR, hisobotlar, "Muzlatish ustasi", presetlar va h.k.) endi alohida oyna emas — o'ngdan chiqadigan yagona panelda (drawer) ochiladi, kontent siqilmaydi. Bir vaqtda bitta panel; ✕ yoki Escape bilan yopiladi.
- "Процессы" ro'yxatida ikki qizil tugma ("Остановить"/"Удалить") o'rniga "Действия ▾" menyusi (tanlangan jarayon turiga qarab yonadi: native/kritik jarayonlar uchun o'chadi) + o'ng-tugma menyu.
- "Приложения" sahifasi soddalashtirildi: avvalgi ~14 tugma o'rniga "Действия ▾" (tanlangan ilova holatiga qarab faqat mos amallar yonadi), "Ещё ▾" (Мастер отключения, Подозрительные, presetlar, ruxsatlar, papkadan o'rnatish, yangilash) va "Установить APK". Amallar avvalgidek o'ng-tugma menyusida ham bor.
- Tema sayqallandi: light rejim neytralroq, dark rejim chuqurroq va zamonaviyroq (GitHub-dark uslubi), standart accent `#2f6bff` (chuqurroq ko'k), status ranglari kontrastliroq, burchak radiusi biroz kattaroq (Win11 hissi). Mavjud maxsus dizayn (dumaloq kartalar, accent tizimi, DWM title bar) saqlandi.
- "Barcha keshlarni tozalash" endi faqat ilova keshlarini (`pm trim-caches`) emas, tashqi ilova keshlarini (`/sdcard/Android/data/*/cache`), eskizlarni va vaqtinchalik fayllarni ham tozalaydi; log buferlari ham bo'shatiladi. Faqat kesh/vaqtinchalik fayllar — ilova ma'lumoti, akkauntlar va sozlamalar tegilmaydi. Root talab qilmaydi; Android 11+ da tashqi keshga ruxsat bo'lmasa, o'sha qadam o'tkazib yuboriladi.
### Tozalandi
- Ishlatilmayotgan kod olib tashlandi: `tools.py`da `dns_get`/`bg_restricted`, `adbcore.py`da `adb_command`.

## [1.9.0] - 2026-12-24
### Tuzatildi
- Ilova ikonkalari: yordamchi kod telefonga o'rnatilmasdan va oyna ochilmasdan (`app_process`) ishlaydi, shuning uchun ekran qulfi va fon muzlatilishi xalaqit bermaydi. Ishlamasa, eski usul (yordamchi ilova) qo'llanadi. "Обновить данные" ikonkalarni endi haqiqatan qayta so'raydi; dastur keshi tozalangach ham qaytadi.
- Telefon rasmi: model rasmi topilmasa, ramka ichida telefonning hozirgi ekrani (bosilsa yangilanadi). "Topilmadi" belgisi bir haftadan keyin eskiradi.
- Batareya sikli: Samsung `mSavedBatteryUsage` va Android 14 health xizmatidan ham o'qiladi; "Подробнее" oynasida xom ma'lumotni saqlash tugmasi.
### Qo'shildi
- "Диагностика" bo'limi: telefon tekshiruvi (bootloader, root, Knox, Google akkaunt, batareya, yamoq), tarmoq, sensorlar, ekran testi, hisobot, jonli monitor, tezlashtirish (animatsiya, DPI).
- Xotira tahlili; rasm va videolarni kompyuterga (faqat yangilari); Private DNS orqali reklamani bloklash; telefonga matn/havola.
- Ilova ruxsatlari, fon cheklovi, amallar tarixi (qaytarish), to'liq o'chirishdan oldin APK nusxasi, XAPK/APKS/APKM, papkadan va sudrab-tashlab o'rnatish, QR bilan Wi‑Fi, birinchi ulanish yo'riqnomasi, diagnostika fayli.
### O'zgardi
- Ilovalar ro'yxati tezroq (4 ta so'rov bir vaqtda), ikonkalar 48 px. Kod bo'laklarga ajratildi. Yordamchi APK endi exe ichida.
- Haqiqiy telefonda sinalmagan; ikonka, ruxsat, DNS, DPI va boshqa adb buyruqlarining bir qismi Android 14 emulyatorida tekshirildi.

## [1.8.2] - 2026-12-10
### Tuzatildi
- "Приложения": ikonkalar va nomlar goh chiqib, goh chiqmasdi. Sabab: yordamchi ilova oynasini darhol yopardi, ish fonda qolardi va Android (14 da standart) fondagi jarayonni muzlatardi; uzoq ro'yxatda `index.json` yozilmay qolardi. Endi yordamchi ko'rinmas, bosilmaydigan oyna bilan ish tugaguncha ochiq turadi (versiya 2).
- Telefondagi eski yordamchi yangilanadi: natijada versiya bo'lmasa yoki ishga tushish xato bersa, APK ustidan qayta o'rnatiladi.
- Har ishga tushishdan oldin `am force-stop`: oldingi tugallanmagan ish fayllarni aralashtirmaydi; kutish 60 dan 120 s ga.
- Oxirgi muvaffaqiyatli natija kompyuterda saqlanadi: dastur ochilganda ikonkalar darhol chiqadi, yordamchi xato bersa ham yo'qolmaydi (yangisi vaqtinchalik papkaga olinadi, faqat to'g'ri bo'lsa almashtiriladi).
- O'qib bo'lmagan ikonka "yo'q" deb eslab qolinmaydi (kesh tozalangandan keyin ikonkalar qaytmasdi).

## [1.8.1] - 2026-12-10
### Tuzatildi
- "Процессы": ilova nomlari va ikonkalari "Приложения" bilan bir xil (helper'dan), paket alohida ustunda; Пользовательские / Системные guruhlari saqlandi.
### Tuzatildi (xavfsizlik)
- Telefondan kelgan paket nomlari tekshiriladi (`_pm`, `backup`): dushman telefon zaxira faylini kompyuterdagi boshqa papkaga yoza olmaydi; APK fayl nomida yo'l qismlari rad etiladi.
- Terminal "shell" rejimi endi xavfli buyruqlarda (`rm`, `pm clear`, `settings put`, fabrik reset...) tasdiq so'raydi; tekshiruv qo'shtirnoq ichidagi, `;`/`|` bilan ulangan so'zlarni, `wait-for-device shell ...`, `cmd`, `abb`, `restore`ni ham ushlaydi. Fastboot: `"flash"`, `erase:`, `--set-active=a`, `wipe-super`, `gsi` va boshqalar.
- Yangilash: zaxira yo'l (manifestsiz) faqat GitHub https manzilidan va shu repo release'idan yuklaydi; o'rnatuvchi (`adb-manager-setup.exe`) SHA-256 (`.sha256` fayli) bilan tekshiriladi, mos kelmasa ishga tushmaydi. Release'ga `adb-manager-setup.exe.sha256` qo'shiladi.
- `PKG_RE`/`ADDR_RE` oxirgi `\n` va `-` bilan boshlanishni rad etadi; `rm` himoyasi `/storage/self/primary`, `/data/media`, `/mnt/media_rw/...` ni ham to'sadi.
- Log 1 MB dan oshsa qayta boshlanadi, qatorlar bo'linmaydi; `adb pair` kodi logga yozilmaydi. Windows: joriy papkadan `adb`/`powershell` qidirilmaydi.
- CI: `platform-tools` versiyasi va hash'i qotirildi (r37.0.3); tag matni skriptga to'g'ridan-to'g'ri qo'yilmaydi.

## [1.8.0] - 2026-12-10
### Qo'shildi
- "Приложения": **Подозрительные** — oddiy ilovalar ichidan gumonlilarini sabablari bilan ko'rsatadi: do'kondan o'rnatilmagan (`pm list packages -3 -i`), maxsus imkoniyatlar xizmati yoqilgan, bildirishnomalarni o'qiydi, g'alati paket nomi. Faqat maslahat; hech narsa o'zi o'chmaydi, belgilanganlar tasdiqdan keyin to'liq o'chadi. Tugma pastki qatorda va "Мастер отключения" ichida. `installer=` formati haqiqiy telefonda sinalmagan.
- "Процессы": **Удалить** tugmasi — tanlangan jarayon ilovasini ilovalar ro'yxatidagi qoidalar bilan o'chiradi.
### O'zgardi
- **To'liq o'chirish**: oddiy ilova `pm uninstall <pkg>` bilan ma'lumoti bilan o'chadi (user 0'da qolmaydi). Tizim ilovasi avvalgidek `-k --user 0` bilan yashiriladi. Ogohlantirish matni ikkalasiga alohida: oddiy ilova "полностью, не восстанавливается", tizim ilovasi "скрывается, вернуть в «Удалённые» → «Восстановить»". Presetlar tizim ilovalarini avvalgidek yashiradi.
- "Приложения": Удалить/Восстановить/Отключить/Включить va Сохранить/Загрузить пресет ro'yxat tepasiga ko'chirildi, qolgan tugmalar pastda. "Колонки" tugmasi olib tashlandi: Версия va Состояние ustunlari doim ko'rinadi (tor oynada avvalgidek yashiriladi).
- "Обзор": "Перезагрузка" alohida oyna o'rniga tugma tagida menyu (Обычная / Recovery / Bootloader) ochadi, keyin odatdagi tasdiq.
### Tuzatildi
- "Обзор" → batareya "Подробнее": "Ошибка ADB" chiqardi, sabab buyruq oxirgi bo'sh sysfs tuguni tufayli exit code 1 berishida edi (oxiriga `; true` qo'shildi, test bor).

## [1.7.0] - 2026-12-09
### Qo'shildi
- "Устройства": **Сопряжение** — `adb pair IP:port` (Android 11+ «Отладка по Wi‑Fi», kod stdin orqali).
- "Устройства": **Перезапустить adb** (`kill-server` + `start-server`) — qotib qolgan "offline" holati uchun.

## [1.6.1] - 2026-12-09
### Tuzatildi
- "Обзор" → batareya "Подробнее": zaryad sikllari, salomatlik (ASOH) va boshqalar ko'p telefonda "Неизвестно" chiqardi. Endi `dumpsys battery` (`battery_cycle`, `mSavedBatteryAsoc`) va `power_supply/battery/uevent` ham o'qiladi. Telefon bermagan qiymat baribir "Неизвестно".

## [1.6.0] - 2026-12-09
### Qo'shildi
- Yumaloq dizayn (yangi `ui.py`): kartalar va sidebar'dagi faol band yumaloq burchakli, tugmalar (oddiy, asosiy, xavfli, ikonka) yumaloq va ikkala mavzuda ishlaydi.
- "Обзор": "Быстрые действия" tugmalarida belgilar; "Последние действия" bo'sh bo'lsa "Действий пока нет" matni.
- "Трансляция экрана": scrcpy holati (topildi/topilmadi), boshqarish yo'riqnomasi va kompyuter rasmi (keng oynada).
- "Настройки": keng oynada robot rasmi.
### O'zgardi
- "Файлы": papkalar ustuni kengroq (nomlar kesilmaydi).

## [1.5.0] - 2026-12-09
### Qo'shildi
- "Обзор": qurilma nomi tijoriy ko'rinishda ("Samsung Galaxy S25 FE", "SM-S731B" o'rniga): telefonning market nomi (`ro.product.marketname` va boshqalar), bo'lmasa kichik Samsung jadvali, bo'lmasa model kodi.
- "Обзор": "Перезагрузка" tugmasi 3 rejimli oyna ochadi (Обычная, Recovery, Bootloader), tasdiq saqlanadi.
- "Обзор": batareya kartochkasida **Подробнее**: daraja, texnologiya, kuchlanish, harorat, ishlab chiqaruvchi va sikllar, salomatlik (ASOH, BSOH), birinchi foydalanish sanasi. Telefon bermagan qiymat "Неизвестно" (hech narsa o'ylab topilmaydi); sysfs nomlari haqiqiy telefonda sinalmagan.
- "Приложения": **Процессы** tugmasi (jarayonlar "Инструменты"dan ko'chirildi) va ikkala ro'yxat ostida rangli legenda (qizil, sariq, oddiy, kulrang).
- "Приложения": **Колонки** — Версия va Состояние ustunlarini qo'shish (saqlanadi).
- "Файлы": **Удалить** (fayl va papka) — "Вы действительно хотите удалить…" tasdig'i bilan; `/`, `/sdcard`, `/storage/...` va tizim papkalari o'chirilmaydi; har bir amal logga yoziladi.
- "Терминал": `adb ...` buyruqlari to'g'ridan-to'g'ri ishlaydi (`adb devices`, `adb shell ls /sdcard`, `adb pull`, `adb logcat` — to'xtatish tugmasi bilan); interaktiv `adb shell` va xavfli buyruqlar (`uninstall`, `reboot`, `remount`...) uchun ogohlantirish yoki tasdiq.
- Terminal: xavfli `adb shell` so'zlari (`rm`, `reboot`, `wipe`...) ham tasdiq so'raydi.
- Windows 11: sarlavha paneli dastur ranglarida, qorong'i rejim va yumaloq burchaklar (DWM); ranglar mavzuga qarab o'zgaradi.
### O'zgardi
- "Приложения": yirik ro'yxat — ikonka 48 px, qator ~64 px, kattaroq shrift, qatorlar fonining almashinishi, hajm o'ngga tekis; Версия va Состояние ustunlari endi sukut bo'yicha yashirin. Ranglar: sariq — tizim ilovasi, kulrang — o'chirilgan yoki olib tashlangan (oldin o'chirilgan sariq edi).

## [1.4.1] - 2026-12-09
### Tuzatildi
- "Приложения": ikonkalar ba'zan umuman chiqmasdi (yordamchining birinchi urinishi bo'lmasa, dastur qayta ochilmaguncha qayta so'ramasdi). Endi yordamchi 1 marta avtomatik qayta uriniladi, muvaffaqiyatsiz natija eslab qolinmaydi: "Обновить данные" bosilganda yoki 30 s dan keyin qayta so'raladi. Muvaffaqiyatsizlik sababi (o'rnatilmadi, `am start`, `index.json` kelmadi, `pull`) jurnalga yoziladi.

## [1.4.0] - 2026-12-09
### Qo'shildi
- Avto-aniqlash: fon oqimi har ~2 soniyada `adb devices`ni so'raydi; telefon ulanganda yoki uzilganda ro'yxat va holat o'zi yangilanadi (jurnalga yoziladi). Uzoq amal paytida tekshiruv to'xtaydi, adb xatosida dastur qotmaydi; "Найти телефон" tugmasi qoladi.
- "Приложения": nom va ikonkalar yig'ilayotganda kutish oynasi (progress indikator) — ko'pi bilan 60 s, "Продолжить без иконок" tugmasi bilan ham yopiladi; yordamchi keyin tugatsa, ikonkalar o'zi paydo bo'ladi.
- "Обзор": xotira kartasida **Очистить все кеши** tugmasi. Tozalashdan oldin va keyin `df` o'lchanadi: "Jami X MB kesh tozalandi. Oldin Y GB band edi, hozir Z GB." Hech narsa bo'shamasa 0 MB ko'rsatiladi; "Инструменты"dagi eski tugma ham shu funksiyani ishlatadi (`pm trim-caches`, `pm clear` yo'q).
- Telefon rasmi: Wikipedia'dan tashqari Wikidata (P18) va Commons qidiruvi (qat'iy moslik: "A52" ≠ "A52 5G"); har bir model bir marta so'raladi, User-Agent faqat dastur nomi. Topilmasa telefon silueti va "Изображение не найдено".
### O'zgardi
- "Приложения": ikonka 20 → 32 px, shrift bir daraja katta, qator balandligi ikonkaga moslangan, ustun kengligi tilga va shriftga qarab hisoblanadi (700x480 da kesilmaydi).

## [1.3.0] - 2026-12-09
### Qo'shildi
- Yuqori panelda ulanish turi: "Подключено · USB" yoki "· Wi‑Fi" (IP:port va mDNS `._adb-tls-connect._tcp` seriyalari Wi‑Fi hisoblanadi).
- "Приложения": **Очистить кэш** — tanlangan ilovaning tashqi keshi (`/sdcard/Android/data/<paket>/cache`) tozalanadi va bo'shagan hajm ko'rsatiladi; ilova tanlanmaganda tugma o'chiq. `pm clear` ishlatilmaydi (test tekshiradi).
- "Приложения": **Обновить данные** — ro'yxat, versiya va hajmlar darhol qayta o'qiladi.
- "Приложения": **Мастер отключения** ("Поиск и отключение нежелательных приложений") — 4 daraja (Базовый, Безопасный, Средний, Максимальный), telefonda bor va yoqilgan ilovalar belgilanadi va muzlatiladi (`pm disable-user`), natija hisoboti. Muhim ilovalar (telefon, SystemUI, joriy launcher va klaviatura, sozlamalar, SIM menyusi, provayderlar, Google Play xizmatlari, WebView va h.k.) dastur ichida tekshirib chiqarib tashlanadi.
- "Приложения": **Сохранить пресет** / **Загрузить пресет** — muzlatilgan va o'chirilgan ilovalar JSON faylga saqlanadi; yuklashda fayl tekshiriladi, xulosa va **Применить**, telefonda yo'q va muhim ilovalar o'tkazib yuboriladi, oxirida hisobot.
- "Инструменты → Процессы": ishlayotgan jarayonlar (Пользовательские / Системные), **Остановить** (`am force-stop`), **Обновить данные**, Ctrl+K qidiruv. Paketsiz jarayonlar va muhim ilovalar to'xtatilmaydi, boshqa tizim ilovalari uchun ogohlantirish.
- "Инструменты → Дополнительно": **Сброс до заводских…** — jiddiy ogohlantirish, `СБРОС` so'zini yozish shart; root'siz adb tiklay olmagani uchun telefondagi tiklash ekrani (topilmasa sozlamalar) ochiladi va qayerni bosish aytiladi.
- "Обзор": telefon rasmi ingliz Wikipedia'sidan (brend + model nomi). Qat'iy moslik: sahifa nomi model nomiga teng va rasm fayli nomida model raqami bo'lishi shart, aks holda "Изображение не найдено". Har bir model bir marta so'raladi (rasm yoki "topilmadi" belgisi keshda qoladi); internet bo'lmasa belgi yozilmaydi va "Нет изображения: нет подключения к интернету" chiqadi. JPEG Windows'da PowerShell (System.Drawing) bilan PNG'ga o'giriladi.
- "Приложения": ilovalarning haqiqiy nomi va belgisi yordamchi ilova (ADB Helper) orqali. Telefon ulanganda yordamchi o'zi o'rnatiladi (imzo mos kelmasa o'chirib qayta o'rnatiladi), natija `index.json` tekshirilib o'qiladi, belgilar dastur keshida saqlanadi. APK topilmasa yoki o'rnatilmasa, bir marta qo'lda o'rnatish yo'riqnomasi (APK papkasi bilan) chiqadi; ro'yxat belgilarsiz ham ishlaydi.
- scrcpy v5.0.1 (Apache-2.0) dastur bilan birga keladi (`scrcpy\` papkasi, `LICENSE.txt` va `NOTICE.txt` bilan): CI uni SHA-256 bilan tekshirib yuklaydi, scrcpy'ning o'z adb'si olib tashlanadi va scrcpy dasturning adb'sini ishlatadi.
- "Настройки → Кэш": dastur keshi (rasmlar, ilova belgilari, jurnal, yangilanish yuklamalari) hajmi va bitta tugma bilan tozalash (jurnal fayli bo'shatiladi); dastur o'chirilganda (uninstall) `cache` papkasi ham o'chadi.
- 1.2.0 dan dastur ichida yangilanganda faqat exe almashadi va `scrcpy\`, `helper\` papkalari bo'lmaydi: shunda dastur bir marta (har versiyada) shu versiyaning o'rnatuvchisini yuklab, joriy papkaga ishga tushirishni taklif qiladi (sozlamalar saqlanadi).
### O'zgardi
- Yangilash tugmasi endi **↻ Найти телефон** (kichik oynada faqat ↻ va sichqoncha ustida nomi): yangi ulangan telefonni dasturni qayta ochmasdan topadi.
- Bir nechta APK tanlanganda: "split APK"mi, alohida ilovalarmi yoki bekor qilish so'raladi; alohida ilovalar navbat bilan o'rnatiladi, holat qatorida "i/N" va oxirida har bir fayl bo'yicha OK/xato hisoboti.
- "Инструменты" vkladkasi "Информация" endi "Инфо" (beshta vkladka 700 px oynaga sig'ishi uchun).
### Olib tashlandi
- Ekran o'lchamini o'zgartirish (`wm size`) to'liq olib tashlandi.
### Sinalmagan
- Zavod sozlamalari ekranini ochish, ilova keshini tozalash va jarayonni to'xtatish haqiqiy telefonda sinalmagan (faqat fakeadb bilan).
- Windows'da sinalmagan: o'rnatuvchini yuklab joriy papkaga (`/DIR=`) ishga tushirish.
- Telefonda sinalmagan: yordamchi ilova (o'rnatish, ishga tushirish, `Android/data`dan `adb pull`), scrcpy (birga keladigan papkadan ishga tushishi), telefon rasmi (Windows'da JPEG'ni PNG'ga o'girish ham sinalmagan; faqat soxta tarmoq bilan testlar).

## [1.2.0] - 2026-12-08
### Qo'shildi
- Interfeys ikki tilda: rus va o'zbek (lotin). Til "Настройки → Общие"da almashtiriladi, saqlanadi va dastur qayta ishga tushmasdan qo'llanadi. Barcha matnlar (tasdiq oynalari, xatolar, log, "Что нового") `i18n.py` lug'atida.
- Mavzu: yorug', qorong'i yoki tizimdagi (Windows sozlamasiga qarab); yuqori panelda mavzu tugmasi; 7 ta asosiy rangdan birini tanlash.
- "Устройства" bo'limi: ulangan qurilmalar jadvali va Wi‑Fi ulanish.
- Yuqori qidiruv (Ctrl+K) ilovalar ro'yxatini filtrlaydi.
- "Обзор" bo'limi: qurilma holati, Android versiyasi, batareya foizi va xotira (ishlatilgan/jami) kartochkalari, qurilma ma'lumoti, tezkor amallar (qayta yuklash, APK o'rnatish, skrinshot, terminal) va so'nggi amallar jadvali ("Все" Журнал'ga o'tadi). Kichik oynada kartochkalar 2×2 joylashadi va sahifa aylantiriladi.
- "Приложения" jadvalida versiya va hajm (bitta ilova tanlanganda) ustunlari, har qatorda belgilash katakchasi, "Выбрать все" va **⋮** (yoki o'ng tugma) menyusi: barcha amallar va APK saqlash.
- "Файлы" bo'limi: telefon papkalari daraxti, fayllar jadvali (nomi, hajmi, sanasi), manzil qatori va ↑, kompyuterdan telefonga yuborish va telefondan yuklab olish (bor faylni almashtirishdan oldin so'raydi). Qidiruv shu bo'limda fayllarni filtrlaydi.
- "Инструменты" vkladkalarga bo'lindi: Основные (skrinshot, ekranni yoqish, video, qayta yuklash, tugmalar), Дополнительно (ekran o'lchami, ilovalar keshini tozalash, telefon jurnalini faylga saqlash), Информация, Терминал.
- "Журнал": LogCat tugmasi (terminalni LogCat rejimida ochadi) va telefon jurnalini (`logcat -d`) faylga saqlash.
- "Настройки → Общие": "Запускать вместе с Windows" (faqat o'rnatilgan exe'da).
- Yangi ikonka: oyna, vazifalar paneli, chap panel, exe va o'rnatuvchi.
### O'zgardi
- "Приложения": "Показать" ro'yxati o'rniga vkladkalar; nom va paket alohida ustunlarda, qidiruv paket nomi bo'yicha ham ishlaydi; "Установить APK" yuqoriga ko'chdi.
- Yangi dizayn (`docs/design/design.png`): chap panelda 8 bo'lim (Обзор, Устройства, Приложения, Файлы, Трансляция экрана, Инструменты, Журнал, Настройки) va "Статус ADB"; yuqori panelda qurilma, holat belgisi, yangilash, qidiruv; kartochkalar va ko'k ranglar.
- "Консоль" endi "Инструменты → Терминал"da, amallar logi "Журнал" bo'limida, scrcpy "Трансляция экрана"da, "О программе" esa "Настройки" ichida.
- Sozlamalar to'rt qismga bo'lindi: Общие, Внешний вид, ADB, О программе.

## [1.1.0] - 2026-12-08
### Qo'shildi
- Yangi interfeys: chap yon panel (qurilma holati, tanlash, "Обновить", Wi‑Fi ulanish) va bo'limlar "Приложения", "Инструменты", "Консоль", "Настройки", "О программе"; yuqori menyu olib tashlandi.
- Yangi ranglar: tungi mavzu birlamchi, bitta to'q sariq aksent; qurilma holati rangda ko'rinadi.
- Wi‑Fi orqali ulanish (`adb connect`/`disconnect`, port 5555 standart) va ulanish tarixi (sozlamada o'chiriladi, "Очистить историю").
- Ro'yxatda va tasdiq oynalarida ilova nomi: "Nom (paket)"; qidiruv nom bo'yicha ham ishlaydi.
- "Инструменты" bo'limi: qurilma ma'lumotlari (model, seriya, CPU, ABI, Android, ROM), skrinshot, ekranni videoga yozish, qayta yuklash (oddiy/Recovery/Bootloader, tasdiq bilan), ovoz/quvvat/kamera tugmalari, ekran o'lchamini o'zgartirish va tiklash (tasdiq bilan), scrcpy topilsa ekranni boshqarish.
- "Консоль" bo'limi: Shell, jonli LogCat (filtr bilan), Fastboot (topilsa; xavfli buyruqlardan oldin ogohlantirish), tezkor buyruqlar ro'yxati (qo'shish/o'chirish, saqlanadi), qidiruv, tozalash, nusxalash.
- "Настройки" bo'limi: yangilanishni avtomatik tekshirish, mavzu, shrift o'lchami, oyna shaffofligi, "Тихий режим" (muhim ilovalar, qayta yuklash va ekran o'lchami baribir tasdiq so'raydi), adb manbai (papka yoki PATH), chiqishda `adb kill-server`, "Сохранить" va "Сброс".
- "О программе": versiya, MIT litsenziya (`LICENSE` fayli), GitHub havolasi.
- Delta yangilanish: faqat o'zgargan bo'laklar yuklanadi (release'da `adb-manager.exe.json` manifesti, SHA-256 tekshiruvi, uzilsa davom etadi, yangi versiya ishga tushmasa eski versiya qaytariladi, progress bar). Manifest bo'lmasa butun fayl yuklanadi. Manifest qiymatlari tekshiriladi; dastur papkasiga yozib bo'lmasa (masalan, Program Files) tushunarli xato chiqadi va joriy versiya buzilmaydi; o'chirishda yangilanish keshi va `.old` fayli ham o'chiriladi.
- Yangilangandan keyin bir marta ruscha "Что нового" oynasi chiqadi.

### Tuzatildi
- Tor oynada log panelining aylantirish chizig'i ko'rinmay qolardi.

## [1.0.0] - 2026-12-08
### Qo'shildi
- Release build `v1.0.0`, `V1.0.0` va `1.0.0` teglarida ham ishlaydi, qo'lda ham ishga tushiriladi.
- Windows o'rnatuvchisi `adb-manager-setup.exe` (Inno Setup, administrator huquqisiz).
- Qurilmani aniqlash (ulangan / ruxsat yo'q / tarmoqda emas holatlari).
- Ilovalar ro'yxati: foydalanuvchi, tizim, o'chirilgan, olib tashlangan, hammasi; qidiruv.
- Ilovani o'chirish (`pm uninstall --user 0`) va qaytarish.
- Ilovani muzlatish va yoqish.
- APK o'rnatish va APK nusxasini saqlash.
- Xavfli amaldan oldin tasdiq, muhim tizim ilovalarida ogohlantirish, amallar logi.
- Tungi va kunduzgi rejim.
- Yangilanishni tekshirish va o'rnatish (GitHub Releases).
- Split APK: bir nechta faylni birga o'rnatish va saqlash.
- Xato bo'lsa, sababi bilan oyna chiqadi; uzoq amallarda "Выполняется…" holati ko'rinadi.
- Dastur papkasiga yozib bo'lmasa, sozlamalar va log %APPDATA%\adb-manager papkasiga yoziladi.
- Muhim ilova ogohlantirishida tanlangan barcha ilovalar ko'rsatiladi, muhimlari belgilangan; adb ishlamasa qurilma ro'yxati tozalanadi va nima qilish kerakligi yoziladi; xato oynasida xato kodi uzun yo'l sababli kesilmaydi.
