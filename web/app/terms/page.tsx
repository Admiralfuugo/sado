import Link from "next/link";
import TopBar from "@/components/TopBar";

const ITEMS: [string, string][] = [
  ["Xizmat", "Platforma foydalanuvchi ulagan Telegram bot orqali uning kanaliga yangiliklarni tayyorlaydi va chiqaradi. Xizmat hozircha bepul va sinov (beta) holatida ishlaydi: uzilishlar va o'zgarishlar bo'lishi mumkin."],
  ["Kontent uchun javobgarlik", "Kanalga chiqqan har bir post uchun kanal egasi javob beradi. AI xato qilishi mumkin, shuning uchun postlarni chiqarishdan oldin tekshirish tavsiya etiladi. «To'liq avtomatik» rejimni foydalanuvchi o'z xohishi bilan yoqadi."],
  ["Manbalar va mualliflik huquqi", "Foydalanuvchi qo'shgan manbalarning foydalanish shartlariga va mualliflik huquqiga rioya qilishi shart. Platforma matnni qayta yozadi, lekin manbadan foydalanish ruxsati uchun javob bermaydi."],
  ["Telegram qoidalari", "Kanal va bot Telegram foydalanish shartlariga mos ishlatilishi kerak. Spam, firibgarlik, nafrat yoki qonunga zid kontent tarqatgan akkaunt ogohlantirishsiz bloklanadi."],
  ["Ma'lumotlar", "Bot tokeni va AI kalitlari bazada shifrlangan holda saqlanadi. Ular faqat sizning kanalingizni yuritish uchun ishlatiladi va uchinchi shaxslarga berilmaydi. Akkauntingiz va barcha ma'lumotlaringizni o'chirishni so'rashingiz mumkin."],
  ["AI xarajatlari", "Matn yozish uchun foydalanuvchining o'z Gemini kaliti ishlatiladi. Kalitning limiti va shartlari Google tomonidan belgilanadi."],
  ["O'zgarishlar", "Shartlar yoki narxlar o'zgarsa, foydalanuvchilar oldindan xabardor qilinadi. Pullik tariflar joriy etilsa, ularga o'tish ixtiyoriy bo'ladi."],
];

export default function Terms() {
  return (
    <>
      <TopBar><Link href="/" className="btn">Bosh sahifa</Link></TopBar>
      <main className="mx-auto max-w-3xl space-y-4 p-4 md:p-8">
        <h1 className="h1">Foydalanish shartlari</h1>
        <p className="muted">Ro'yxatdan o'tish orqali siz quyidagi shartlarga rozilik bildirasiz.</p>
        {ITEMS.map(([t, d], i) => (
          <section key={t} className="card">
            <h2 className="font-semibold">{i + 1}. {t}</h2>
            <p className="muted mt-1 !text-[15px]">{d}</p>
          </section>
        ))}
      </main>
    </>
  );
}
