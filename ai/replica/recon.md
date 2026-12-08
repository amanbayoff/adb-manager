# Recon: Android ilovalarini ADB orqali boshqarish (clean-room)

Manba: faqat ochiq forumlar va hujjatlar. Asl dastur kodi, nomi, ikonkasi, matni ishlatilmaydi.

## Yadro jarayoni
Qurilmani ulash -> ilovalar ro'yxati -> qidirish -> o'chirish/muzlatish -> kerak bo'lsa qaytarish.

## Ekranlar
- S01 Asosiy oyna: qurilma holati, filtr (Пользовательские/Системные/Отключённые/Все), qidiruv, jadval, tugmalar, log paneli.
- S02 Tasdiq dialoglari (o'chirish, muzlatish). Muhim tizim ilovasida qo'shimcha ogohlantirish.
- S03 Yangilanish dialogi.

## Foydalanuvchi shikoyatlari va javobimiz
| Shikoyat | Yechim |
|---|---|
| Qurilma "unauthorized" / topilmaydi | Holatni aniq ko'rsatish + telefonda ruxsat berish haqida maslahat |
| Muhim ilovani o'chirib, bootloop | Muhim paketlar ro'yxati, qizil ogohlantirish, ikki marta tasdiq |
| Qaytarish qiyin | "Восстановить" tugmasi (`cmd package install-existing`), log orqali nima o'chirilgani ko'rinadi |
| `pm uninstall` xatosi tushunarsiz | adb chiqishini to'liq log'ga yozish |
| Yangilanishni qo'lda kuzatish | GitHub Releases orqali yangilanishni tekshirish |

## Tashqarida
Root, tizim bo'limini o'zgartirish, Wi‑Fi ulanish, ko'p qurilma bir vaqtda.
