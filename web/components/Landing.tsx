"use client";
import Link from "next/link";
import TopBar from "./TopBar";

const FEATURES: [string, string, string][] = [
  ["📡", "Yangiliklarni o'zi yig'adi", "Tanlagan saytlaringiz va RSS manbalardan har 15 daqiqada yangi xabarlarni oladi, takrorlarini tashlab yuboradi."],
  ["✍️", "O'zbekchaga qayta yozadi", "AI har bir xabarni qisqa, aniq va amaldagi lotin yozuvida qayta yozadi. Sarlavha, emoji va heshteglarni ham qo'yadi."],
  ["🖼", "Rasm va logo", "Har bir post uchun mavzuga mos kartochka chizadi va burchagiga kanalingiz logosini qo'yadi."],
  ["🗓", "Jadval bo'yicha chiqaradi", "Kuniga nechta post chiqishini va qaysi soatlarda chiqishini o'zingiz belgilaysiz. So'rovnoma va kun dayjesti ham bor."],
  ["✅", "Siz tasdiqlaysiz", "Har bir post avval Telegram'ingizga tugmalar bilan keladi: tasdiqlash, qayta yozish, yangi rasm yoki rad etish."],
  ["📥", "Isend", "Boshqa kanaldagi postni botingizga forward qiling. U kanalingiz uslubida qayta yozib, tayyor holda qaytaradi."],
];

const STEPS: [string, string][] = [
  ["Ro'yxatdan o'ting", "Ism, email va parol yetarli."],
  ["Botingizni ulang", "@BotFather'da bot yaratib, tokenini kiriting."],
  ["Gemini kalitini kiriting", "Google AI Studio'da bepul olinadi."],
  ["Kanalingizni qo'shing", "Botni kanalga admin qiling va manbalarni tanlang."],
];

const FAQ: [string, string][] = [
  ["Pullikmi?", "Hozircha platforma bepul. Faqat AI uchun o'zingizning bepul Gemini kalitingiz kerak bo'ladi."],
  ["Kanalim xavfsizmi?", "Kanalga faqat sizning botingiz post yozadi. Bot tokeni va AI kalitlari bazada shifrlangan holda saqlanadi."],
  ["Bir nechta kanal qo'sha olamanmi?", "Ha. Har bir kanalning logosi, manbalari va jadvali alohida sozlanadi."],
  ["Post o'zim bilmagan holda chiqib ketadimi?", "Yo'q, agar o'zingiz «To'liq avtomatik» rejimni yoqmasangiz. Odatda har bir post sizning tasdiqingizni kutadi."],
];

export default function Landing() {
  return (
    <>
      <TopBar>
        <Link href="/login/" className="btn">Kirish</Link>
        <Link href="/register/" className="btn btn-primary hidden px-4 sm:inline-flex">Ro'yxatdan o'tish</Link>
      </TopBar>
      <main className="mx-auto max-w-6xl space-y-16 px-4 py-10 md:py-16">
        <section className="grid items-center gap-10 md:grid-cols-[1.1fr_.9fr]">
          <div>
            <span className="pill pill-ok">Hozircha bepul</span>
            <h1 className="mt-4 text-4xl font-extrabold leading-tight tracking-tight md:text-5xl">
              Telegram kanalingizni <span className="gradient-text">AI yuritadi</span>
            </h1>
            <p className="muted mt-4 max-w-xl !text-base">
              Yangiliklarni yig'adi, o'zbekchaga qayta yozadi, rasm va logoni qo'yadi, jadval bo'yicha kanalga chiqaradi.
              Siz faqat tasdiqlaysiz.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link href="/register/" className="btn btn-primary px-5 py-2.5">Bepul boshlash</Link>
              <a href="#qanday" className="btn px-5 py-2.5">Qanday ishlaydi?</a>
            </div>
          </div>
          <SamplePost />
        </section>

        <section>
          <h2 className="h1 text-center">Nimalar qiladi</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(([icon, t, d]) => (
              <div key={t} className="card">
                <div className="text-2xl">{icon}</div>
                <h3 className="mt-2 font-semibold">{t}</h3>
                <p className="muted mt-1">{d}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="qanday">
          <h2 className="h1 text-center">10 daqiqada ishga tushadi</h2>
          <div className="grid gap-3 md:grid-cols-4">
            {STEPS.map(([t, d], i) => (
              <div key={t} className="card">
                <span className="step-num">{i + 1}</span>
                <h3 className="mt-3 font-semibold">{t}</h3>
                <p className="muted mt-1">{d}</p>
              </div>
            ))}
          </div>
          <p className="muted mt-4 text-center">Har bir qadamda rasmli yo'riqnoma bor va kiritganingiz darhol tekshiriladi.</p>
        </section>

        <section className="mx-auto max-w-3xl">
          <h2 className="h1 text-center">Ko'p beriladigan savollar</h2>
          <div className="card divider !p-0">
            {FAQ.map(([q, a]) => (
              <details key={q} className="px-4 py-3">
                <summary className="cursor-pointer font-semibold">{q}</summary>
                <p className="muted mt-2">{a}</p>
              </details>
            ))}
          </div>
        </section>

        <section className="card text-center">
          <h2 className="text-2xl font-extrabold">Kanalingizni bugun jonlantiring</h2>
          <p className="muted mt-2">Ro'yxatdan o'tish bir daqiqa oladi.</p>
          <Link href="/register/" className="btn btn-primary mt-4 inline-flex px-5 py-2.5">Bepul boshlash</Link>
        </section>

        <footer className="muted flex flex-wrap justify-center gap-4 pb-4 text-center">
          <span>© {new Date().getFullYear()} SADO</span>
          <Link href="/terms/" className="link">Foydalanish shartlari</Link>
          <Link href="/login/" className="link">Kirish</Link>
        </footer>
      </main>
    </>
  );
}

function SamplePost() {
  return (
    <div className="card mx-auto w-full max-w-sm !p-3">
      <div className="mb-2 flex items-center gap-2 px-1">
        <div className="h-8 w-8 rounded-full" style={{ background: "radial-gradient(circle at 50% 40%, #1a4fff, #020a4a)" }} />
        <div><div className="text-sm font-bold">Sizning kanalingiz</div><div className="muted !text-xs">12 400 obunachi</div></div>
      </div>
      <div className="flex aspect-video items-end rounded-xl p-4" style={{ background: "linear-gradient(160deg, #2f6bff, #0a1a5c)" }}>
        <span className="text-lg font-extrabold leading-snug text-white">Toshkentda ijara stavkalari oshiriladi</span>
      </div>
      <div className="space-y-2 px-1 pt-3 text-sm">
        <p className="font-bold">💰 Toshkentda ijara stavkalari oshiriladi</p>
        <p>Toshkent shahrida 2027-yildan boshlab ijara stavkalari o'rtacha 6 foizga oshiriladi.</p>
        <p className="link !no-underline">#Iqtisod #Toshkent</p>
        <p>✈️ <span className="link">Telegram</span> | 📸 <span className="link">Instagram</span></p>
      </div>
    </div>
  );
}
