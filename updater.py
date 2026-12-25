"""Delta update for the one-file exe: download only the chunks the installed exe lacks.

The release carries adb-manager.exe and adb-manager.exe.json (manifest: size, sha256 and
content-defined chunks of the new exe). The client chunks its own exe the same way, reuses
every chunk it already has, fetches the rest with HTTP Range requests, checks every chunk and
the whole file with SHA-256, swaps the exe and rolls back if the new one fails its self-test.
CLI for CI:  python updater.py manifest dist/adb-manager.exe dist/adb-manager.exe.json
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request

from i18n import t

# shortcut: authenticity = HTTPS from GitHub hosts + SHA-256 in the manifest; no code signature
# (stdlib has no public-key crypto), add Authenticode signing if a certificate becomes available
HOSTS = {"github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"}
FULL_RATIO = 0.7  # need more than this share of the file: fetch it in one go
MASK, MIN, MAX = (1 << 13) - 1, 2048, 65536  # ~8 KB average chunk
GEAR = [int.from_bytes(hashlib.sha256(bytes([i])).digest()[:4], "little") for i in range(256)]
WHATS_NEW = {  # version: {language: text}, shown once after an update
    "2.3.0": {"ru": "• ADB Helper на телефоне: новый вид и раздел «Приложения»: размер, давно не открытые, системные, кому разрешены камера, микрофон, место и SMS.\n"
                    "• «Приложения» на компьютере: размер, кэш, даты, источник и сортировка. Список сам обновляется и показывает отмеченное на телефоне.\n"
                    "• «Разрешения»: забрать камеру, микрофон и другое сразу у многих приложений, вернуть можно в «Журнале».\n"
                    "• «Камера»: телефон запоминает компьютер и больше не просит код. Приближение, яркость, фиксация фокуса, кнопки в уведомлении телефона.",
              "uz": "• Telefondagi ADB Helper: yangi ko'rinish va «Ilovalar» bo'limi: hajmi, ko'pdan beri ochilmaganlari, tizim ilovalari, kamera, mikrofon, joylashuv va SMS kimga ruxsat etilgani.\n"
                    "• Kompyuterdagi «Ilovalar»: hajm, kesh, sanalar, manba va saralash. Ro'yxat o'zi yangilanadi va telefonda belgilanganlarni ko'rsatadi.\n"
                    "• «Ruxsatlar»: kamera, mikrofon va boshqasini birdaniga ko'p ilovadan olish, «Jurnal»dan qaytarish mumkin.\n"
                    "• «Kamera»: telefon kompyuterni eslab qoladi va kod so'ramaydi. Yaqinlashtirish, yorug'lik, fokusni qotirish, telefon bildirishnomasidagi tugmalar."},
    "2.2.0": {"ru": "• Новый раздел «Камера»: телефон вместо веб-камеры и микрофона в Zoom, Teams, Telegram и браузере (Windows 11, Android 12 и новее).\n"
                    "• Подключение по USB, QR или Wi‑Fi с кодом. Камеру и микрофон Windows программа установит одной кнопкой, с вашего согласия.\n"
                    "• Передняя и задняя камера, 720p и 1080p, микрофон, зеркало, фонарик: управление с компьютера и с телефона, прямо во время передачи.",
              "uz": "• Yangi «Kamera» bo'limi: telefon Zoom, Teams, Telegram va brauzerda veb-kamera va mikrofon o'rnida (Windows 11, Android 12 va undan yuqori).\n"
                    "• USB, QR yoki kod bilan Wi‑Fi orqali ulanadi. Windows kamerasi va mikrofonini dastur bitta tugma bilan, sizning roziligingiz bilan o'rnatadi.\n"
                    "• Old va orqa kamera, 720p va 1080p, mikrofon, ko'zgu, chiroq: uzatish paytida ham kompyuterdan, ham telefondan boshqariladi."},
    "2.1.0": {"ru": "• «Настройки → Компоненты»: scrcpy, adb и список лишних приложений обновляются одной кнопкой, без переустановки программы.\n"
                    "• «Трансляция экрана»: клавиатура для всех языков, можно писать на русском, казахском, узбекском.\n"
                    "• Ярлык приложения телефона на рабочем столе компьютера («Приложения», правая кнопка).\n"
                    "• Знакомый телефон сам подключается по Wi‑Fi, даже если порт изменился.\n"
                    "• Если телефон (Xiaomi, Oppo и другие) блокирует мышь и клавиатуру, программа подскажет, что включить.\n"
                    "• Android 17 запрещает удалять системные приложения: теперь они отключаются.",
              "uz": "• «Sozlamalar → Komponentlar»: scrcpy, adb va keraksiz ilovalar ro'yxati bitta tugma bilan yangilanadi, dasturni qayta o'rnatish shart emas.\n"
                    "• «Ekran translyatsiyasi»: barcha tillar uchun klaviatura, rus, qozoq, o'zbek tillarida yozsa bo'ladi.\n"
                    "• Telefon ilovasi uchun kompyuter ish stolida yorliq («Ilovalar», o'ng tugma).\n"
                    "• Tanish telefon Wi‑Fi orqali o'zi ulanadi, porti o'zgargan bo'lsa ham.\n"
                    "• Telefon (Xiaomi, Oppo va boshqalar) sichqoncha va klaviaturani bloklasa, dastur nimani yoqishni aytadi.\n"
                    "• Android 17 tizim ilovalarini o'chirishni taqiqlaydi: endi ular muzlatiladi."},
    "2.0.0": {"ru": "• Новый вид в стиле Windows 11: светлая и тёмная темы, всё на своих местах.\n"
                    "• «Действия с телефоном»: включить и выключить экран, перезагрузить, выключить телефон.\n"
                    "• «Перенос телефона»: приложения, фото, документы, музыка и контакты со старого телефона на новый. Контакты, SMS и звонки можно сохранить на компьютер.\n"
                    "• «Лишние приложения»: что это за приложение, можно ли его убрать, и отметка всех безопасных одной кнопкой.\n"
                    "• Приложение телефона в отдельном окне на компьютере (Android 10 и новее).\n"
                    "• Сценарии из нескольких шагов, действия сразу на нескольких телефонах, живые графики в «Диагностике».",
              "uz": "• Windows 11 uslubidagi yangi ko'rinish: yorug' va qorong'i mavzu, hammasi o'z joyida.\n"
                    "• «Telefon amallari»: ekranni yoqish va o'chirish, qayta yuklash, telefonni o'chirish.\n"
                    "• «Telefonni ko'chirish»: ilovalar, rasmlar, hujjatlar, musiqa va kontaktlar eski telefondan yangisiga. Kontakt, SMS va qo'ng'iroqlarni kompyuterga saqlash mumkin.\n"
                    "• «Keraksiz ilovalar»: bu qanday ilova, olib tashlasa bo'ladimi, va barcha xavfsizlarini bitta tugma bilan belgilash.\n"
                    "• Telefon ilovasi kompyuterda alohida oynada (Android 10 va yangiroq).\n"
                    "• Bir necha qadamli ssenariylar, birdaniga bir nechta telefonda amallar, «Diagnostika»da jonli grafiklar."},
    "1.10.0": {"ru": "• Новое: «Перейти на Wi‑Fi» одной кнопкой (USB → беспроводное подключение, кабель можно отсоединить).\n"
                     "• «Неиспользуемые приложения»: находит давно не открывавшиеся приложения — их можно удалить.\n"
                     "• «Трансляция экрана»: настройки scrcpy (разрешение, кадры/с, битрейт, гашение экрана и др.).\n"
                     "• «Сброс» теперь пошаговый с защитой FRP: сначала удаление Google-аккаунтов, затем сброс — чтобы после сброса телефон не заблокировался.\n"
                     "• Обновлён вид: тёмная/светлая тема, боковая панель вместо отдельных окон, меню «Действия»/«Ещё» в списках приложений и процессов. «Очистить все кэши» убирает больше мусора.",
               "uz": "• Yangi: «Перейти на Wi‑Fi» bir tugma bilan (USB → simsiz ulanish, kabelni uzsa bo'ladi).\n"
                     "• «Неиспользуемые приложения»: ancha ochilmagan ilovalarni topadi — ularni o'chirsa bo'ladi.\n"
                     "• «Трансляция экрана»: scrcpy sozlamalari (o'lcham, kadr/s, bitreyt, ekranni o'chirish va h.k.).\n"
                     "• «Сброс» endi bosqichli, FRP himoyasi bilan: avval Google akkauntlarni o'chirish, keyin reset — tiklashdan keyin telefon bloklanmasligi uchun.\n"
                     "• Yangi ko'rinish: tema, alohida oynalar o'rniga yon panel, ilova/jarayon ro'yxatlarida «Действия»/«Ещё» menyulari. «Barcha keshlarni tozalash» ko'proq keraksizni tozalaydi."},
    "1.9.0": {"ru": "• Значки приложений берутся без установки помощника и без окна на телефоне; «Обновить данные» снова их запрашивает.\n"
                    "• Если фото модели нет, в рамке телефона виден его экран (нажмите, чтобы обновить). Циклы батареи читаются из большего числа источников.\n"
                    "• Новое: «Диагностика» (проверка телефона, монитор, ускорение, тест экрана, отчёт), анализ памяти, копия фото и видео, блокировка рекламы (DNS), текст на телефон.\n"
                    "• Разрешения и фон приложений, история действий с отменой, копия APK перед удалением, XAPK/APKS, установка из папки и перетаскиванием, Wi‑Fi по QR.",
              "uz": "• Ilova ikonkalari yordamchi o'rnatilmasdan va telefonda oyna ochilmasdan olinadi; «Ma'lumotlarni yangilash» ularni qayta so'raydi.\n"
                    "• Model rasmi bo'lmasa, telefon ramkasida uning ekrani ko'rinadi (yangilash uchun bosing). Batareya sikli ko'proq manbadan o'qiladi.\n"
                    "• Yangi: «Diagnostika» (telefon tekshiruvi, monitor, tezlashtirish, ekran testi, hisobot), xotira tahlili, rasm va video zaxirasi, reklamani bloklash (DNS), telefonga matn.\n"
                    "• Ilova ruxsatlari va fon cheklovi, qaytariladigan amallar tarixi, o'chirishdan oldin APK nusxasi, XAPK/APKS, papkadan va sudrab o'rnatish, QR bilan Wi‑Fi."},
    "1.8.2": {"ru": "• Значки и названия приложений больше не пропадают: помощник на телефоне доделывает работу до конца, а последние значки сохраняются и показываются сразу при запуске.",
              "uz": "• Ilova ikonkalari va nomlari endi yo'qolmaydi: telefondagi yordamchi ishni oxirigacha bajaradi, oxirgi ikonkalar saqlanib, dastur ochilganda darhol ko'rinadi."},
    "1.8.1": {"ru": "• «Процессы»: названия и значки приложений, как в списке «Приложения»; пакет показан отдельным столбцом. Пользовательские и системные — отдельными группами.\n"
                    "• Безопасность: проверка данных от телефона, подтверждение опасных команд в терминале, проверка установщика по SHA-256, закреплённые версии сборочных инструментов.",
              "uz": "• «Процессы»: ilova nomlari va ikonkalari «Приложения» dagidek; paket alohida ustunda. Foydalanuvchi va tizim ilovalari alohida guruhlarda.\n"
                    "• Xavfsizlik: telefondan kelgan ma'lumot tekshiriladi, terminalda xavfli buyruqlar tasdiqlanadi, o'rnatuvchi SHA-256 bilan tekshiriladi, build vositalari versiyasi qotirilgan."},
    "1.8.0": {"ru": "• Обычные приложения теперь удаляются полностью (с данными); системные по-прежнему скрываются и возвращаются через «Удалённые» → «Восстановить».\n"
                    "• «Подозрительные»: список приложений с причинами (не из магазина, служба специальных возможностей, чтение уведомлений, странное имя). Сами ничего не удаляются.\n"
                    "• «Процессы»: кнопка «Удалить». Кнопки действий и пресетов — вверху списка приложений, «Колонки» убраны (Версия и Состояние всегда видны).\n"
                    "• «Перезагрузка» — меню под кнопкой. Исправлена ошибка «Подробнее» о батарее.",
              "uz": "• Oddiy ilovalar endi to'liq (ma'lumoti bilan) o'chadi; tizim ilovalari avvalgidek yashiriladi va «Удалённые» → «Восстановить» orqali qaytadi.\n"
                    "• «Подозрительные»: sabablari bilan ilovalar ro'yxati (do'kondan emas, maxsus imkoniyatlar xizmati, bildirishnomalarni o'qish, g'alati nom). O'zi hech narsa o'chirmaydi.\n"
                    "• «Процессы»: «Удалить» tugmasi. Amal va preset tugmalari ro'yxat tepasida, «Колонки» olib tashlandi (Версия va Состояние doim ko'rinadi).\n"
                    "• «Перезагрузка» tugma tagidagi menyu. Batareya «Подробнее» xatosi tuzatildi."},
    "1.7.0": {"ru": "• Wi‑Fi: кнопка «Сопряжение» (adb pair, Android 11+: IP:порт и код с телефона).\n"
                    "• Кнопка «Перезапустить adb» для зависшего состояния «не в сети».",
              "uz": "• Wi‑Fi: «Juftlash» tugmasi (adb pair, Android 11+: telefondagi IP:port va kod).\n"
                    "• Qotib qolgan «tarmoqda emas» holati uchun «adb ni qayta ishga tushirish» tugmasi."},
    "1.6.1": {"ru": "• Батарея «Подробнее»: циклы зарядки и состояние (ASOH) теперь читаются и из dumpsys battery и uevent, а не только из sysfs.",
              "uz": "• Batareya \"Подробнее\": zaryad sikllari va holati (ASOH) endi dumpsys battery va uevent'dan ham o'qiladi, faqat sysfs'dan emas."},
    "1.6.0": {"ru": "• Новый вид: скруглённые карточки, кнопки и активный пункт меню (светлая и тёмная темы).\n"
                    "• Обзор: значки на быстрых кнопках, подсказка, когда действий ещё нет.\n"
                    "• Трансляция экрана: статус scrcpy, подсказки по управлению и картинка.\n"
                    "• Файлы: шире список папок. Настройки: рисунок робота в широком окне.",
              "uz": "• Yangi ko'rinish: yumaloq kartalar, tugmalar va faol menyu bandi (yorug' va qorong'i mavzu).\n"
                    "• Umumiy ko'rinish: tezkor tugmalarda belgilar, amallar yo'qligida matn.\n"
                    "• Ekran translyatsiyasi: scrcpy holati, boshqarish yo'riqnomasi va rasm.\n"
                    "• Fayllar: papkalar ro'yxati kengroq. Sozlamalar: keng oynada robot rasmi."},
    "1.5.0": {"ru": "• Обзор: полное название телефона (например, Samsung Galaxy S25 FE), «Перезагрузка» с выбором режима, «Подробнее» о батарее.\n"
                    "• Приложения: крупный список со значками, кнопка «Процессы», выбор колонок и цветная подсказка.\n"
                    "• Файлы: удаление с подтверждением.\n"
                    "• Терминал: команды adb (adb devices, adb shell …, adb logcat).\n"
                    "• Windows 11: заголовок окна в цветах программы.\n"
                    "• Значки приложений больше не пропадают после одной неудачи.",
              "uz": "• Umumiy ko'rinish: telefonning to'liq nomi (masalan Samsung Galaxy S25 FE), rejim tanlanadigan qayta yuklash, batareya haqida batafsil.\n"
                    "• Ilovalar: ikonkali yirik ro'yxat, \"Процессы\" tugmasi, ustunlarni tanlash va rangli legenda.\n"
                    "• Fayllar: tasdiq bilan o'chirish.\n"
                    "• Terminal: adb buyruqlari (adb devices, adb shell …, adb logcat).\n"
                    "• Windows 11: oyna sarlavhasi dastur ranglarida.\n"
                    "• Ilova ikonkalari bitta muvaffaqiyatsizlikdan keyin yo'qolmaydi."},
    "1.4.1": {"ru": "• Приложения: значки больше не пропадают после одной неудачной попытки: помощник повторяется сам, а «Обновить данные» запрашивает значки заново.\n"
                    "• Причина неудачи значков записывается в журнал.",
              "uz": "• Ilovalar: bitta muvaffaqiyatsiz urinishdan keyin ikonkalar endi yo'qolmaydi: yordamchi o'zi qayta uriniladi, \"Обновить данные\" ikonkalarni qayta so'raydi.\n"
                    "• Ikonkalar kelmaganining sababi jurnalga yoziladi."},
    "1.4.0": {"ru": "• Телефон находится автоматически: подключили или отключили кабель, список обновился сам.\n"
                    "• Окно ожидания, пока собираются названия и значки приложений (до 60 с, можно продолжить без них).\n"
                    "• Приложения: значки и шрифт крупнее.\n"
                    "• Обзор: кнопка «Очистить все кеши» и отчёт, сколько места освободилось.\n"
                    "• Фото телефона: поиск также в Wikidata и Commons; если не найдено, показывается силуэт.",
              "uz": "• Telefon o'zi topiladi: kabel ulansa yoki uzilsa, ro'yxat o'zi yangilanadi.\n"
                    "• Ilova nomlari va ikonkalar yig'ilguncha kutish oynasi (60 s gacha, ularsiz davom etish mumkin).\n"
                    "• Ilovalar: ikonka va shrift kattaroq.\n"
                    "• Umumiy ko'rinish: «Barcha keshlarni tozalash» tugmasi va qancha joy bo'shagani hisoboti.\n"
                    "• Telefon rasmi: Wikidata va Commons'dan ham qidiriladi; topilmasa siluet ko'rsatiladi."},
    "1.3.0": {"ru": "• Кнопка «Найти телефон» и значок USB / Wi‑Fi в верхней панели.\n"
                    "• Обзор: фото телефона из Википедии (загружается один раз).\n"
                    "• Приложения: значки и названия, установка нескольких APK подряд, «Обновить данные», "
                    "очистка кэша выбранного приложения, Мастер отключения, пресеты.\n"
                    "• Инструменты: менеджер процессов, сброс до заводских (через настройки телефона).\n"
                    "• Трансляция экрана: scrcpy теперь входит в программу.\n"
                    "• Настройки: кэш программы и его очистка.\n"
                    "• Убрано изменение размера экрана.",
              "uz": "• «Telefonni topish» tugmasi va yuqori panelda USB / Wi‑Fi belgisi.\n"
                    "• Umumiy ko'rinish: Wikipedia'dan telefon rasmi (bir marta yuklanadi).\n"
                    "• Ilovalar: belgilar va nomlar, bir nechta APK'ni ketma-ket o'rnatish, «Ma'lumotlarni yangilash», "
                    "tanlangan ilova keshini tozalash, Muzlatish ustasi, presetlar.\n"
                    "• Asboblar: jarayonlar menejeri, zavod sozlamalariga qaytarish (telefon sozlamalari orqali).\n"
                    "• Ekran translyatsiyasi: scrcpy endi dastur bilan birga keladi.\n"
                    "• Sozlamalar: dastur keshi va uni tozalash.\n"
                    "• Ekran o'lchamini o'zgartirish olib tashlandi."},
    "1.2.0": {"ru": "• Новый дизайн: разделы Обзор, Устройства, Приложения, Файлы, Трансляция экрана, Инструменты, "
                    "Журнал, Настройки; поиск сверху (Ctrl+K).\n"
                    "• Язык интерфейса: русский или узбекский (Настройки → Общие).\n"
                    "• Тема: светлая, тёмная или как в Windows; выбор цвета акцента.\n"
                    "• Обзор: батарея, память, Android, быстрые действия и последние действия.\n"
                    "• Приложения: вкладки, версия и размер, «Выбрать все», меню ⋮.\n"
                    "• Файлы: папки телефона, загрузка на телефон и скачивание на компьютер.\n"
                    "• Инструменты: разбудить экран, очистить кэш, сохранить журнал телефона.\n"
                    "• Запуск вместе с Windows и новая иконка.",
              "uz": "• Yangi dizayn: Umumiy ko'rinish, Qurilmalar, Ilovalar, Fayllar, Ekran translyatsiyasi, Asboblar, "
                    "Jurnal, Sozlamalar bo'limlari; tepada qidiruv (Ctrl+K).\n"
                    "• Interfeys tili: rus yoki o'zbek (Sozlamalar → Umumiy).\n"
                    "• Mavzu: yorug', qorong'i yoki Windows'dagidek; asosiy rangni tanlash.\n"
                    "• Umumiy ko'rinish: batareya, xotira, Android, tezkor va so'nggi amallar.\n"
                    "• Ilovalar: vkladkalar, versiya va hajm, «Hammasini tanlash», ⋮ menyusi.\n"
                    "• Fayllar: telefon papkalari, telefonga yuborish va kompyuterga yuklab olish.\n"
                    "• Asboblar: ekranni yoqish, keshni tozalash, telefon jurnalini saqlash.\n"
                    "• Windows bilan birga ishga tushish va yangi ikonka."},
    "1.1.0": {"ru": "• Новый интерфейс: панель слева, разделы «Приложения», «Инструменты», «Консоль», «Настройки», "
                    "«О программе». Тёмная тема по умолчанию.\n"
                    "• Подключение по Wi‑Fi (IP и порт) с историей адресов.\n"
                    "• В списке видны названия приложений, а не только пакеты.\n"
                    "• Инструменты: сведения об устройстве, скриншот, запись экрана, перезагрузка (обычная, Recovery, "
                    "Bootloader), кнопки громкости, питания и камеры, размер экрана, управление через scrcpy.\n"
                    "• Консоль: Shell, LogCat, Fastboot, быстрые команды, поиск.\n"
                    "• Настройки: размер шрифта, прозрачность, тихий режим, выбор adb и другое.\n"
                    "• Обновления теперь скачивают только изменённые части программы.",
              "uz": "• Yangi interfeys: chapda panel, «Ilovalar», «Asboblar», «Konsol», «Sozlamalar», «Dastur haqida» "
                    "bo'limlari. Qorong'i mavzu standart.\n"
                    "• Wi‑Fi orqali ulanish (IP va port), manzillar tarixi bilan.\n"
                    "• Ro'yxatda faqat paket emas, ilova nomlari ham ko'rinadi.\n"
                    "• Asboblar: qurilma ma'lumoti, skrinshot, ekranni yozish, qayta yuklash (oddiy, Recovery, "
                    "Bootloader), ovoz, quvvat va kamera tugmalari, ekran o'lchami, scrcpy orqali boshqarish.\n"
                    "• Konsol: Shell, LogCat, Fastboot, tezkor buyruqlar, qidiruv.\n"
                    "• Sozlamalar: shrift o'lchami, shaffoflik, jim rejim, adb tanlash va boshqalar.\n"
                    "• Yangilanish endi dasturning faqat o'zgargan qismlarini yuklaydi."},
}


def chunks(data):
    """Content-defined (gear hash) boundaries: an insertion shifts data without changing later chunks."""
    out, start, h, n = [], 0, 0, len(data)
    for i in range(n):
        h = ((h << 1) + GEAR[data[i]]) & 0xFFFFFFFF
        size = i + 1 - start
        if size >= MIN and not h & MASK or size >= MAX:
            out.append((start, size))
            start, h = i + 1, 0
    if start < n:
        out.append((start, n - start))
    return out


def digest(b):
    return hashlib.sha256(b).hexdigest()[:32]  # chunk id; the whole file is checked with the full hash


def make_manifest(path, version):
    data = open(path, "rb").read()
    return {"version": version, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "chunks": [[o, n, digest(data[o:o + n])] for o, n in chunks(data)]}


def _open(url, start=None, end=None, timeout=60):
    if urllib.parse.urlparse(url).scheme != "https" or urllib.parse.urlparse(url).hostname not in HOSTS:
        raise ValueError(t("upd.untrusted", u=url))
    hdr = {"User-Agent": "adb-manager"}
    if start is not None:
        hdr["Range"] = f"bytes={start}-{end}"
    r = urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=timeout)
    final = urllib.parse.urlparse(r.geturl())
    if final.scheme != "https" or final.hostname not in HOSTS:  # redirect left GitHub
        r.close()
        raise ValueError(t("upd.untrusted", u=r.geturl()))
    return r


def fetch_manifest(url):
    with _open(url, timeout=30) as r:
        try:
            m = json.loads(r.read(5_000_000))
        except ValueError:
            raise ValueError(t("upd.badmanifest")) from None
    try:  # untrusted input: chunks must tile the file, ids are hex (they become file names in the cache)
        pos = 0
        for o, n, cid in m["chunks"]:
            if o != pos or not 0 < n <= MAX or not re.fullmatch("[0-9a-f]{32}", cid):
                raise ValueError
            pos += n
        if pos != m["size"] or not re.fullmatch("[0-9a-f]{64}", m["sha256"]):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError(t("upd.badmanifest")) from None
    return m


def plan(manifest, old):
    """Chunks of the new file the old file lacks; and a map id -> bytes we can reuse."""
    have = {digest(old[o:o + n]): (o, n) for o, n in chunks(old)}
    need = [c for c in manifest["chunks"] if c[2] not in have]
    return need, have


def runs(need):
    """Merge chunks that touch each other into one Range request."""
    out = []
    for c in need:
        if out and out[-1][-1][0] + out[-1][-1][1] == c[0]:
            out[-1].append(c)
        else:
            out.append([c])
    return out


def download(url, need, cache, progress=None):
    """Fetch the needed chunks into cache/<id> (kept between attempts: resume), each one checked."""
    os.makedirs(cache, exist_ok=True)
    todo = [c for c in need if not os.path.exists(os.path.join(cache, c[2]))]
    total, done = sum(c[1] for c in need), sum(c[1] for c in need if c not in todo)
    for run in runs(todo):
        start, end = run[0][0], run[-1][0] + run[-1][1] - 1
        with _open(url, start, end) as r:
            if r.status == 200:  # server ignored Range: skip to our part of the whole file
                skip = start
                while skip:
                    b = r.read(min(skip, 1 << 20))
                    if not b:  # body shorter than expected: the size check below reports it
                        break
                    skip -= len(b)
            for o, n, cid in run:
                b = r.read(n)
                if len(b) != n or digest(b) != cid:
                    raise ValueError(t("upd.badpart"))
                with open(os.path.join(cache, cid + ".tmp"), "wb") as f:
                    f.write(b)
                os.replace(os.path.join(cache, cid + ".tmp"), os.path.join(cache, cid))
                done += n
                if progress:
                    progress(done, total)


def build(manifest, old, have, cache):
    parts = []
    for o, n, cid in manifest["chunks"]:
        if cid in have:
            ho, hn = have[cid]
            parts.append(old[ho:ho + hn])
        else:
            parts.append(open(os.path.join(cache, cid), "rb").read())
    data = b"".join(parts)
    if len(data) != manifest["size"] or hashlib.sha256(data).hexdigest() != manifest["sha256"]:
        raise ValueError(t("upd.badsum"))
    return data


def install(exe, data, selftest=True):
    """Swap the running exe (Windows allows renaming it), self-test the new one, roll back on failure."""
    exe = os.path.abspath(exe)  # a bare name would be looked up in PATH when started
    new, old = exe + ".new", exe + ".old"
    try:  # read-only folder (Program Files), full disk, old copy still running: keep the current exe
        with open(new, "wb") as f:
            f.write(data)
        shutil.copymode(exe, new)  # keep the executable bit (non-Windows)
        if os.path.exists(old):
            os.remove(old)
        os.replace(exe, old)
        try:
            os.replace(new, exe)
        except OSError:
            os.replace(old, exe)
            raise
    except OSError as e:
        try:
            os.remove(new)
        except OSError:
            pass
        raise RuntimeError(t("upd.replace", e=e, d=os.path.dirname(exe))) from None
    if selftest:
        try:
            ok = subprocess.run([exe, "--selftest"], timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        if not ok:
            os.replace(old, exe)  # rollback: the old version stays
            raise RuntimeError(t("upd.selftest"))


def update(exe_url, exe, cache, progress=None, selftest=True):
    """Returns (downloaded_bytes, full_size). Raises with a Russian message on any failure."""
    m = fetch_manifest(exe_url + ".json")
    old = open(exe, "rb").read()
    need, have = plan(m, old)
    if sum(c[1] for c in need) > FULL_RATIO * m["size"]:  # little to reuse: one request for everything
        need, have = m["chunks"], {}
    download(exe_url, need, cache, progress)
    install(exe, build(m, old, have, cache), selftest)
    for f in os.listdir(cache):
        os.remove(os.path.join(cache, f))
    os.rmdir(cache)
    return sum(c[1] for c in need), m["size"]


def cleanup(exe):
    """New version started: drop the previous exe kept for rollback."""
    try:
        os.remove(exe + ".old")
    except OSError:
        pass


if __name__ == "__main__":
    if sys.argv[1:2] == ["manifest"]:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import adbcore
        with open(sys.argv[3], "w", encoding="utf-8") as f:  # a file, not stdout: PowerShell ">" may re-encode
            json.dump(make_manifest(sys.argv[2], adbcore.VERSION), f)
