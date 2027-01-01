#  Tezkor Xabar: AI yangiliklar kanali

Bu tizim Telegram kanalini avtomatik yuritadi:

- yangiliklarni o'zi yig'adi;
- Claude yordamida ularni o'zbek tilida qayta yozadi;
- AI bilan rasm yaratib, rasmning pastki o'ng burchagiga logoingizni qo'yadi;
- postlarni jadval bo'yicha kanalga chiqaradi;
- so'rovnoma, viktorina va kunlik dayjest qo'shadi.

Barcha boshqaruv veb panel orqali bajariladi.

## Qanday ishlaydi

```
RSS manbalar ──(har 15 daqiqa)──▶ yig'ish + takrorlarni olib tashlash
   ──▶ Claude: muhimlik bahosi (1-10) ──▶ eng yaxshilari o'zbekcha qayta yoziladi
   ──▶ AI rasm + logo (pastki o'ng burchak)
   ──▶ [Tasdiqlash rejimi] sizga Telegram'da tugmalar bilan keladi / [Avto] darhol navbatga
   ──▶ navbat: ish soatlarida, oraliq bilan, kuniga N ta post kanalga chiqadi
13:00, 18:00 → so'rovnoma/viktorina      21:00 → kun dayjesti      har soat → obunachilar statistikasi
```

## Serverga o'rnatish (eHost VDS, Ubuntu)

**1. Domen.** DNS sozlamalarida `A` yozuvi yarating: `panel.sizningdomen.uz` → VDS IP manzili.

**2. Docker o'rnatish** (VDS'ga SSH orqali kiring):
```bash
curl -fsSL https://get.docker.com | sh
```

**3. Loyihani serverga ko'chirish.** Ikki yo'l bor:
- `scp -r D:\gooyu root@SERVER_IP:/opt/kanal` buyrug'i bilan;
- yoki loyihani git orqali serverga olish.

**4. Sozlash va ishga tushirish:**
```bash
cd /opt/kanal
cp .env.example .env
nano .env          # DOMAIN, ADMIN_PASSWORD, SECRET_KEY, POSTGRES_PASSWORD
docker compose up -d --build
```
HTTPS sertifikatini Caddy avtomatik oladi. 1-2 daqiqadan keyin `https://panel.sizningdomen.uz` manzili ochiladi.

**Birinchi kirish:** login `admin`, parol — `.env` faylidagi `ADMIN_PASSWORD`. Kirgandan keyin darhol **Sozlamalar → 🔐 Hisob** bo'limida login va parolni o'zgartiring. Shundan keyin `.env` dagi parol endi ishlamaydi, boshqa qurilmalardagi sessiyalar esa avtomatik yopiladi.

**5. Panelda sozlash** (Sozlamalar sahifasi):
1. Telegram'da @BotFather → `/newbot`. Bot yaratilgach, tokenni panelga kiriting va saqlang.
2. Botni kanalingizga **administrator** qilib qo'shing (post yozish huquqi bilan).
3. Botga `/start` yozing. U sizning ID'ingizni yuboradi. Shu ID'ni «Admin Telegram ID» maydoniga kiriting.
4. Kanal ID (`@kanal_username`) va kanal havolasini kiriting.
5. Claude API kalitini (console.anthropic.com) va rasm uchun OpenAI kalitini (platform.openai.com) kiriting.
6. **Logo** sahifasida PNG logoni yuklang. O'lchami, chetdan masofasi va shaffofligini sozlang.
7. Bosh sahifada «🤖 Botni tekshirish» tugmasini bosing. Hammasi ✅ bo'lishi kerak.
8. «📡 Yangiliklarni hozir yig'ish» tugmasini bosing. Birinchi postlar 1-3 daqiqada paydo bo'ladi.

> Maslahat: birinchi kunlarda **Tasdiqlash** rejimida ishlang. Postlar sifatiga ishonch hosil qilgach, rejimni **To'liq avtomatik**ka o'tkazing.

## Foydali buyruqlar
```bash
docker compose logs -f backend     # jonli loglar
docker compose restart backend     # qayta ishga tushirish
git pull && docker compose up -d --build   # yangilash
```
Telegram'dagi bot buyruqlari: `/status`, `/pause`, `/resume`.

## Lokal ishlab chiqish
```bash
# backend
cd backend && python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
set ADMIN_PASSWORD=test & set CORS_ORIGINS=http://localhost:3000
uvicorn app.main:app --reload --port 8010     # SQLite: backend/data/app.db
# web (boshqa terminalda)
cd web && npm install
set NEXT_PUBLIC_API_BASE=http://localhost:8010 & npm run dev
```

## Taxminiy xarajat (oyiga)
| Xizmat | Narx |
|---|---|
| Claude API (kuniga ~10 post + baholash) | ~$5–15 |
| AI rasm (kuniga ~10 ta) | ~$5–15 |
| VDS + domen | sizda bor |

## Cheklovlar
- Telegram Bot API postlarning **ko'rishlar sonini bermaydi**. Shu sababli statistikada faqat obunachilar soni va chiqarilgan postlar ko'rsatiladi.
- Ba'zi RSS manzillari o'zgarishi mumkin. Ishlamayotgan manba «Manbalar» sahifasida ⚠️ belgisi bilan ko'rinadi.
- AI matni manbaga asoslanadi va har bir postda manba havolasi bo'ladi. Shunday bo'lsa ham, muhim xabarlarni tasdiqlash rejimida tekshirib turing.
