# Tezkor Xabar — ishga tushirish va ishlatish yo'riqnomasi

Bu tizim Telegram kanalni avtomatik yuritadi:
- yangiliklarni o'zi yig'adi;
- AI yordamida o'zbekchaga qayta yozadi;
- rasm yaratib, uning pastki o'ng burchagiga logo qo'yadi;
- postlarni jadval bo'yicha kanalga chiqaradi.

Hammasi veb panel orqali boshqariladi.

---

## 1. Tayyorlab qo'yiladigan narsalar

| Nima | Qayerdan olinadi |
|---|---|
| Bot tokeni | Telegram'da @BotFather → `/newbot` |
| Kanal | Botni kanalga **admin** qilib qo'shing, "Post yozish" huquqini bering |
| Anthropic API kaliti (matn uchun) | console.anthropic.com → API Keys |
| OpenAI API kaliti (rasm uchun, ixtiyoriy) | platform.openai.com → API keys |
| Sizning Telegram ID'ingiz | Botga `/start` yozsangiz, ID'ingizni o'zi ko'rsatadi |

> Token va API kalitlari `.env` fayliga yozilmaydi. Ular veb panelning **Sozlamalar** bo'limiga kiritiladi.

---

## 2. `.env` fayli

Loyiha ildizida `.env` fayli bo'ladi. Uni `.env.example` faylidan nusxa olib yaratasiz:

```
DOMAIN=panel.sizningdomen.uz      # VDS'da: panel manzili
ADMIN_USERNAME=admin              # panelga kirish logini
ADMIN_PASSWORD=...                # panelga kirish paroli
SECRET_KEY=...                    # uzun tasodifiy satr (openssl rand -hex 32)
POSTGRES_PASSWORD=...             # baza paroli (openssl rand -hex 16)
```

- `.env` faylini o'zgartirgandan keyin backend'ni qayta ishga tushiring.
- Panelda login yoki parolni o'zgartirsangiz, `.env` dagi login/parol ishlamay qoladi.
- `.env.example` fayliga haqiqiy parol yozmang. U faqat namuna.

---

## 3. Kompyuterda (lokal) ishga tushirish — Windows

**Eng oson yo'l:** `D:\gooyu\ishga-tushir.bat` faylini ikki marta bosing. U backend va panelni fonda yoqadi va brauzerni ochadi. Kompyuter qayta yonganda yana bir marta bosasiz. Panel kodi o'zgargan bo'lsa: `.\ishga-tushir.bat -Build`.

Quyidagi qo'lda yoqish usuli faqat kod ustida ishlash uchun kerak.

