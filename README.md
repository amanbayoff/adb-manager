# ADB Manager

Windows uchun oddiy dastur: telefoningizdagi Android ilovalarini kompyuter orqali (ADB yordamida) boshqarish. Root kerak emas.

Nima qila oladi:
- ulangan telefonni va uning holatini ko'rsatadi (ulangan / ruxsat berilmagan / offline); Wi‑Fi orqali ulanish va ulanish tarixi;
- ilovalar jadvali: nomi, paketi, versiyasi, hajmi (bitta ilova tanlanganda), holati; vkladkalar: foydalanuvchi, tizim, o'chirilgan (muzlatilgan), olib tashlangan yoki hammasi; nomi yoki paketi bo'yicha qidiruv;
- tanlangan ilovalarni **o'chirish** (`pm uninstall --user 0`), **qaytarish**, **muzlatish** (o'chirib qo'yish) va **yoqish**;
- APK faylni telefonga **o'rnatish** (bir nechta fayl yoki split APK ham) va ilovaning APK nusxasini kompyuterga **saqlash**;
- har bir amal ekrandagi log paneliga va `adb-manager.log` fayliga yoziladi (pastda qarang: [Log va sozlamalar](#log-va-sozlamalar));
- yorug', qorong'i yoki Windows'ga mos (tizimdagi) mavzu, asosiy rangni tanlash; yangilanishni tekshirish.

Interfeys ikki tilda: rus (birlamchi) va o'zbek (lotin). Til **Настройки → Общие** (**Sozlamalar → Umumiy**) bo'limida almashtiriladi va saqlanadi; dasturni qayta ishga tushirish shart emas.

## Yuklab olish

**O'rnatuvchi (tavsiya etiladi):** [Releases](https://github.com/amanbayoff/adb-manager/releases) sahifasidan `adb-manager-setup.exe` ni yuklab oling va ishga tushiring. Administrator huquqi kerak emas; dastur `%LOCALAPPDATA%\Programs\adb-manager` ga o'rnatiladi, `adb.exe` ham birga keladi. Windows SmartScreen ogohlantirsa: **Подробнее → Выполнить в любом случае**.

**Portativ variant:**
1. Releases sahifasidan `adb-manager-windows.zip` faylini yuklab oling.
2. Arxivni istalgan papkaga oching (ichida `adb-manager.exe`, `adb.exe`, `AdbWinApi.dll`, `AdbWinUsbApi.dll`, `helper\adb-helper.apk` va `scrcpy\` papkasi bor).
3. `adb-manager.exe` ni ishga tushiring.

Agar faqat `adb-manager.exe` ni yuklasangiz, `adb.exe` va ikki DLL faylni (Google Platform-Tools) shu papkaga qo'ying yoki PATH ga qo'shing.

## Telefonda USB orqali tuzatishni yoqish

1. **Sozlamalar → Telefon haqida** bo'limini oching.
2. **Build raqami** (Номер сборки) ustiga **7 marta** bosing — "Siz dasturchisiz" degan xabar chiqadi.
3. **Sozlamalar → Dasturchi sozlamalari** ga kiring.
4. **USB orqali tuzatish** (USB debugging) ni yoqing.
5. Telefonni kabel bilan kompyuterga ulang va telefonda chiqqan oynada **ruxsat bering** ("Doim ruxsat berish" belgisini qo'yish mumkin).

Agar qurilma yonida "нет разрешения" va "Нет разрешения: подтвердите запрос на экране телефона…" yozuvi chiqsa — telefon ekranidagi so'rovni tasdiqlang va yuqoridagi **↻ Найти телефон** tugmasini bosing. "не в сети" bo'lsa — kabelni qayta ulang.

## Foydalanish

Chap panelda bo'limlar: **Обзор**, **Устройства**, **Приложения**, **Файлы**, **Трансляция экрана**, **Инструменты**, **Журнал**, **Настройки**; pastda "Статус ADB" (adb topildimi). Yuqori panelda qurilma tanlash ("nom • seriya/IP"), holat belgisi va ulanish turi (masalan "Подключено · USB" yoki "· Wi‑Fi"), **↻ Найти телефон** tugmasi (yangi ulangan telefonni dasturni qayta ochmasdan topadi; kichik oynada faqat ↻, nomi sichqoncha ustida chiqadi), qidiruv va mavzu tugmasi bor. **Ctrl+K** qidiruv maydoniga o'tadi; qidiruv ilovalar ro'yxatini (Файлы bo'limida esa fayllarni) filtrlaydi.

**Файлы**: telefon xotirasi (`/sdcard`). Chapda papkalar daraxti, o'ngda joriy papkadagi fayllar (nomi, hajmi, sanasi). Papkaga ikki marta bosib kiriladi, ↑ — yuqoriga, manzilni qo'lda yozib Enter bosish ham mumkin. **Загрузить на телефон** kompyuterdagi fayllarni joriy papkaga yuboradi, **Скачать на компьютер** tanlangan fayl va papkalarni kompyuterga oladi. Shu nomli fayl bor bo'lsa, almashtirishdan oldin so'raladi. **Удалить** tanlangan fayl va papkalarni (ichidagilari bilan) telefondan o'chiradi: avval "Вы действительно хотите удалить…" oynasi chiqadi, qaytarib bo'lmaydi; ildiz va xotira ildizi (`/`, `/sdcard`, `/storage/...`) o'chirilmaydi.

**Обзор** (boshlang'ich bo'lim): qurilma holati, Android versiyasi, batareya va xotira kartochkalari, qurilma ma'lumoti (model, seriya, Android, ROM, USB yoki Wi‑Fi) va telefon rasmi, tezkor amallar va so'nggi amallar ro'yxati (**Все** — to'liq jurnal). Qurilma nomi tijoriy ko'rinishda (masalan "Samsung Galaxy S25 FE", telefon bermasa va jadvalda bo'lmasa model kodi). Batareya kartochkasidagi **Подробнее** darajasi, texnologiyasi, kuchlanishi, harorati, sikllar soni va salomatligini ko'rsatadi; telefon bermagan qiymat "Неизвестно" deb yoziladi. Yuqori sarlavha Windows 11 da dastur ranglarida (qorong'i/yorug' rejimga mos).

Telefon rasmi Wikimedia'dan olinadi (brend + model nomi, masalan "Samsung Galaxy A52"): avval ingliz Wikipedia'si, keyin Wikidata (P18), keyin Commons qidiruvi. Faqat model nomiga aynan mos rasm ko'rsatiladi ("A52" ≠ "A52 5G"); topilmasa telefon silueti va "Изображение не найдено" chiqadi. Har bir model faqat bir marta so'raladi: rasm (yoki "topilmadi" belgisi) dastur keshiga saqlanadi. Internet bo'lmasa, keyingi safar yana so'raladi. Rasmlar ko'pincha JPEG: ular Windows'ning o'zida (PowerShell, System.Drawing) PNG'ga o'giriladi. Xotira kartasidagi **Очистить все кеши** tugmasi barcha ilovalar keshini tozalaydi va "Jami X MB kesh tozalandi. Oldin Y GB band edi, hozir Z GB." deb hisobot beradi (hech narsa bo'shamasa 0 MB). Telefon ulanganda yoki uzilganda ro'yxat ~2 soniyada o'zi yangilanadi.

1. Yuqoridagi ro'yxatdan qurilmani tanlang (bitta bo'lsa o'zi tanlanadi) yoki **Устройства** bo'limida qatorni bosing.
2. **Приложения** bo'limida yuqoridagi vkladkadan turini tanlang (**Пользовательские**, **Системные**, **Отключённые**, **Удалённые**, **Все**), qidiruvga nom yoki paketning bir qismini yozing.
3. Ro'yxatdan bir yoki bir nechta ilovani belgilang: qatordagi ☐ ni bosing, Ctrl/Shift bilan yoki **Выбрать все**.
4. Kerakli tugmani bosing: **Удалить**, **Восстановить**, **Отключить**, **Включить**, **Установить APK**, **Сохранить APK**. Xuddi shu amallar qatordagi **⋮** yoki sichqonchaning o'ng tugmasi menyusida ham bor.

Qo'shimcha tugmalar:
- **Очистить кэш** (ilova tanlanganda yoqiladi): tanlangan ilovaning tashqi keshini (`/sdcard/Android/data/<paket>/cache`) tozalaydi va qancha joy bo'shaganini aytadi. Ilova ma'lumotlari, akkaunt va sozlamalar o'chmaydi (`pm clear` ishlatilmaydi). Ichki keshni root'siz tozalab bo'lmaydi; kesh bo'sh yoki unga kirib bo'lmasa, shuni aytadi.
- Ro'yxatdagi **Версия** va **Состояние** ustunlari doim ko'rinadi (tor oynada avval shular yashiriladi). Amal (**Удалить**, **Восстановить**, **Отключить**, **Включить**) va preset tugmalari ro'yxat tepasida. Pastdagi rangli legenda: qizil — muhim (o'chirmang), sariq — tizim ilovasi (ehtiyot bo'ling), oddiy rang — foydalanuvchi ilovasi (xavfsiz), kulrang — o'chirilgan yoki olib tashlangan (jarayonlarda: paketsiz). Hajm tanlangan ilova uchun ko'rsatiladi.
- **Обновить данные**: ro'yxatni darhol qayta o'qiydi, versiya va hajmlarni ham yangidan so'raydi, ikonkalarni qayta so'raydi.
- **Подозрительные**: oddiy ilovalar ichidan gumonlilarini sabablari bilan ko'rsatadi: do'kondan o'rnatilmagan (`pm list packages -3 -i`), maxsus imkoniyatlar xizmati yoqilgan, bildirishnomalarni o'qiydi, g'alati paket nomi. Bu faqat maslahat (antivirus emas, xato qilishi mumkin; `installer=` formati haqiqiy telefonda sinalmagan). Hech narsa o'zi o'chmaydi: belgilanganlar tasdiqdan keyin to'liq o'chadi. Tugma pastki qatorda va **Мастер отключения** ichida.
- **Мастер отключения** ("Поиск и отключение нежелательных приложений"): 4 daraja — **Базовый** (reklama, analitika), **Безопасный** (ishlab chiqaruvchining majburiy bo'lmagan ilovalari), **Средний** (o'rnatilgan brauzer, musiqa, video, o'yin markazlari), **Максимальный** (Google va ishlab chiqaruvchining ko'pchilikka kerak bo'lmaydigan ilovalari; hech narsa oldindan belgilanmaydi, qizil ogohlantirish). Faqat telefonda bor va yoqilgan ilovalar ko'rsatiladi; belgilarni o'zgartirib **Отключить отмеченные** bosiladi (muzlatish, `pm disable-user`, **Включить** bilan qaytadi). Muhim ilovalar (telefon, SystemUI, launcher, sozlamalar, klaviatura, SIM menyusi, Google Play xizmatlari, WebView va h.k.) hech qachon ro'yxatga tushmaydi: dastur buni telefonning joriy launcher va klaviaturasini ham aniqlab tekshiradi.
- **Сохранить пресет** / **Загрузить пресет**: muzlatilgan va o'chirilgan ilovalar ro'yxatini JSON faylga saqlaydi va boshqa (yoki shu) telefonda qo'llaydi. Yuklashda fayl tekshiriladi, qisqa xulosa va **Применить** tugmasi chiqadi; telefonda yo'q va muhim ilovalar o'tkazib yuboriladi, oxirida hisobot chiqadi.

**Ilova nomi va belgisi**: telefon ulanganda dastur unga kichik yordamchi ilovani (ADB Helper, `helper\adb-helper.apk`, [android-helper](android-helper/README.md)) o'zi o'rnatadi (imzo mos kelmasa, eskisini o'chirib qayta o'rnatadi), ishga tushiradi va ilovalarning haqiqiy nomi va belgisini oladi. Belgilar dastur keshida saqlanadi. APK topilmasa yoki o'rnatilmasa, bir marta qanday qilib qo'lda o'rnatish yozilgan oyna chiqadi; ro'yxat belgilarsiz ham ishlaydi.

Amal bajarilayotganda pastda "Выполняется: …" yozuvi turadi. Biror ilova bo'yicha xato bo'lsa, qisqa sababi bilan oyna chiqadi.

### Wi‑Fi orqali ulanish

1. Telefon va kompyuter bitta Wi‑Fi tarmog'ida bo'lsin. Telefonda **Dasturchi sozlamalari → Wi‑Fi orqali tuzatish** ni yoqing (yoki avval USB orqali `adb tcpip 5555` buyrug'ini bering).
2. **Устройства** bo'limidagi maydonga telefon IP manzilini yozing (masalan `192.168.1.5`; port ko'rsatilmasa 5555) va **Подключить** ni bosing.
3. Uzish: **Разорвать** (maydon bo'sh bo'lsa, barcha Wi‑Fi ulanishlar uziladi).

Muvaffaqiyatli manzillar ro'yxatda saqlanadi. **Настройки** da tarixni o'chirish ("Сохранять историю Wi‑Fi") va tozalash (**Очистить историю**) mumkin.

### Инструменты

Besh vkladka: **Основные**, **Дополнительно**, **Инфо**, **Терминал**, **Процессы**.

- **Скриншот**: telefon ekranini rasmga olib, kompyuterga PNG qilib saqlaydi. **Разбудить экран** — ekranni yoqadi (o'chirmaydi).
- **Начать запись / Остановить запись**: ekranni videoga yozadi (Android cheklovi: eng ko'pi 3 daqiqa), to'xtatilganda MP4 kompyuterga saqlanadi.
- **Перезагрузка**: oddiy, Recovery yoki Bootloader rejimiga (tasdiq so'raladi). **Обзор** bo'limidagi "Перезагрузка" tugmasi shu 3 rejimni tanlash oynasini ochadi.
- **Кнопки**: ovoz (**Звук +/−**), quvvat, kamera.
- **Дополнительно**: **Очистить кэш** (barcha ilovalar keshi, `pm trim-caches`; ilova ma'lumotlari o'chmaydi, tasdiq so'raladi), **Сохранить журнал телефона** (`logcat -d`) — telefon jurnalini matn faylga saqlaydi, **Сброс до заводских…** — jiddiy ogohlantirish oynasi; davom etish uchun `СБРОС` so'zini yozish kerak. Root'siz adb telefonni o'zi tiklay olmaydi, shuning uchun dastur telefondagi tiklash ekranini (topilmasa asosiy sozlamalarni) ochadi va qayerni bosishni aytadi; tasdiqlash telefonning o'zida.
- **Процессы** (**Приложения** bo'limining yuqorisidagi alohida tugma, ro'yxat o'rnida ochiladi): ishlayotgan jarayonlar ikki ro'yxatda — **Пользовательские** va **Системные** (xotira, PID, egasi). **Остановить** tanlangan ilovani yopadi (`am force-stop`, ma'lumot o'chmaydi). **Удалить** tanlangan jarayon ilovasini ilovalar ro'yxatidagi kabi o'chiradi (oddiy ilova to'liq, tizim ilovasi yashiriladi; avval tasdiq so'raladi). Paketsiz tizim jarayonlarini root'siz to'xtatib bo'lmaydi, muhim jarayonlar (SystemUI, telefon, launcher, klaviatura va h.k.) to'xtatilmaydi, boshqa tizim ilovalari uchun ogohlantirish chiqadi. **Обновить данные** ro'yxatni yangilaydi, Ctrl+K qidiruv ro'yxatni filtrlaydi.
- **Инфо**: model, ishlab chiqaruvchi, seriya raqami, CPU, ABI, Android versiyasi, SDK va ROM (`getprop`).
- Ekranni kompyuterda boshqarish **Трансляция экрана** bo'limida. [scrcpy](https://github.com/Genymobile/scrcpy) (v5.0.1, Apache-2.0) dastur bilan birga `scrcpy\` papkasida keladi va dasturning o'z `adb.exe`sini ishlatadi; manba koddan ishga tushirilganda scrcpy'ni PATH'ga yoki dastur papkasiga qo'ying.

**Журнал**: dastur bajargan amallar ro'yxati. **LogCat** tugmasi terminalni LogCat rejimida ochadi, **Сохранить журнал телефона** (`logcat -d`) telefon jurnalini faylga saqlaydi.

### Терминал (Инструменты ichida)

- **Shell**: buyruq telefon qobig'ida bajariladi (`adb shell <buyruq>`), natija oynada chiqadi. `adb` bilan boshlangan buyruq (`adb devices`, `adb shell ls /sdcard`, `adb pull ...`, `adb logcat`) adb'ga to'g'ridan-to'g'ri beriladi; `adb shell` yolg'iz (interaktiv) ishlamaydi, `adb uninstall`/`reboot`/`remount` oldidan tasdiq so'raladi. Har bir buyruq alohida bajariladi (interaktiv shell emas). To'xtamaydigan buyruqlar (`top`, `ping` `-c`siz) 60 soniyadan keyin to'xtatiladi; jurnal uchun **LogCat** rejimidan foydalaning.
- **LogCat**: telefon jurnalini jonli ko'rsatadi; maydonga filtr yozish mumkin (masalan `*:E`), **Старт** / **Стоп**.
- **Fastboot**: telefon Bootloader rejimida bo'lganda `fastboot` buyruqlari (masalan `devices`, `getvar all`). `fastboot` dastur papkasida yoki PATH'da bo'lishi kerak. Bo'limlarni o'zgartiradigan buyruqlar (`flash`, `erase`, `oem` va h.k.) oldidan ogohlantirish chiqadi.
- **Быстрые команды**: ikki marta bosilsa, buyruq maydonga tushadi; **+** maydondagi buyruqni qo'shadi, **−** tanlanganini o'chiradi (sozlamada saqlanadi).
- **Найти** (qayta bossangiz keyingisi), **Очистить**, **Копировать** (belgilangan qism yoki hammasi).

### Split APK

Ba'zi ilovalar bir nechta APK fayldan iborat (split). **Сохранить APK** ularning hammasini saqlaydi va nechta fayl saqlanganini aytadi. Qayta o'rnatish uchun **Установить APK** da shu ilovaning barcha fayllarini birga tanlang va "Это части одного приложения (split APK)?" savoliga **Да** deb javob bering (`adb install-multiple`). **Нет** — har bir fayl alohida ilova sifatida o'rnatiladi.

### Qaytarish

**Oddiy (foydalanuvchi) ilova to'liq o'chadi** (`pm uninstall`, ma'lumoti bilan) va qaytarilmaydi: kerak bo'lsa qayta o'rnating. **Tizim ilovasi** faqat yashiriladi (`pm uninstall -k --user 0`), telefon xotirasidan butunlay yo'qolmaydi. Tizim ilovasini qaytarish uchun **Удалённые** vkladkasini tanlang, ilovani belgilang va **Восстановить** ni bosing. Muzlatilgan ilova **Включить** bilan yoqiladi. Nima o'chirilganini `adb-manager.log` faylidan ko'rish mumkin. Zavod sozlamalariga qaytarish (factory reset) ham barcha tizim ilovalarini qaytaradi.

## Ogohlantirish

Ba'zi tizim ilovalari (SystemUI, Sozlamalar, launcher, telefon, Google Play xizmatlari, klaviatura, `com.android.providers.*` va boshqalar) telefon ishlashi uchun zarur. Ro'yxatda ular qizil rangda ko'rsatiladi. Ularni o'chirsangiz yoki muzlatsangiz, telefon **yuklanmay qolishi** (bootloop) mumkin — tanlanganlar orasida shunday ilova bo'lsa, dastur darhol "ВНИМАНИЕ" ogohlantirishini chiqaradi (standart javob — **Нет**). Nima qilayotganingizni bilmasangiz, ularga tegmang. Barcha amallar o'z xavf-xataringizga.

## Настройки

- **Проверять обновления при запуске**, **Проверить сейчас**.
Sozlamalar besh qismga bo'lingan: **Общие**, **Внешний вид**, **ADB**, **Кэш**, **О программе**.

- **Язык**: Русский yoki O'zbekcha.
- **Тема**: **Светлая**, **Тёмная** yoki **Системная** (Windows sozlamasiga qarab; aniqlab bo'lmasa yorug'). Yuqori paneldagi ☀ tugmasi ham mavzuni almashtiradi.
- **Запускать вместе с Windows**: Windows ishga tushganda dastur ham ochiladi (`HKCU\...\CurrentVersion\Run` yozuvi). Faqat o'rnatilgan `adb-manager.exe`da ishlaydi; dastur papkasi ko'chirilsa, belgini qayta qo'ying.
- **Цвет акцента**: 7 ta rangdan biri (tugmalar, tanlangan bo'lim).
- **Размер шрифта** (8–10) va **Прозрачность окна** (50–100%, Windows'da ishlaydi).
- **Тихий режим**: oddiy ilovalarni o'chirish, muzlatish, keshini tozalash va to'xtatishda tasdiq so'ralmaydi. Muhim tizim ilovalari va qayta yuklash baribir tasdiq so'raydi.
- **Кэш** (dastur keshi): ADB Manager'ning kompyuterdagi vaqtinchalik fayllari — rasmlar va ilova belgilari keshi, amallar jurnali, yangilanish yuklamalari — va ularning hajmi. **Очистить кэш программы** (tasdiq bilan) hammasini o'chiradi, jurnal faylini bo'shatadi va qancha joy bo'shaganini aytadi.
- **adb**: dastur papkasidagi yoki tizimdagi (PATH) adb.
- **Останавливать adb при выходе**: dastur yopilganda `adb kill-server`.
- **Сохранять историю Wi‑Fi**, **Очистить историю**.
- O'zgarishlar **Сохранить** bosilganda qo'llanadi (saqlamasdan boshqa bo'limga o'tilsa, bekor bo'ladi); **Сброс** hammasini boshlang'ich holatga qaytaradi (Wi‑Fi tarixi va tezkor buyruqlar qoladi).

**О программе** (Настройки ichida): versiya, litsenziya (MIT, `LICENSE` fayli) va GitHub havolasi bor. Barcha funksiyalar bepul va ochiq. Birga keladigan scrcpy Apache-2.0 litsenziyasida: `scrcpy\LICENSE.txt` va `scrcpy\NOTICE.txt`.

## Log va sozlamalar

`adb-manager.log` (amallar tarixi) va `settings.json` (sozlamalar, Wi‑Fi tarixi, tezkor buyruqlar) dastur papkasida saqlanadi. Agar u papkaga yozib bo'lmasa (masalan, `C:\Program Files`), ular `%APPDATA%\adb-manager` papkasiga yoziladi (Windows'da Win+R → `%APPDATA%\adb-manager`).

## Yangilash

Dastur ishga tushganda yangi versiyani o'zi tekshiradi. Qo'lda: **Настройки → О программе** dagi **Проверить сейчас** — "у вас последняя версия", "нет соединения" yoki GitHub xatosi haqida aniq javob beradi. Rozilik bersangiz, yangilanish yuklab olinadi va dastur qayta ishga tushadi.

**Faqat o'zgargan qismlar yuklanadi (delta).** Har bir release'da `adb-manager.exe.json` manifesti bor: exe bo'laklarga bo'lingan va har birining SHA-256 qiymati yozilgan. Dastur o'z exe faylini xuddi shunday bo'laklaydi, bor bo'laklarni qayta ishlatadi va faqat yetishmaganlarini yuklaydi (odatda bir necha foiz; sinovda 13 MB dan 0.5 MB). Yuklash uzilsa, keyingi safar qolgan joyidan davom etadi. Har bir bo'lak va yig'ilgan fayl tekshiriladi, mos kelmasa hech narsa o'rnatilmaydi. Yangi versiya avval o'zini sinaydi (`--selftest`); ishga tushmasa, eski versiya qaytariladi. Delta yuklash faqat GitHub'ning HTTPS manzillaridan bo'ladi. Uzilish bo'lsa, "Проверить сейчас" bilan qayta urinib ko'ring: yuklangan qismlar saqlangan. Manifest bo'lmagan eski release'lar uchun butun fayl yuklanadi (1.0.0 dan 1.1.0 ga o'tishda ham shunday).

Yangilangandan keyin birinchi ishga tushishda bir marta "Что нового" oynasi chiqadi.

## Manba koddan ishga tushirish

Python 3.12 (tkinter bilan) kerak, qo'shimcha kutubxonalar talab qilinmaydi:

```
python app.py
```

Testlar va exe yig'ish:

```
pip install -r requirements-dev.txt
pytest -q
pyinstaller --onefile --windowed --name adb-manager app.py
```

Yangi reliz: `v1.0.1` kabi tag qo'ying va push qiling — GitHub Actions exe, o'rnatuvchi (Inno Setup) va zip faylni Releases ga joylaydi (`adbcore.py` dagi `VERSION` ni ham yangilang).

## AI bilan ishlash

Loyiha sun'iy intellekt (Claude Code) bilan rivojlantiriladi. AI uchun kerakli hamma narsa bitta joyda:

- `ai/RULES.md`: qoidalar va ish tartibi (reja → tasdiq → 3 agent → PR → ruxsat bilan release).
- `ai/agents/`: quruvchi, tekshiruvchi va oddiy foydalanuvchi agentlarining vazifalari.
- `ai/skills/`: kod yozish qoidalari ([Ponytail](https://github.com/DietrichGebert/ponytail), MIT) va boshqa skill'lar.
- `ai/replica/`: dastlabki tadqiqot (recon).
- `ai/tools/fakeadb.py`: telefonsiz sinash uchun soxta adb.
- `ai/advisor/` va `ai/PROMPT.md`: Claude Project'dagi maslahatchi uchun ko'rsatmalar, loyiha holati va prompt yozish qoidalari. Maslahatchi yozgan promptni Claude Code avval tekshiradi va kamchiliklarini aytadi.
- `CLAUDE.md`: AI'ga `ai/RULES.md`ni o'qishni aytadigan bitta qator.

**AI ishlatmasangiz:** `ai/` papkasi va `CLAUDE.md` faylini o'chiring. Dastur, testlar, o'rnatuvchi va GitHub Actions build ularsiz ham to'liq ishlaydi.
