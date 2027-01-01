"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Landing from "@/components/Landing";
import Shell from "@/components/Shell";
import { api, getToken } from "@/lib/api";

const CHECKS: [string, string][] = [
  ["bot", "Bot tokeni"], ["admin", "Admin Telegram ID"], ["channel", "Kanal ID"],
  ["ai", "Matn AI kaliti (Gemini)"], ["image", "Rasm AI kaliti"], ["logo", "Logo"],
];

export default function Home() {
  // Kirmagan mehmonga platforma haqida sahifa, kirganga boshqaruv paneli
  const [guest, setGuest] = useState<boolean | null>(null);
  useEffect(() => setGuest(!getToken()), []);
  if (guest === null) return null;
  return guest ? <Landing /> : <Dashboard />;
}

function Dashboard() {
  const [st, setSt] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const load = () => api("/api/status").then(setSt).catch((e) => setMsg(e.message));
  useEffect(() => { load(); const t = setInterval(load, 20000); return () => clearInterval(t); }, []);

  async function act(path: string, label: string) {
    setMsg(`${label}…`);
    try {
      const r = await api(path, { method: "POST" });
      setMsg(r.message || (path.includes("test") ? Object.values(r).join(" · ") : `${label}: tayyor ✅`));
      load();
    } catch (e: any) { setMsg(`${label}: ${e.message}`); }
  }
  async function togglePause() {
    await api("/api/settings", { method: "PUT", body: JSON.stringify({ paused: !st.paused }) });
    load();
  }

  return (
    <Shell>
      <h1 className="h1">Bosh sahifa {st && <span className="muted font-normal">— {st.channel_name}</span>}</h1>
      {st && (
        <>
          <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Bugun chiqdi" value={st.today_published} />
            <Stat label="Tasdiq kutmoqda" value={st.pending} href="/posts/?s=pending" />
            <Stat label="Navbatda" value={st.approved} href="/posts/?s=approved" />
            <Stat label="Bugungi yangiliklar" value={st.news_today} />
          </div>
          <div className="card mb-4 flex flex-wrap items-center gap-3">
            <span className={`pill ${st.bot_running ? "pill-ok" : "pill-err"}`}>
              {st.bot_running ? `Bot ishlayapti: @${st.bot_username}` : st.bot_error || "Bot ishlamayapti"}
            </span>
            <span className="muted">Rejim: <b>{st.mode === "auto" ? "To'liq avtomatik" : "Tasdiqlash bilan"}</b></span>
            <span className="muted">Oxirgi yig'ish: {st.last_collect ? new Date(st.last_collect + "Z").toLocaleTimeString() : "—"}</span>
            <button className={`btn ml-auto ${st.paused ? "btn-primary" : ""}`} onClick={togglePause}>
              {st.paused ? "▶️ Davom ettirish" : "⏸ Pauza"}
            </button>
          </div>
          {CHECKS.some(([k]) => !st.configured[k]) && (
            <div className="card warn mb-4">
              <b>Sozlash kerak:</b>{" "}
              {CHECKS.filter(([k]) => !st.configured[k]).map(([, l]) => l).join(", ")} —{" "}
              <Link className="post-text" href="/settings/">Sozlamalarga o'tish</Link>
            </div>
          )}
        </>
      )}
      <div className="card">
        <h2 className="mb-3 font-semibold">Tezkor amallar</h2>
        <div className="flex flex-wrap gap-2">
          <button className="btn" onClick={() => act("/api/actions/collect", "Yangiliklarni yig'ish")}>📡 Yangiliklarni hozir yig'ish</button>
          <button className="btn" onClick={() => act("/api/actions/poll", "So'rovnoma")}>📊 So'rovnoma yaratish</button>
          <button className="btn" onClick={() => act("/api/actions/digest", "Dayjest")}>📰 Dayjest yaratish</button>
          <button className="btn" onClick={() => act("/api/actions/test-bot", "Bot tekshiruvi")}>🤖 Botni tekshirish</button>
        </div>
        {msg && <p className="muted mt-3">{msg}</p>}
      </div>
    </Shell>
  );
}

function Stat({ label, value, href }: { label: string; value: number; href?: string }) {
  const body = (<><div className="muted">{label}</div><div className="gradient-text mt-1 text-3xl font-extrabold">{value}</div></>);
  return href ? <Link href={href} className="card transition hover:-translate-y-0.5">{body}</Link> : <div className="card">{body}</div>;
}
