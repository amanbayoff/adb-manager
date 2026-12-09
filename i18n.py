"""All interface text: key -> (Russian, Uzbek). LANG picks the column."""
LANG = "ru"
LANGS = {"ru": "Русский", "uz": "O'zbekcha"}

T = {
    # shell
    "nav.overview": ("Обзор", "Umumiy ko'rinish"),
    "nav.devices": ("Устройства", "Qurilmalar"),
    "nav.apps": ("Приложения", "Ilovalar"),
    "nav.files": ("Файлы", "Fayllar"),
    "nav.mirror": ("Трансляция экрана", "Ekran translyatsiyasi"),
    "nav.tools": ("Инструменты", "Asboblar"),
    "nav.journal": ("Журнал", "Jurnal"),
    "nav.settings": ("Настройки", "Sozlamalar"),
    "adb.status": ("Статус ADB", "ADB holati"),
    "adb.ready": ("Готов к подключению", "Ulanishga tayyor"),
    "adb.missing": ("adb не найден", "adb topilmadi"),
    "search": ("Поиск… (Ctrl+K)", "Qidiruv… (Ctrl+K)"),
    "soon": ("Этот раздел появится в следующем обновлении.", "Bu bo'lim keyingi yangilanishda paydo bo'ladi."),
    "busy": ("Выполняется: {what}…", "Bajarilmoqda: {what}…"),
    "error": ("Ошибка", "Xato"),
    "error.x": ("Ошибка: {e}", "Xato: {e}"),
    "fail": ("ОШИБКА: {e}", "XATO: {e}"),
    "fail.n": ("Не удалось: {n}.", "Bajarilmadi: {n}."),
    "fail.short": ("Не удалось.\n\n{e}", "Bajarilmadi.\n\n{e}"),
    "phone.gone": ("Телефон не отвечает: он отключён или не в сети. Список устройств обновлён.",
                   "Telefon javob bermayapti: u uzilgan yoki tarmoqda emas. Qurilmalar ro'yxati yangilandi."),
    "log.start": ("Запуск ADB Manager {v}", "ADB Manager {v} ishga tushdi"),
    "refresh": ("Обновить", "Yangilash"),
    "nodata": ("Нет данных.", "Ma'lumot yo'q."),
    "more": ("\n… и ещё {n}.", "\n… va yana {n} ta."),

    # device states and hints
    "state.device": ("подключено", "ulangan"),
    "state.unauthorized": ("нет разрешения", "ruxsat yo'q"),
    "state.offline": ("не в сети", "tarmoqda emas"),
    "state.none": ("нет устройства", "qurilma yo'q"),
    "hint.none": ("Устройство не найдено. Подключите телефон по USB и включите отладку.",
                  "Qurilma topilmadi. Telefonni USB orqali ulang va «USB orqali tuzatish» (debugging) ni yoqing."),
    "hint.unauthorized": ("Нет разрешения: подтвердите запрос на экране телефона и нажмите «Найти телефон» (↻).",
                          "Ruxsat yo'q: telefon ekranidagi so'rovni tasdiqlang va «Telefonni topish» (↻) tugmasini bosing."),
    "hint.offline": ("Устройство не в сети: переподключите кабель и нажмите «Найти телефон» (↻).",
                     "Qurilma tarmoqda emas: kabelni qayta ulang va «Telefonni topish» (↻) tugmasini bosing."),
    "hint.device": ("Подключено.", "Ulandi."),
    "hint.other": ("Состояние устройства: {st}.", "Qurilma holati: {st}."),
    "adb.missing.text": ("Не найден adb.exe (Android SDK Platform-Tools).\n\nПоложите adb.exe, AdbWinApi.dll и "
                         "AdbWinUsbApi.dll в папку программы:\n{dir}\nили добавьте папку platform-tools в PATH.",
                         "adb.exe topilmadi (Android SDK Platform-Tools).\n\nadb.exe, AdbWinApi.dll va AdbWinUsbApi.dll "
                         "fayllarini dastur papkasiga qo'ying:\n{dir}\nyoki platform-tools papkasini PATH'ga qo'shing."),
    "adb.server": ("{e} Перезапустите программу или закройте другие программы, использующие adb.",
                   "{e} Dasturni qayta ishga tushiring yoki adb ishlatayotgan boshqa dasturlarni yoping."),

    # overview
    "ov.title": ("Обзор устройства", "Qurilma haqida umumiy ma'lumot"),
    "ov.sub": ("Управляйте Android-устройством легко", "Android qurilmangizni oson boshqaring"),
    "ov.device": ("Устройство", "Qurilma"),
    "ov.android": ("Версия Android", "Android versiyasi"),
    "ov.battery": ("Батарея", "Batareya"),
    "ov.storage": ("Память", "Xotira"),
    "ov.info": ("Информация об устройстве", "Qurilma ma'lumotlari"),
    "ov.quick": ("Быстрые действия", "Tezkor amallar"),
    "ov.recent": ("Последние действия", "So'nggi amallar"),
    "ov.all": ("Все →", "Hammasi →"),
    "prop.conn": ("Подключение", "Ulanish"),
    "col.time": ("Время", "Vaqt"),
    "col.action": ("Действие", "Amal"),
    "col.status": ("Статус", "Holat"),
    "st.ok": ("Успешно", "Bajarildi"),
    "st.err": ("Ошибка", "Xato"),
    "gb": ("{n:.1f} ГБ", "{n:.1f} GB"),
    "storage.of": ("{used} из {total}", "{used} / {total}"),

    # devices and Wi-Fi
    "col.device": ("Устройство", "Qurilma"),
    "col.serial": ("Серийный номер / адрес", "Seriya raqami / manzil"),
    "wifi.label": ("Wi‑Fi: IP-адрес (порт 5555 по умолчанию)", "Wi‑Fi: IP-manzil (standart port 5555)"),
    "connect": ("Подключить", "Ulash"),
    "disconnect": ("Разорвать", "Uzish"),
    "wifi.help": ("Введите IP-адрес телефона, например 192.168.1.5 (порт 5555 по умолчанию).\n\nНа телефоне: "
                  "«Для разработчиков» → «Отладка по Wi‑Fi» или сначала по USB: adb tcpip 5555.",
                  "Telefonning IP-manzilini kiriting, masalan 192.168.1.5 (standart port 5555).\n\nTelefonda: "
                  "«Dasturchilar uchun» → «Wi‑Fi orqali tuzatish» yoki avval USB orqali: adb tcpip 5555."),
    "wifi.fail": ("Не удалось подключиться к {a}.\n\n{e}", "{a} ga ulanib bo'lmadi.\n\n{e}"),
    "log.connect": ("Подключение {a}", "Ulanish {a}"),
    "log.disconnect": ("Отключение {a}", "Uzish {a}"),
    "wifi.all": ("всех Wi‑Fi", "barcha Wi‑Fi"),
    "keep_history": ("Сохранять историю Wi‑Fi", "Wi‑Fi tarixini saqlash"),
    "clear_history": ("Очистить историю", "Tarixni tozalash"),
    "history.cleared": ("История подключений очищена.", "Ulanishlar tarixi tozalandi."),

    # apps
    "kind.user": ("Пользовательские", "Foydalanuvchi"),
    "kind.system": ("Системные", "Tizim"),
    "kind.disabled": ("Отключённые", "Muzlatilgan"),
    "kind.removed": ("Удалённые", "O'chirilgan"),
    "kind.all": ("Все", "Hammasi"),
    "col.name": ("Название", "Nomi"),
    "col.pkg": ("Пакет", "Paket"),
    "col.ver": ("Версия", "Versiya"),
    "col.size": ("Размер", "Hajmi"),
    "apps.all": ("Выбрать все ({n})", "Hammasini tanlash ({n})"),
    "col.date": ("Изменён", "O'zgartirilgan"),
    "bytes": ("{n} Б", "{n} B"),
    "files.bad": ("Не удалось открыть папку: {path}", "Papkani ochib bo'lmadi: {path}"),
    "files.done": ("{title}: готово ({n}).", "{title}: tayyor ({n})."),
    "kb": ("{n:.1f} КБ", "{n:.1f} KB"),
    "files.root": ("Внутренняя память", "Ichki xotira"),
    "files.upload": ("Загрузить на телефон", "Telefonga yuborish"),
    "files.download": ("Скачать на компьютер", "Kompyuterga yuklab olish"),
    "files.pick_up": ("Файлы для загрузки на телефон", "Telefonga yuklanadigan fayllar"),
    "files.dest": ("Куда сохранить на компьютере", "Kompyuterda qayerga saqlash"),
    "files.pick": ("Выберите файлы или папки в списке.", "Ro'yxatdan fayl yoki papkani tanlang."),
    "files.replace": ("Уже существует: {names}. Заменить?", "Allaqachon bor: {names}. Almashtirilsinmi?"),
    "title.push": ("Загрузка на телефон", "Telefonga yuborish"),
    "title.pull": ("Скачивание", "Yuklab olish"),
    "mb": ("{n:.1f} МБ", "{n:.1f} MB"),
    "col.state": ("Состояние", "Holati"),
    "st.removed": ("Удалено", "O'chirilgan"),
    "st.disabled": ("Отключено", "Muzlatilgan"),
    "st.enabled": ("Включено", "Yoqilgan"),
    "act.uninstall": ("Удалить", "O'chirish"),
    "act.restore": ("Восстановить", "Qaytarish"),
    "act.disable": ("Отключить", "Muzlatish"),
    "act.enable": ("Включить", "Yoqish"),
    "title.uninstall": ("Удаление", "O'chirish"),
    "title.restore": ("Восстановление", "Qaytarish"),
    "title.disable": ("Отключение", "Muzlatish"),
    "title.enable": ("Включение", "Yoqish"),
    "confirm.uninstall": ("Удалить выбранные приложения ({n})?", "Tanlangan ilovalar ({n}) o'chirilsinmi?"),
    "undo.uninstall": ("Вернуть их можно так: вкладка «Удалённые», затем кнопка «Восстановить».",
                       "Qaytarish: «O'chirilgan» vkladkasi, so'ng «Qaytarish» tugmasi."),
    "confirm.disable": ("Отключить выбранные приложения ({n})?", "Tanlangan ilovalar ({n}) muzlatilsinmi?"),
    "undo.disable": ("Включить их обратно можно кнопкой «Включить».", "Qayta yoqish: «Yoqish» tugmasi."),
    "crit.mark": ("  ← ВАЖНОЕ", "  ← MUHIM"),
    "crit.title": ("ВНИМАНИЕ: важные системные приложения", "DIQQAT: muhim tizim ilovalari"),
    "crit.text": ("Приложения с пометкой «ВАЖНОЕ» нужны системе. Без них телефон может перестать загружаться "
                  "(бесконечная перезагрузка), и понадобится сброс до заводских настроек.\n\nПродолжить на свой риск?",
                  "«MUHIM» belgili ilovalar tizim uchun kerak. Ularsiz telefon yuklanmay qolishi mumkin (cheksiz "
                  "qayta yuklanish) va zavod sozlamalariga qaytarish kerak bo'ladi.\n\nO'z xavfingiz bilan davom etasizmi?"),
    "log.summary": ("{title}: успешно {ok} из {n}.", "{title}: {n} tadan {ok} tasi bajarildi."),
    "pick.apps": ("Выберите одно или несколько приложений в списке.", "Ro'yxatdan bitta yoki bir nechta ilovani tanlang."),
    "apk.install": ("Установить APK", "APK o'rnatish"),
    "apk.save": ("Сохранить APK", "APK saqlash"),
    "apk.pick": ("Выберите один или несколько APK", "Bitta yoki bir nechta APK tanlang"),
    "title.install": ("Установка", "O'rnatish"),
    "title.apk": ("Установка APK", "APK o'rnatish"),
    "title.backup": ("Сохранение APK", "APK saqlash"),
    "apk.split": ("Выбрано файлов: {n}.\n\nЭто части одного приложения (split APK)?\n\n«Да» — установить их вместе "
                  "как одно приложение.\n«Нет» — установить каждый файл отдельно, по очереди.\n«Отмена» — ничего не устанавливать.",
                  "Tanlangan fayllar: {n}.\n\nBular bitta ilovaning qismlarimi (split APK)?\n\n«Ha» — hammasini bitta "
                  "ilova sifatida o'rnatish.\n«Yo'q» — har bir faylni alohida, navbat bilan o'rnatish.\n«Bekor qilish» — hech narsa "
                  "o'rnatilmaydi."),
    "backup.folder": ("Папка для сохранения APK", "APK saqlanadigan papka"),
    "backup.ok": ("OK, файлов: {n}", "OK, fayllar: {n}"),
    "backup.done": ("Сохранено файлов: {n}.\nПапка: {folder}", "Saqlangan fayllar: {n}.\nPapka: {folder}"),
    "backup.split": ("\n\nЭти приложения состоят из нескольких APK (split):\n{list}\nДля установки нужны все их "
                     "файлы: выберите их вместе в «Установить APK».",
                     "\n\nBu ilovalar bir nechta APK'dan iborat (split):\n{list}\nO'rnatish uchun ularning hamma "
                     "fayllari kerak: «APK o'rnatish»da ularni birga tanlang."),

    # tools
    "tab.main": ("Основные", "Asosiy"),
    "tab.more": ("Дополнительно", "Qo'shimcha"),
    "tab.info": ("Инфо", "Ma'lumot"),
    "tools.video": ("Видео:", "Video:"),
    "tools.cache": ("Кэш приложений:", "Ilovalar keshi:"),
    "tools.logs": ("Журнал телефона:", "Telefon jurnali:"),
    "wake": ("Разбудить экран", "Ekranni yoqish"),
    "cache.clear": ("Очистить кэш", "Keshni tozalash"),
    "cache.ask": ("Очистить кэш всех приложений? Данные и настройки приложений не удаляются.",
                  "Barcha ilovalar keshi tozalansinmi? Ilovalar ma'lumoti va sozlamalari o'chmaydi."),
    "cache.done": ("Кэш очищен.", "Kesh tozalandi."),
    "cache.report": ("Всего очищено кэша: {x}. Раньше было занято {y}, сейчас {z}.",
                     "Jami {x} kesh tozalandi. Oldin {y} band edi, hozir {z}."),
    "cache.nodf": ("Команда выполнена, но занятое место измерить не удалось.",
                   "Buyruq bajarildi, lekin band joyni o'lchab bo'lmadi."),
    "allcache.btn": ("Очистить все кеши", "Barcha keshlarni tozalash"),
    "wait.text": ("Собираются данные приложений и иконки, пожалуйста, подождите...",
                  "Ilova ma'lumotlari va ikonkalar yig'ilmoqda, iltimos kutib turing..."),
    "wait.skip": ("Продолжить без иконок", "Ikonkalarsiz davom etish"),
    "wait.timeout": ("Значки не получены за {n} с, продолжаем без них", "Ikonkalar {n} s ichida kelmadi, ularsiz davom etamiz"),
    "poll.on": ("Телефон подключён: {s}", "Telefon ulandi: {s}"),
    "poll.off": ("Телефон отключён: {s}", "Telefon uzildi: {s}"),
    "dump.save": ("Сохранить журнал телефона", "Telefon jurnalini saqlash"),
    "dump.done": ("Журнал сохранён:\n{path}", "Jurnal saqlandi:\n{path}"),
    "journal.actions": ("Журнал действий", "Amallar jurnali"),
    "autostart": ("Запускать вместе с Windows", "Windows bilan birga ishga tushirish"),
    "autostart.no": ("Доступно только в программе adb-manager.exe на Windows.",
                     "Faqat Windows'dagi adb-manager.exe dasturida ishlaydi."),
    "autostart.on": ("Автозапуск с Windows включён.", "Windows bilan avtomatik ishga tushish yoqildi."),
    "autostart.off": ("Автозапуск с Windows выключен.", "Windows bilan avtomatik ishga tushish o'chirildi."),
    "autostart.fail": ("Не удалось изменить автозапуск с Windows (нет доступа к реестру).",
                       "Windows bilan avtomatik ishga tushishni o'zgartirib bo'lmadi (reyestrga ruxsat yo'q)."),
    "tab.terminal": ("Терминал", "Terminal"),
    "tools.screen": ("Экран:", "Ekran:"),
    "tools.reboot": ("Перезагрузка:", "Qayta yuklash:"),
    "tools.keys": ("Кнопки:", "Tugmalar:"),
    "screenshot": ("Скриншот", "Skrinshot"),
    "rec.start": ("Начать запись", "Yozishni boshlash"),
    "rec.stop": ("Остановить запись", "Yozishni to'xtatish"),
    "rec.title": ("Запись экрана", "Ekranni yozish"),
    "rec.started": ("Запись экрана начата (не более 3 минут).", "Ekranni yozish boshlandi (3 daqiqagacha)."),
    "reboot.normal": ("Обычная", "Oddiy"),
    "reboot.recovery": ("Recovery", "Recovery"),
    "reboot.bootloader": ("Bootloader", "Bootloader"),
    "reboot.title": ("Перезагрузка", "Qayta yuklash"),
    "reboot.ask": ("Перезагрузить телефон ({mode})?\n\nНесохранённые данные на телефоне могут пропасть. Связь прервётся.",
                   "Telefon qayta yuklansinmi ({mode})?\n\nTelefondagi saqlanmagan ma'lumotlar yo'qolishi mumkin. "
                   "Aloqa uziladi."),
    "reboot.log": ("Перезагрузка {mode}", "Qayta yuklash {mode}"),
    "key.vol_up": ("Звук +", "Ovoz +"),
    "key.vol_down": ("Звук −", "Ovoz −"),
    "key.power": ("Питание", "Quvvat"),
    "key.camera": ("Камера", "Kamera"),
    "key.log": ("Кнопка {k}", "Tugma {k}"),
    "apply": ("Применить", "Qo'llash"),
    "info.title": ("Сведения об устройстве", "Qurilma ma'lumotlari"),
    "shot.save": ("Сохранить скриншот", "Skrinshotni saqlash"),
    "shot.saved": ("Скриншот сохранён: {p}", "Skrinshot saqlandi: {p}"),
    "video.save": ("Сохранить видео", "Videoni saqlash"),

    "find.phone": ("Найти телефон", "Telefonni topish"),
    "reload": ("Обновить данные", "Ma'lumotni yangilash"),
    "cancel": ("Отмена", "Bekor qilish"),
    "close": ("Закрыть", "Yopish"),
    "apk.progress": ("Установка APK {i}/{n}: {name}", "APK o'rnatish {i}/{n}: {name}"),
    "apk.report": ("Установлено {ok} из {n}.", "{n} tadan {ok} tasi o'rnatildi."),

    # app cache (one app)
    "acache.btn": ("Очистить кэш", "Keshni tozalash"),
    "acache.title": ("Очистка кэша приложения", "Ilova keshini tozalash"),
    "acache.ask": ("Очистить кэш выбранных приложений ({n})?\n\n{list}\n\nУдаляются только временные файлы в "
                   "Android/data/<пакет>/cache. Данные, вход в аккаунты и настройки остаются.",
                   "Tanlangan ilovalar ({n}) keshi tozalansinmi?\n\n{list}\n\nFaqat Android/data/<paket>/cache "
                   "ichidagi vaqtinchalik fayllar o'chiriladi. Ma'lumotlar, akkauntga kirish va sozlamalar qoladi."),
    "acache.freed": ("освобождено {n}", "{n} bo'shatildi"),
    "acache.empty": ("кэш уже пуст", "kesh allaqachon bo'sh"),
    "acache.none": ("внешний кэш не найден или недоступен", "tashqi kesh topilmadi yoki unga kirib bo'lmaydi"),
    "acache.note": ("Внутренний кэш приложения без root очистить нельзя. Чтобы освободить место во всех приложениях "
                    "сразу: «Инструменты» → «Дополнительно» → «Очистить кэш».",
                    "Ilovaning ichki keshini root'siz tozalab bo'lmaydi. Hamma ilovalarda birdaniga joy bo'shatish: "
                    "«Asboblar» → «Qo'shimcha» → «Keshni tozalash»."),

    # unwanted apps wizard
    "wiz.btn": ("Мастер отключения", "Muzlatish ustasi"),
    "wiz.title": ("Поиск и отключение нежелательных приложений", "Keraksiz ilovalarni topish va muzlatish"),
    "wiz.l1": ("Базовый", "Asosiy"),
    "wiz.l2": ("Безопасный", "Xavfsiz"),
    "wiz.l3": ("Средний", "O'rta"),
    "wiz.l4": ("Максимальный", "Maksimal"),
    "wiz.d1": ("Реклама, аналитика и сбор статистики производителя. Отключение не влияет на работу телефона.",
               "Reklama, analitika va ishlab chiqaruvchining statistika yig'ishi. Muzlatish telefon ishiga ta'sir qilmaydi."),
    "wiz.d2": ("Плюс необязательные приложения производителя: погода, советы, магазины приложений, очистители.",
               "Qo'shimcha: ishlab chiqaruvchining majburiy bo'lmagan ilovalari: ob-havo, maslahatlar, ilova "
               "do'konlari, tozalagichlar."),
    "wiz.d3": ("Плюс встроенные браузеры, музыка, видео и игровые центры. Нужны, только если вы ими пользуетесь.",
               "Qo'shimcha: o'rnatilgan brauzerlar, musiqa, video va o'yin markazlari. Faqat ulardan foydalansangiz kerak."),
    "wiz.d4": ("ОСТОРОЖНО: плюс приложения Google и производителя (YouTube, Карты, Фото, Заметки…). Отметки не "
               "ставятся: выберите сами только то, чем точно не пользуетесь.",
               "EHTIYOT BO'LING: qo'shimcha Google va ishlab chiqaruvchi ilovalari (YouTube, Xaritalar, Foto, "
               "Eslatmalar…). Belgi qo'yilmaydi: faqat aniq foydalanmaydiganlaringizni o'zingiz tanlang."),
    "wiz.col": ("Уровень", "Daraja"),
    "wiz.count": ("Отмечено {n} из {total}", "{total} tadan {n} tasi belgilangan"),
    "wiz.none": ("На этом уровне подходящих приложений не найдено.", "Bu darajada mos ilova topilmadi."),
    "wiz.pick": ("Отметьте приложения в списке.", "Ro'yxatdan ilovalarni belgilang."),
    "wiz.go": ("Отключить отмеченные", "Belgilanganlarni muzlatish"),
    "wiz.ask": ("Отключить отмеченные приложения ({n})?", "Belgilangan ilovalar ({n}) muzlatilsinmi?"),
    "wiz.log": ("Мастер отключения", "Muzlatish ustasi"),

    # presets
    "preset.save": ("Сохранить пресет", "Presetni saqlash"),
    "preset.load": ("Загрузить пресет", "Presetni yuklash"),
    "preset.title": ("Пресет", "Preset"),
    "preset.saved": ("Пресет сохранён: отключённых {d}, удалённых {u}.\n{p}",
                     "Preset saqlandi: muzlatilgan {d}, o'chirilgan {u}.\n{p}"),
    "preset.bad": ("Файл не похож на пресет ADB Manager или повреждён.",
                   "Fayl ADB Manager preseti emas yoki buzilgan."),
    "preset.summary": ("Файл: {file}\nОтключить: {d}\nУдалить: {u}", "Fayl: {file}\nMuzlatish: {d}\nO'chirish: {u}"),
    "preset.dis": ("Отключить:", "Muzlatish:"),
    "preset.un": ("Удалить (для пользователя):", "O'chirish (foydalanuvchi uchun):"),
    "preset.help": ("Приложений, которых нет на телефоне, и важных системных приложений это не коснётся. Вернуть: "
                    "вкладки «Отключённые» и «Удалённые».",
                    "Telefonda yo'q ilovalar va muhim tizim ilovalariga tegilmaydi. Qaytarish: «Muzlatilgan» va "
                    "«O'chirilgan» vkladkalari."),
    "preset.step": ("Пресет {i}/{n}", "Preset {i}/{n}"),
    "preset.log": ("Пресет применён: успешно {ok}, нет на телефоне {m}, пропущено важных {c}, ошибок {f}.",
                   "Preset qo'llandi: bajarildi {ok}, telefonda yo'q {m}, muhimlar o'tkazildi {c}, xatolar {f}."),
    "preset.crit": ("Важные системные приложения не тронуты:", "Muhim tizim ilovalariga tegilmadi:"),

    # factory reset
    "tools.freset": ("Сброс телефона:", "Telefonni tiklash:"),
    "freset.btn": ("Сброс до заводских…", "Zavod sozlamalariga…"),
    "freset.title": ("Сброс до заводских настроек", "Zavod sozlamalariga qaytarish"),
    "freset.text": ("Сброс удалит С ТЕЛЕФОНА ВСЁ: фото, видео, контакты, сообщения, приложения, аккаунты и "
                    "настройки. Вернуть их будет нельзя. Сначала сохраните нужные файлы (раздел «Файлы») и "
                    "запомните пароль Google-аккаунта: после сброса телефон его попросит.\n\nБез root программа не "
                    "может сбросить телефон сама: она откроет экран сброса в настройках телефона, а подтвердите "
                    "вы на самом телефоне.",
                    "Tiklash TELEFONDAGI HAMMA NARSANI o'chiradi: foto, video, kontaktlar, xabarlar, ilovalar, "
                    "akkauntlar va sozlamalar. Ularni qaytarib bo'lmaydi. Avval kerakli fayllarni saqlang («Fayllar» "
                    "bo'limi) va Google akkaunti parolini eslab qoling: tiklashdan keyin telefon uni so'raydi.\n\n"
                    "Root'siz dastur telefonni o'zi tiklay olmaydi: telefon sozlamalaridagi tiklash ekranini ochadi, "
                    "tasdiqlashni esa telefonning o'zida qilasiz."),
    "freset.type": ("Чтобы продолжить, введите слово {word}:", "Davom etish uchun {word} so'zini kiriting:"),
    "freset.go": ("Открыть экран сброса", "Tiklash ekranini ochish"),
    "freset.opened": ("Открыто окно сброса до заводских настроек.", "Zavod sozlamalariga qaytarish oynasi ochildi."),
    "freset.log": ("Сброс до заводских: экран на телефоне ({how})", "Zavod sozlamalari: telefondagi ekran ({how})"),
    "freset.where": ("На телефоне открыты настройки. Дальше на самом телефоне: «Настройки» → «Система» → «Сброс» → "
                     "«Удалить все данные». Названия пунктов зависят от марки (например, «О телефоне» → «Сброс "
                     "настроек» или «Общие настройки» → «Сброс»).",
                     "Telefonda sozlamalar ochildi. Keyin telefonning o'zida: «Sozlamalar» → «Tizim» → «Tiklash» → "
                     "«Barcha ma'lumotlarni o'chirish». Bandlar nomi markaga qarab farq qiladi (masalan, «Telefon "
                     "haqida» → «Sozlamalarni tiklash» yoki «Umumiy sozlamalar» → «Tiklash»)."),
    "freset.main": ("Экран сброса на этом телефоне не найден, открыт главный экран настроек. Найдите пункт «Сброс» "
                    "через поиск в настройках.",
                    "Bu telefonda tiklash ekrani topilmadi, sozlamalarning asosiy ekrani ochildi. «Tiklash» bandini "
                    "sozlamalardagi qidiruv orqali toping."),

    # processes
    "tab.procs": ("Процессы", "Jarayonlar"),
    "col.proc": ("Процесс", "Jarayon"),
    "col.pid": ("PID", "PID"),
    "col.mem": ("Память", "Xotira"),
    "col.user": ("Владелец", "Egasi"),
    "proc.guser": ("Пользовательские", "Foydalanuvchi"),
    "proc.gsys": ("Системные", "Tizim"),
    "proc.stop": ("Остановить", "To'xtatish"),
    "proc.title": ("Остановка", "To'xtatish"),
    "proc.help": ("Остановка закрывает приложение (am force-stop), данные не удаляются. Приложение может "
                  "запуститься снова само.",
                  "To'xtatish ilovani yopadi (am force-stop), ma'lumotlar o'chmaydi. Ilova o'zi qayta ishga "
                  "tushishi mumkin."),
    "proc.native": ("системный процесс без пакета: без root остановить нельзя",
                    "paketsiz tizim jarayoni: root'siz to'xtatib bo'lmaydi"),
    "proc.crit": ("важен для работы телефона: остановка запрещена", "telefon ishlashi uchun muhim: to'xtatish taqiqlangan"),
    "proc.pick": ("Выберите процессы в списке.", "Ro'yxatdan jarayonlarni tanlang."),
    "proc.skipped": ("Эти процессы не будут остановлены:", "Bu jarayonlar to'xtatilmaydi:"),
    "proc.ask": ("Остановить приложения ({n})?", "Ilovalar ({n}) to'xtatilsinmi?"),
    "proc.sys_title": ("ВНИМАНИЕ: системные приложения", "DIQQAT: tizim ilovalari"),
    "proc.sys_text": ("Среди них есть системные приложения. Их остановка может сбросить уведомления, будильники или "
                      "связь, пока они не запустятся снова. Продолжить?",
                      "Ular orasida tizim ilovalari bor. Ularni to'xtatish qayta ishga tushguncha bildirishnomalar, "
                      "budilniklar yoki aloqani buzishi mumkin. Davom etasizmi?"),

    # this program's cache (Settings)
    "set.cache": ("Кэш", "Kesh"),
    "own.dir": ("Папка: {p}", "Papka: {p}"),
    "own.help": ("Кэш программы: временные файлы самого ADB Manager на этом компьютере. Телефон это не затрагивает.",
                 "Dastur keshi: ADB Manager'ning shu kompyuterdagi vaqtinchalik fayllari. Telefonga tegilmaydi."),
    "own.images": ("Изображения", "Rasmlar"),
    "own.icons": ("Значки приложений", "Ilova belgilari"),
    "own.log": ("Журнал действий", "Amallar jurnali"),
    "own.update": ("Загрузки обновлений", "Yangilanish yuklamalari"),
    "own.total": ("Всего: {n}", "Jami: {n}"),
    "own.clear": ("Очистить кэш программы", "Dastur keshini tozalash"),
    "own.title": ("Кэш программы", "Dastur keshi"),
    "own.ask": ("Удалить кэш программы и очистить журнал действий?\n\nНастройки и история Wi‑Fi останутся. "
                "Незавершённую загрузку обновления придётся начать заново.",
                "Dastur keshi o'chirilsin va amallar jurnali tozalansinmi?\n\nSozlamalar va Wi‑Fi tarixi qoladi. "
                "Tugallanmagan yangilanish yuklamasini qaytadan boshlashga to'g'ri keladi."),
    "own.done": ("Освобождено: {n}.", "Bo'shatildi: {n}."),
    "own.logged": ("Кэш программы очищен, освобождено {n}.", "Dastur keshi tozalandi, {n} bo'shatildi."),

    # device picture (overview) and the helper app (app icons)
    "img.none": ("Изображение не найдено", "Rasm topilmadi"),
    "img.offline": ("Нет изображения: нет подключения к интернету", "Rasm yo'q: internetga ulanish yo'q"),
    "img.error": ("Нет изображения: сервер не ответил, попробуйте позже", "Rasm yo'q: server javob bermadi, keyinroq urinib ko'ring"),
    "helper.install": ("Установка помощника значков (ADB Helper)", "Belgilar yordamchisini (ADB Helper) o'rnatish"),
    "helper.fail": ("Помощник значков: попытка {n} не удалась ({why})", "Belgilar yordamchisi: {n}-urinish bo'lmadi ({why})"),
    "helper.title": ("Значки приложений недоступны", "Ilova belgilari mavjud emas"),
    "helper.missing": ("Не найден файл помощника adb-helper.apk. Переустановите программу установщиком adb-manager-setup.exe или возьмите файл из архива adb-manager-windows.zip (папка helper) на странице релизов GitHub.", "Yordamchi fayl adb-helper.apk topilmadi. Dasturni adb-manager-setup.exe bilan qayta o'rnating yoki faylni GitHub release sahifasidagi adb-manager-windows.zip arxividan (helper papkasi) oling."),
    "helper.text": ("Значки и названия приложений показывает маленькое приложение ADB Helper на телефоне. "
                    "Установить его вручную:\n1. Скопируйте adb-helper.apk из папки\n{p}\nна телефон.\n"
                    "2. Разрешите установку из неизвестных источников.\n3. Откройте файл на телефоне и установите.\n\n"
                    "Список приложений работает и без значков.",
                    "Ilova belgilari va nomlarini telefondagi kichik ADB Helper ilovasi ko'rsatadi. "
                    "Uni qo'lda o'rnatish:\n1. adb-helper.apk faylini\n{p}\npapkasidan telefonga nusxalang.\n"
                    "2. Noma'lum manbalardan o'rnatishga ruxsat bering.\n3. Telefonda faylni oching va o'rnating.\n\n"
                    "Ilovalar ro'yxati belgilarsiz ham ishlaydi."),

    # screen mirroring
    "mirror.btn": ("Управление с ПК", "Kompyuterdan boshqarish"),
    "mirror.about": ("Экран телефона в окне на компьютере, управление мышью и клавиатурой (программа scrcpy).",
                     "Telefon ekrani kompyuterdagi oynada, sichqoncha va klaviatura bilan boshqarish (scrcpy dasturi)."),
    "mirror.none": ("«Управление с ПК» недоступно: не найдена программа scrcpy. Положите scrcpy в папку программы "
                    "или добавьте в PATH, затем перезапустите программу.",
                    "«Kompyuterdan boshqarish» ishlamaydi: scrcpy dasturi topilmadi. scrcpy'ni dastur papkasiga "
                    "qo'ying yoki PATH'ga qo'shing, so'ng dasturni qayta ishga tushiring."),
    "scrcpy.started": ("Запущен scrcpy.", "scrcpy ishga tushirildi."),

    # terminal
    "find": ("Найти", "Topish"),
    "run": ("Выполнить", "Bajarish"),
    "copy": ("Копировать", "Nusxalash"),
    "clear": ("Очистить", "Tozalash"),
    "start": ("Старт", "Boshlash"),
    "stop": ("Стоп", "To'xtatish"),
    "quick": ("Быстрые команды:", "Tezkor buyruqlar:"),
    "quick.title": ("Быстрые команды", "Tezkor buyruqlar"),
    "quick.help": ("Введите команду в поле внизу, затем нажмите «+».", "Pastdagi maydonga buyruq yozing, so'ng «+» ni bosing."),
    "fb.none": ("— Fastboot недоступен: положите fastboot в папку программы или добавьте в PATH.",
                "— Fastboot ishlamaydi: fastboot'ni dastur papkasiga qo'ying yoki PATH'ga qo'shing."),
    "mode.shell": ("Команда выполняется в оболочке телефона (adb shell).", "Buyruq telefon qobig'ida bajariladi (adb shell)."),
    "mode.logcat": ("Журнал телефона. В поле можно указать фильтр, например *:E. «Старт» / «Стоп».",
                    "Telefon jurnali. Maydonga filtr yozish mumkin, masalan *:E. «Boshlash» / «To'xtatish»."),
    "mode.fastboot": ("Команды fastboot, телефон должен быть в режиме Bootloader. Пример: devices",
                      "fastboot buyruqlari, telefon Bootloader rejimida bo'lishi kerak. Misol: devices"),
    "fb.ask": ("Команда «{cmd}» меняет разделы или загрузчик телефона.\n\nОшибка может сделать телефон "
               "незагружаемым. Выполнить?",
               "«{cmd}» buyrug'i telefon bo'limlari yoki yuklovchisini o'zgartiradi.\n\nXato telefonni yuklanmaydigan "
               "qilib qo'yishi mumkin. Bajarilsinmi?"),
    "console.log": ("Консоль ({mode}): {cmd}", "Konsol ({mode}): {cmd}"),
    "act.timeout": ("Телефон не ответил вовремя. Проверьте подключение и попробуйте ещё раз.",
                    "Telefon o'z vaqtida javob bermadi. Ulanishni tekshirib, qayta urinib ko'ring."),
    "timeout": ("Команда не завершилась за отведённое время и была прервана. Непрерывные команды (top, logcat, ping "
                "без -c) здесь не поддерживаются; для журнала используйте режим LogCat.",
                "Buyruq belgilangan vaqtda tugamadi va to'xtatildi. Uzluksiz buyruqlar (top, logcat, -c'siz ping) bu "
                "yerda ishlamaydi; jurnal uchun LogCat rejimidan foydalaning."),
    "empty": ("(пусто)", "(bo'sh)"),
    "cmd.failed": ("[команда завершилась с ошибкой]", "[buyruq xato bilan tugadi]"),
    "busy.cmd": ("{cmd} (до {s} с)", "{cmd} ({s} s gacha)"),
    "logcat.fail": ("Не удалось запустить logcat: {e}", "logcat ishga tushmadi: {e}"),
    "logcat.started": ("LogCat запущен.", "LogCat ishga tushdi."),
    "logcat.filter": (" Фильтр: {f}", " Filtr: {f}"),
    "logcat.stopped": ("— LogCat остановлен.", "— LogCat to'xtatildi."),
    "notfound": ("«{q}» не найдено.", "«{q}» topilmadi."),

    # settings
    "set.general": ("Общие", "Umumiy"),
    "set.look": ("Внешний вид", "Ko'rinish"),
    "set.adb": ("ADB", "ADB"),
    "set.about": ("О программе", "Dastur haqida"),
    "lang": ("Язык:", "Til:"),
    "theme": ("Тема:", "Mavzu:"),
    "theme.light": ("Светлая", "Yorug'"),
    "theme.dark": ("Тёмная", "Qorong'i"),
    "theme.system": ("Системная", "Tizimdagi"),
    "accent": ("Цвет акцента:", "Asosiy rang:"),
    "auto_update": ("Проверять обновления при запуске", "Ishga tushganda yangilanishni tekshirish"),
    "check_now": ("Проверить сейчас", "Hozir tekshirish"),
    "font": ("Размер шрифта:", "Shrift o'lchami:"),
    "alpha": ("Прозрачность окна, %:", "Oyna shaffofligi, %:"),
    "quiet": ("Тихий режим (меньше подтверждений)", "Jim rejim (kamroq tasdiq)"),
    "quiet.help": ("Обычные приложения удаляются, отключаются и останавливаются без вопроса. Важные системные "
                   "приложения и перезагрузка всегда требуют подтверждения.",
                   "Oddiy ilovalar so'ramasdan o'chiriladi, muzlatiladi va to'xtatiladi. Muhim tizim ilovalari va "
                   "qayta yuklash doim tasdiq so'raydi."),
    "adb.src": ("adb:", "adb:"),
    "adb.folder": ("из папки программы", "dastur papkasidan"),
    "adb.path": ("системный (PATH)", "tizimdagi (PATH)"),
    "kill_adb": ("Останавливать adb при выходе", "Chiqishda adb'ni to'xtatish"),
    "save": ("Сохранить", "Saqlash"),
    "reset.btn": ("Сброс", "Asliga qaytarish"),
    "reset.ask": ("Вернуть все настройки к исходным?\n\nИстория Wi‑Fi и быстрые команды останутся.",
                  "Hamma sozlamalar asliga qaytarilsinmi?\n\nWi‑Fi tarixi va tezkor buyruqlar qoladi."),
    "saved": ("Настройки сохранены.", "Sozlamalar saqlandi."),
    "adb.log": ("adb: {p}", "adb: {p}"),
    "adb.path_missing": ("adb в PATH не найден, используется adb из папки программы.",
                         "PATH'da adb topilmadi, dastur papkasidagi adb ishlatiladi."),
    "save.fail": ("Не удалось сохранить настройки: {e}", "Sozlamalarni saqlab bo'lmadi: {e}"),
    "about.desc": ("Управление приложениями Android через adb. Без root.",
                   "Android ilovalarini adb orqali boshqarish. Root kerak emas."),
    "about.license": ("Лицензия: MIT. Все функции бесплатны и открыты.", "Litsenziya: MIT. Barcha funksiyalar bepul va ochiq."),

    # updates
    "parts.title": ("Нужна переустановка", "Qayta o'rnatish kerak"),
    "parts.text": ("Не хватает файлов: {parts}. Без них не работают трансляция экрана и значки приложений.\n\n"
                   "Скачать и запустить установщик этой версии? Настройки сохранятся, программа закроется.",
                   "Fayllar yetishmaydi: {parts}. Ularsiz ekran translyatsiyasi va ilova belgilari ishlamaydi.\n\n"
                   "Shu versiya o'rnatuvchisini yuklab, ishga tushiraymi? Sozlamalar saqlanadi, dastur yopiladi."),
    "parts.busy": ("Загрузка установщика", "O'rnatuvchi yuklanmoqda"),
    "parts.log": ("Запущен установщик версии {v}", "{v} versiya o'rnatuvchisi ishga tushirildi"),
    "upd.title": ("Обновления", "Yangilanishlar"),
    "upd.latest": ("У вас последняя версия ({v}).", "Sizda eng so'nggi versiya ({v})."),
    "upd.offline": ("Нет соединения с интернетом. Проверьте подключение и попробуйте снова.",
                    "Internet aloqasi yo'q. Ulanishni tekshirib, qayta urinib ko'ring."),
    "upd.error": ("Не удалось получить список версий с GitHub (ошибка сервера или релизов пока нет). Попробуйте позже.",
                  "GitHub'dan versiyalar ro'yxatini olib bo'lmadi (server xatosi yoki hali release yo'q). Keyinroq "
                  "urinib ko'ring."),
    "upd.busy": ("Проверка обновлений", "Yangilanishlarni tekshirish"),
    "upd.offer.title": ("Обновление", "Yangilanish"),
    "upd.offer": ("Доступна новая версия {new} (у вас {v}).\n\nОбновить сейчас?",
                  "Yangi versiya {new} mavjud (sizda {v}).\n\nHozir yangilansinmi?"),
    "upd.log": ("Обновление до {v}", "{v} versiyasiga yangilash"),
    "upd.download": ("Загрузка обновления", "Yangilanish yuklanmoqda"),
    "upd.nomanifest": ("Манифест обновления не найден, загружается весь файл.",
                       "Yangilanish manifesti topilmadi, butun fayl yuklanadi."),
    "upd.net": ("Ошибка: нет соединения с GitHub или загрузка прервалась. Попробуйте ещё раз: загрузка продолжится "
                "с места остановки. ({e})",
                "Xato: GitHub bilan aloqa yo'q yoki yuklash uzildi. Qayta urinib ko'ring: yuklash to'xtagan joyidan "
                "davom etadi. ({e})"),
    "upd.got": ("Загружено {got:.1f} МБ из {size:.1f} МБ (сэкономлено {saved:.1f} МБ).",
                "{size:.1f} MB dan {got:.1f} MB yuklandi ({saved:.1f} MB tejaldi)."),
    "upd.untrusted": ("Недоверенный адрес обновления: {u}", "Ishonchsiz yangilanish manzili: {u}"),
    "upd.badmanifest": ("Повреждённый манифест обновления", "Yangilanish manifesti buzilgan"),
    "upd.badpart": ("Загруженная часть обновления повреждена, попробуйте ещё раз",
                    "Yangilanishning yuklangan qismi buzilgan, qayta urinib ko'ring"),
    "upd.badsum": ("Собранный файл не совпадает с контрольной суммой, обновление не установлено",
                   "Yig'ilgan fayl nazorat summasiga mos emas, yangilanish o'rnatilmadi"),
    "upd.replace": ("Не удалось заменить файл программы ({e}). Проверьте свободное место и права на папку {d} или "
                    "переместите программу в другую папку.",
                    "Dastur faylini almashtirib bo'lmadi ({e}). Bo'sh joyni va {d} papkasiga huquqlarni tekshiring "
                    "yoki dasturni boshqa papkaga ko'chiring."),
    "upd.selftest": ("Новая версия не запустилась, оставлена текущая версия",
                     "Yangi versiya ishga tushmadi, joriy versiya qoldirildi"),
    "whatsnew.title": ("Что нового в версии {v}", "{v} versiyasida nima yangi"),

    # adbcore
    "core.adb": ("Ошибка adb: {e}", "Xato (adb): {e}"),
    "core.apk_missing": ("APK не найден", "APK topilmadi"),
    "core.no_scrcpy": ("scrcpy не найден", "scrcpy topilmadi"),
    "core.scrcpy_fail": ("Не удалось запустить scrcpy: {e}", "scrcpy ishga tushmadi: {e}"),
    "core.no_fastboot": ("fastboot не найден", "fastboot topilmadi"),
    "core.bad_cmd": ("Ошибка в команде: {e}", "Buyruqda xato: {e}"),
    "core.bad_addr": ("Неверный адрес. Пример: 192.168.1.5 или 192.168.1.5:5555",
                      "Noto'g'ri manzil. Misol: 192.168.1.5 yoki 192.168.1.5:5555"),
    "prop.model": ("Модель", "Model"),
    "prop.maker": ("Производитель", "Ishlab chiqaruvchi"),
    "prop.serial": ("Серийный номер", "Seriya raqami"),
    "prop.cpu": ("CPU", "CPU"),
    "prop.abi": ("ABI", "ABI"),
    "prop.android": ("Android", "Android"),
    "prop.sdk": ("SDK", "SDK"),
    "prop.rom": ("ROM", "ROM"),

    # app names that are words, not brands (adbcore.NAMES holds the brands)
    "pkg:android": ("Система Android", "Android tizimi"),
    "pkg:com.android.systemui": ("Системный интерфейс", "Tizim interfeysi"),
    "pkg:com.android.settings": ("Настройки", "Sozlamalar"),
    "pkg:com.android.phone": ("Телефон", "Telefon"),
    "pkg:com.android.vending": ("Play Маркет", "Play Market"),
    "pkg:com.google.android.gms": ("Сервисы Google Play", "Google Play xizmatlari"),
    "pkg:com.google.android.gsf": ("Сервисы Google", "Google xizmatlari"),
    "pkg:com.google.android.apps.maps": ("Карты", "Xaritalar"),
    "pkg:com.google.android.apps.photos": ("Google Фото", "Google Foto"),
    "pkg:com.google.android.apps.docs": ("Google Диск", "Google Disk"),
    "pkg:com.google.android.calendar": ("Google Календарь", "Google Taqvim"),
    "pkg:com.google.android.dialer": ("Телефон Google", "Google Telefon"),
    "pkg:com.google.android.apps.messaging": ("Сообщения", "Xabarlar"),
    "pkg:com.android.inputmethod.latin": ("Клавиатура", "Klaviatura"),
    "pkg:com.android.providers.telephony": ("Хранилище телефонии", "Telefoniya ombori"),
    "pkg:com.android.providers.media": ("Хранилище медиа", "Media ombori"),
    "pkg:ru.sberbankmobile": ("СберБанк", "SberBank"),
    "pkg:com.yandex.browser": ("Яндекс Браузер", "Yandex Brauzer"),
    "pkg:ru.yandex.searchplugin": ("Яндекс", "Yandex"),
    "pkg:com.vkontakte.android": ("ВКонтакте", "VKontakte"),
    "pkg:com.miui.weather2": ("Погода MIUI", "MIUI Ob-havo"),
    "pkg:com.miui.videoplayer": ("Видео MIUI", "MIUI Video"),
}


def t(key, **kw):
    s = T[key][LANG == "uz"]
    return s.format(**kw) if kw else s
