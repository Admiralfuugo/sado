# SADO platformasi — reja

## G'oya
Har qanday odam saytga kirib ro'yxatdan o'tadi. U o'z botini, kanallarini, logolarini va Gemini kalitini kiritadi, so'ng tizim uning kanallarini SADO 365 kabi avtomatik yuritadi: yangilik yig'adi, o'zbekchaga yozadi, rasm va logo qo'yadi, jadval bo'yicha chiqaradi.

**Qabul qilingan qarorlar**
- Har bir foydalanuvchining **o'z boti** bo'ladi: BotFather'da yaratadi va tokenini kiritadi.
- Platforma hozircha **bepul**, to'lov keyinroq qo'shiladi.
- **AI kaliti foydalanuvchiniki:** har kim o'z bepul Gemini kalitini kiritadi, sizga xarajat tushmaydi.
- Bitta foydalanuvchi **bir nechta kanal** qo'sha oladi. Har kanalning logosi, manbalari va jadvali alohida.

---

## Foydalanuvchi qanday foydalanadi

1. **Ro'yxatdan o'tish** — saytda ism, email va parol kiritadi.
2. **Sozlash ustasi** — birinchi kirishda bosqichma-bosqich, rasmli yo'riqnoma bilan:
   1. **Bot:** "BotFather'da bot yarating" deb yo'riqnoma chiqadi. Foydalanuvchi tokenni kiritadi va tizim uni darhol tekshiradi.
   2. **Gemini kaliti:** aistudio.google.com havolasi va qisqa yo'riqnoma beriladi. Kalit kiritilgach, tizim uni tekshiradi.
   3. **Admin ulash:** foydalanuvchi o'z botiga `/start` yozadi va uning Telegram ID'si avtomatik bog'lanadi.
3. **Kanal qo'shish** (istalgancha, har biri alohida):
   - kanal `@username`ini kiritadi va botni kanalga admin qiladi. Tizim botning post yozish huquqi borligini tekshiradi;
   - kanal nomi, havolasi va Instagram havolasini kiritadi;
   - logo yuklab, uning o'lchami va joyini sozlaydi;
   - manbalarni tanlaydi: tayyor katalogdan (O'zbekiston yangiliklari, sport, iqtisod...) yoki o'zi qo'shadi;
   - rejimni tanlaydi (tasdiqlash bilan yoki avtomatik), kuniga nechta post chiqishini va faol soatlarni belgilaydi.
4. **Ishlatish** — hammasi bugungi SADO 365 kabi. Panelda tepada kanal tanlanadi, so'ng Postlar, Isend, Statistika, Logo va Sozlamalar bo'limlari o'sha kanal uchun ochiladi. Post tasdiqlash so'rovi va Isend foydalanuvchining o'z boti orqali keladi.

## Siz (platforma egasi) nimani ko'rasiz
Superadmin panelida:
- foydalanuvchilar va kanallar ro'yxati;
- qaysi kanal ishlayapti, qaysi birida xato bor (masalan, token eskirgan yoki Gemini kaliti yaroqsiz);
- kerak bo'lsa, foydalanuvchini bloklash.

---

## Nima quriladi (bosqichlar)

### 1. Akkauntlar va kanallar (1,5–2 hafta)
- Yangi jadvallar: `users` (foydalanuvchi) va `channels` (kanal). Kanal bitta foydalanuvchiga tegishli, bitta foydalanuvchida ko'p kanal bo'lishi mumkin.
- Bot tokeni, Gemini kaliti va admin ID foydalanuvchining sozlamasiga o'tadi. Kanal nomi, ID, havola, Instagram, logo, manbalar, rejim va jadval esa kanalning sozlamasiga o'tadi.
- Mavjud jadvallarga (`news`, `posts`, `sources`, `stats`) `channel_id` ustuni qo'shiladi. Har bir so'rov faqat o'z foydalanuvchisining ma'lumotini ko'radi: bu xavfsizlikning asosiy qoidasi va unga alohida testlar yoziladi.
- Baza SQLite'dan PostgreSQL'ga o'tadi. SADO 365 birinchi foydalanuvchi va birinchi kanal bo'lib ko'chiriladi, hech narsa yo'qolmaydi.
- Tokenlar va kalitlar bazada shifrlangan holda saqlanadi.

### 2. Ko'p bot va ko'p kanalni yuritish (1–1,5 hafta)
- Har bir foydalanuvchi boti webhook orqali ishlaydi: Telegram xabarni `/tg/{bot}` manziliga yuboradi. Yuzlab bot bir serverda yengil ishlaydi.
- Isend, tasdiqlash tugmalari va `/status` bir nechta kanal bilan ishlaydi: Isend xabarini qaysi kanalga tayyorlashni bot tugma bilan so'raydi.
- Rejalashtiruvchi har daqiqada barcha faol kanallarni aylanib chiqadi. Har kanal o'z jadvali va o'z Gemini kaliti bilan ishlaydi. Bitta kanaldagi xato boshqalarini to'xtatmaydi.
- Rasm va logolar har kanal uchun alohida papkada saqlanadi: `media/{kanal}/`.

### 3. Ro'yxatdan o'tish va sozlash ustasi (1–1,5 hafta)
- Ro'yxatdan o'tish, kirish va parolni tiklash sahifalari.
- Yuqoridagi 3 qadamli usta. Har bir qadam tekshiriladi: token ishlaydimi, kalit ishlaydimi, bot kanalda adminmi.
- Panelga kanal tanlagich, "Kanal qo'shish" tugmasi va tayyor manbalar katalogi qo'shiladi.
- Panel faqat sizga emas, hamma uchun mos bo'ladi: bosh sahifada yordamchi matnlar va xatolar tushunarli tilda chiqadi.

### 4. Sayt va superadmin (1 hafta)
- Bosh sahifa (landing): platforma nima qiladi, namuna postlar va "Ro'yxatdan o'tish" tugmasi.
- Superadmin panel (yuqorida yozilgan).
- Foydalanish shartlari: har kim o'z kanalidagi kontent uchun o'zi javob beradi.

### 5. Serverga chiqarish va sinov (1 hafta)
- VDS, domen va HTTPS. Bazaning zaxira nusxasi har kuni olinadi. Xato chiqsa, sizga Telegram'da xabar keladi.
- Avval 5–10 ta tanish kanal egasi sinab ko'radi va ulardan fikr yig'iladi, keyin ochiq ro'yxatdan o'tish yoqiladi.

**Jami: taxminan 5–7 hafta.** To'lov tizimi (Payme yoki Click) kerak bo'lganda alohida bosqich sifatida qo'shiladi.

---

## Muhim eslatmalar
- Platforma kompyuteringizda emas, **VDS serverda** ishlashi kerak, chunki boshqalar unga kecha-kunduz kiradi.
- Gemini'ning bepul kalitida kunlik limit bor. Kuniga 10–20 post uchun odatda yetadi, limit tugasa panel buni ko'rsatadi.
- SADO 365 ham shu platformada oddiy foydalanuvchi sifatida ishlashda davom etadi.