Kerakli dasturlar: Python 3.12 va Node.js (allaqachon o'rnatilgan).

### 3.1. Backend (API + bot + rejalashtiruvchi)
PowerShell oynasida:

```powershell
cd D:\gooyu\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8010
```

Birinchi marta (yoki `.venv` papkasi yo'q bo'lsa) avval kutubxonalarni o'rnating:

```powershell
cd D:\gooyu\backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 3.2. Veb panel
**Ikkinchi** PowerShell oynasida:

```powershell
cd D:\gooyu\web
$env:NEXT_PUBLIC_API_BASE = "http://localhost:8010"
npm install
npm run dev
```

So'ng brauzerda oching: **http://localhost:3000**. `.env` dagi login va parol bilan kiring.

To'xtatish uchun ikkala oynada ham `Ctrl + C` bosing.

> Lokalda baza `backend\data\app.db` (SQLite) faylida saqlanadi. Rasmlar va logo `backend\data\` papkasida turadi.

---

## 4. VDS serverga o'rnatish (eHost, Ubuntu)

### 4.1. Domen
Domeningiz DNS sozlamalarida **A-yozuv** qo'shing: `panel` → VDS IP manzili.

### 4.2. Serverga Docker o'rnatish
```bash
ssh root@VDS_IP
curl -fsSL https://get.docker.com | sh
```

### 4.3. Loyihani yuklash
Kompyuteringizdan, `node_modules`, `.venv`, `data` va `.next` papkalarisiz:
```powershell
scp -r D:\gooyu\backend D:\gooyu\web D:\gooyu\docker-compose.yml D:\gooyu\.env.example root@VDS_IP:/opt/tezkor/
```

### 4.4. `.env` va ishga tushirish
```bash
cd /opt/tezkor
cp .env.example .env
nano .env          # DOMAIN, ADMIN_PASSWORD, SECRET_KEY, POSTGRES_PASSWORD ni to'ldiring
docker compose up -d --build
```

Bir-ikki daqiqadan keyin panel ochiladi: **https://panel.sizningdomen.uz**. SSL sertifikatini Caddy o'zi oladi.

### 4.5. Foydali buyruqlar
```bash
docker compose ps                    # holat
docker compose logs -f backend       # backend loglari
docker compose restart backend       # .env o'zgarganda
docker compose up -d --build         # kod yangilanganda
docker compose down                  # to'xtatish (ma'lumotlar saqlanib qoladi)
```

---

## 5. Birinchi sozlash (panelda)

1. **Sozlamalar** bo'limida quyidagilarni kiriting:
   - bot tokeni;
   - kanal ID yoki `@username`;
   - kanal havolasi;
   - admin chat ID (o'z Telegram ID'ingiz);
   - Anthropic kaliti;
   - OpenAI kaliti (rasm kerak bo'lsa).

   Saqlang.
2. **Bosh sahifa → "Botni sinash"**. Telegram'ingizga test xabar kelishi kerak.
3. **Logo** bo'limi:
   - PNG yuklang (shaffof fonli bo'lgani yaxshi);
   - o'lcham, chetdan masofa va shaffoflikni slayderlar bilan sozlang;
   - natijani "preview"da tekshiring.
4. **Sozlamalar → Rejim** bo'limida ikkisidan birini tanlang:
   - **Tasdiqlash bilan** (tavsiya etiladi): har bir post avval sizga Telegram'da yuboriladi.
   - **To'liq avtomatik**: postlar tasdiqlashsiz o'zi chiqadi.
5. **Jadval** sozlamalari:
   - kuniga nechta post chiqishi;
   - postlar orasidagi minimal oraliq;
   - faol soatlar (masalan 08:00–23:00);
   - dayjest vaqti;
   - so'rovnoma vaqtlari.
6. **Sozlamalar → 🔐 Hisob** bo'limida parolni o'zingizniki bilan almashtiring.

---

## 6. Kundalik ishlatish

### Tasdiqlash (Telegram'da)
Har bir yangi post sizga quyidagi tugmalar bilan keladi:
- ✅ **Navbatga** — jadval bo'yicha chiqadi;
- ⚡ **Hozir** — darhol chiqadi;
- ✏️ **Matn** — matnni qayta yozdirish;
- 🖼 **Rasm** — rasmni qayta yaratish;
- ❌ **Rad** — o'chirish.

### Bot buyruqlari
- `/status` — holat;
- `/pause` — kanalga chiqarishni to'xtatish;
- `/resume` — davom ettirish.

### Panel bo'limlari
| Bo'lim | Vazifasi |
|---|---|
| Bosh sahifa | Holat va tezkor amallar: yangilik yig'ish, so'rovnoma, dayjest, pauza |
| Postlar | Navbat va tarix: tahrirlash, chiqarish, qayta yaratish, o'chirish |
| Manbalar | RSS manbalarini qo'shish va o'chirish |
| Logo | Logo va uning joylashuvi |
| Statistika | Obunachilar va chiqqan postlar soni |
| Sozlamalar | Tokenlar, kalitlar, rejim, jadval, hisob |

### Avtomatik ishlar
- Har 15 daqiqada yangiliklar yig'iladi va AI ularni baholaydi. Yetarli ball olganlari post qilinadi.
- Har daqiqada navbat tekshiriladi. Faol soatlar ichida, belgilangan oraliq bilan post chiqadi.
- Belgilangan soatlarda so'rovnoma chiqadi.
- Kechqurun kunlik dayjest chiqadi.

---

## 7. Muammolar

| Belgi | Yechim |
|---|---|
| Panelga kira olmayapman | `.env` dagi login/parolni tekshiring va backend'ni qayta ishga tushiring. Agar panelda parolni o'zgartirgan bo'lsangiz, o'sha yangi parol ishlaydi. |
| Bot javob bermayapti | Tokenni tekshiring. Bir token bilan faqat **bitta** joyda ishlating: lokal va VDS bir vaqtda ishlamasin. |
| Kanalga chiqmayapti | Bot kanalda admin bo'lishi kerak. Kanal ID to'g'ri yozilganini va pauza yoqilmaganini tekshiring. |
| Post yaratilmayapti | Anthropic kaliti va balansini tekshiring. Backend loglaridagi xatoni ko'ring. |
| Rasm chiqmayapti | OpenAI kaliti va balansini tekshiring. Rasm o'chirilgan bo'lsa, maqolaning o'z rasmi ishlatiladi. |
