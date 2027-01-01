"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import { api, getToken, setChannel, setToken } from "@/lib/api";

type State = { name: string; bot: { ok: boolean; username: string | null; error: string | null }; ai: boolean; admin: boolean; channels: number };
type Group = { key: string; title: string; sources: string[] };

export default function Setup() {
  const [st, setSt] = useState<State | null>(null);
  const load = () => api<State>("/api/setup").then(setSt).catch(() => {});
  useEffect(() => {
    if (!getToken()) { location.href = "/login/"; return; }
    load();
  }, []);
  // Telegram ulanishini kutayotganda holatni tez-tez tekshiramiz
  useEffect(() => {
    if (!st || st.admin || !st.bot.ok) return;
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [st?.admin, st?.bot.ok]);
  if (!st) return null;

  const done = [st.bot.ok, st.ai, st.admin];
  const step = done.indexOf(false) === -1 ? 3 : done.indexOf(false);
  const logout = () => { setToken(null); setChannel(null); location.href = "/login/"; };

  return (
    <>
      <TopBar>
        {st.channels > 0 && <Link href="/" className="btn">Panelga o'tish</Link>}
        <button className="btn" onClick={logout}>Chiqish</button>
      </TopBar>
      <div className="mx-auto max-w-2xl space-y-4 p-4 md:p-6">
        <div>
          <h1 className="h1 !mb-1">{st.channels ? "Kanal qo'shish" : `Xush kelibsiz, ${st.name}!`}</h1>
          <p className="muted">
            {st.channels ? "Bot, AI kaliti va Telegram ulangan. Yangi kanalni qo'shing." :
              "Kanalingizni ulash uchun 4 qadam qoldi. Har bir qadam darhol tekshiriladi."}
          </p>
        </div>
        <Step n={1} title="Telegram bot" done={st.bot.ok} open={step === 0}
          summary={st.bot.ok ? `@${st.bot.username} ulangan` : st.bot.error || ""}>
          <BotStep onDone={load} />
        </Step>
        <Step n={2} title="Gemini AI kaliti" done={st.ai} open={step === 1} summary={st.ai ? "Kalit ishlayapti" : ""}>
          <AiStep onDone={load} />
        </Step>
        <Step n={3} title="Telegram'ni panelga ulash" done={st.admin} open={step === 2}
          summary={st.admin ? "Tasdiqlash xabarlari botga keladi" : ""}>
          <AdminStep />
        </Step>
        <Step n={4} title="Kanal" done={false} open={step === 3}
          summary={st.channels ? `${st.channels} ta kanal ulangan` : ""}>
          <ChannelStep bot={st.bot.username} />
        </Step>
      </div>
    </>
  );
}

function Step({ n, title, done, open, summary, children }: {
  n: number; title: string; done: boolean; open: boolean; summary: string; children: React.ReactNode;
}) {
  const [show, setShow] = useState(open);
  useEffect(() => setShow(open), [open]);
  return (
    <section className="card">
      <button className="flex w-full items-center gap-3 text-left" onClick={() => setShow(!show)}>
        <span className={`step-num ${done ? "step-done" : ""}`}>{done ? "✓" : n}</span>
        <span className="flex-1">
          <span className="block font-semibold">{title}</span>
          {summary && <span className={`block text-sm ${done ? "text-ok" : "muted"}`}>{summary}</span>}
        </span>
        <span className="muted">{show ? "▲" : "▼"}</span>
      </button>
      {show && <div className="mt-4 space-y-3">{children}</div>}
    </section>
  );
}

function useAction() {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setErr("");
    try { await fn(); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  return { busy, err, run };
}

function BotStep({ onDone }: { onDone: () => void }) {
  const [token, setTok] = useState("");
  const a = useAction();
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); a.run(async () => {
      await api("/api/setup/bot", { method: "POST", body: JSON.stringify({ token }) }); setTok(""); onDone();
    }); }}>
      <ol className="muted list-decimal space-y-1 pl-5">
        <li>Telegram'da <a className="link" href="https://t.me/BotFather" target="_blank" rel="noreferrer">@BotFather</a> ni oching va <b>/newbot</b> yozing.</li>
        <li>Botga nom bering, so'ng <b>bot</b> bilan tugaydigan username tanlang (masalan, <i>mening_news_bot</i>).</li>
        <li>BotFather bergan tokenni (<i>123456:ABC…</i>) nusxalab, quyiga qo'ying.</li>
      </ol>
      <input className="input font-mono" placeholder="123456789:AA…" value={token} onChange={(e) => setTok(e.target.value)} required />
      {a.err && <p className="text-err text-sm">{a.err}</p>}
      <button className="btn btn-primary px-4" disabled={a.busy}>{a.busy ? "Tekshirilmoqda…" : "Tekshirish va saqlash"}</button>
    </form>
  );
}

