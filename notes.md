### Qo'shildi
- "Приложения": **Подозрительные** — oddiy ilovalar ichidan gumonlilarini sabablari bilan ko'rsatadi: do'kondan o'rnatilmagan (`pm list packages -3 -i`), maxsus imkoniyatlar xizmati yoqilgan, bildirishnomalarni o'qiydi, g'alati paket nomi. Faqat maslahat; hech narsa o'zi o'chmaydi, belgilanganlar tasdiqdan keyin to'liq o'chadi. Tugma pastki qatorda va "Мастер отключения" ichida. `installer=` formati haqiqiy telefonda sinalmagan.
- "Процессы": **Удалить** tugmasi — tanlangan jarayon ilovasini ilovalar ro'yxatidagi qoidalar bilan o'chiradi.
### O'zgardi
- **To'liq o'chirish**: oddiy ilova `pm uninstall <pkg>` bilan ma'lumoti bilan o'chadi (user 0'da qolmaydi). Tizim ilovasi avvalgidek `-k --user 0` bilan yashiriladi. Ogohlantirish matni ikkalasiga alohida: oddiy ilova "полностью, не восстанавливается", tizim ilovasi "скрывается, вернуть в «Удалённые» → «Восстановить»". Presetlar tizim ilovalarini avvalgidek yashiradi.
- "Приложения": Удалить/Восстановить/Отключить/Включить va Сохранить/Загрузить пресет ro'yxat tepasiga ko'chirildi, qolgan tugmalar pastda. "Колонки" tugmasi olib tashlandi: Версия va Состояние ustunlari doim ko'rinadi (tor oynada avvalgidek yashiriladi).
- "Обзор": "Перезагрузка" alohida oyna o'rniga tugma tagida menyu (Обычная / Recovery / Bootloader) ochadi, keyin odatdagi tasdiq.
### Tuzatildi
- "Обзор" → batareya "Подробнее": "Ошибка ADB" chiqardi, sabab buyruq oxirgi bo'sh sysfs tuguni tufayli exit code 1 berishida edi (oxiriga `; true` qo'shildi, test bor).