function AiStep({ onDone }: { onDone: () => void }) {
  const [key, setKey] = useState("");
  const a = useAction();
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); a.run(async () => {
      await api("/api/setup/ai", { method: "POST", body: JSON.stringify({ key }) }); setKey(""); onDone();
    }); }}>
      <ol className="muted list-decimal space-y-1 pl-5">
        <li><a className="link" href="https://aistudio.google.com/apikey" target="_blank" rel="noreferrer">aistudio.google.com/apikey</a> sahifasini oching va Google akkauntingiz bilan kiring.</li>
        <li><b>Create API key</b> tugmasini bosing va kalitni nusxalang. Kalit bepul, kunlik limiti bor.</li>
      </ol>
      <input className="input font-mono" placeholder="AIza…" value={key} onChange={(e) => setKey(e.target.value)} required />
      {a.err && <p className="text-err text-sm">{a.err}</p>}
      <button className="btn btn-primary px-4" disabled={a.busy}>{a.busy ? "Tekshirilmoqda…" : "Tekshirish va saqlash"}</button>
    </form>
  );
}

function AdminStep() {
  const [url, setUrl] = useState("");
  const a = useAction();
  return (
    <div className="space-y-3">
      <p className="muted">Tugmani bosing: botingiz ochiladi, unda <b>Start</b> ni bosing. Shundan keyin tasdiqlash xabarlari va Isend shu Telegram akkauntga keladi.</p>
      {a.err && <p className="text-err text-sm">{a.err}</p>}
      {!url ? (
        <button className="btn btn-primary px-4" disabled={a.busy} onClick={() => a.run(async () => {
          const r = await api<{ url: string }>("/api/setup/admin-link", { method: "POST" });
          setUrl(r.url);
          window.open(r.url, "_blank");
        })}>Telegram'ni ulash</button>
      ) : (
        <p className="muted">Bot ochilmadimi? <a className="link" href={url} target="_blank" rel="noreferrer">Shu yerni bosing</a>. Start bosilgach, bu qadam o'zi yashil bo'ladi.</p>
      )}
    </div>
  );
}

function ChannelStep({ bot }: { bot: string | null }) {
  const [ch, setCh] = useState("");
  const [groups, setGroups] = useState<Group[]>([]);
  const [sel, setSel] = useState<string[]>(["uz", "world"]);
  const a = useAction();
  useEffect(() => { api<Group[]>("/api/catalog").then(setGroups).catch(() => {}); }, []);
  const toggle = (k: string) => setSel(sel.includes(k) ? sel.filter((x) => x !== k) : [...sel, k]);
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); a.run(async () => {
      const c = await api<{ id: number }>("/api/channels", { method: "POST", body: JSON.stringify({ channel: ch, groups: sel }) });
      setChannel(c.id);
      location.href = "/logo/";
    }); }}>
      <ol className="muted list-decimal space-y-1 pl-5">
        <li>Kanalingiz sozlamalarida <b>Administratorlar → Admin qo'shish</b> ni tanlang.</li>
        <li>{bot ? <b>@{bot}</b> : "Botingiz"}ni toping va unga <b>Xabar joylash</b> huquqini bering.</li>
        <li>Kanal manzilini yozing: <i>@kanal</i> yoki <i>t.me/kanal</i>. Yopiq kanal uchun -100… ID.</li>
      </ol>
      <input className="input" placeholder="@mening_kanalim" value={ch} onChange={(e) => setCh(e.target.value)} required />
      <div>
        <div className="label">Yangiliklar manbalari</div>
        <div className="grid gap-2 sm:grid-cols-2">
          {groups.map((g) => (
            <label key={g.key} className="glass flex cursor-pointer items-start gap-2 rounded-xl p-3">
              <input type="checkbox" className="mt-1" checked={sel.includes(g.key)} onChange={() => toggle(g.key)} />
              <span><span className="block font-semibold">{g.title}</span><span className="muted">{g.sources.join(", ")}</span></span>
            </label>
          ))}
        </div>
        <p className="muted mt-2">Keyin «Manbalar» bo'limida o'z manbalaringizni ham qo'shasiz.</p>
      </div>
      {a.err && <p className="text-err text-sm">{a.err}</p>}
      <button className="btn btn-primary px-4" disabled={a.busy}>{a.busy ? "Tekshirilmoqda…" : "Kanalni qo'shish"}</button>
    </form>
  );
}
