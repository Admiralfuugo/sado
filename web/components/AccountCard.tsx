"use client";
import { useEffect, useState } from "react";
import { api, setToken } from "@/lib/api";

export default function AccountCard() {
  const [username, setUsername] = useState("");
  const [current, setCurrent] = useState("");
  const [newUser, setNewUser] = useState("");
  const [pw1, setPw1] = useState("");
  const [pw2, setPw2] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api("/api/account").then((r) => { setUsername(r.username); setNewUser(r.username); }).catch(() => {});
  }, []);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    if (pw1 && pw1 !== pw2) return setMsg({ ok: false, text: "Yangi parollar mos kelmadi" });
    if (pw1 && pw1.length < 8) return setMsg({ ok: false, text: "Yangi parol kamida 8 belgi bo'lsin" });
    const changeUser = newUser.trim() && newUser.trim() !== username;
    if (!pw1 && !changeUser) return setMsg({ ok: false, text: "O'zgartirish kiritilmagan" });
    setBusy(true);
    try {
      const r = await api("/api/account", {
        method: "PUT",
        body: JSON.stringify({ current_password: current, new_username: changeUser ? newUser.trim() : null, new_password: pw1 || null }),
      });
      setToken(r.token);
      setUsername(r.username);
      setCurrent(""); setPw1(""); setPw2("");
      setMsg({ ok: true, text: "Saqlandi ✅ Boshqa qurilmalardagi sessiyalar yopildi." });
    } catch (e: any) {
      setMsg({ ok: false, text: e.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save} className="card">
      <h2 className="mb-1 font-semibold">🔐 Hisob: login va parol</h2>
      <p className="muted mb-4">Joriy login: <b>{username || "…"}</b></p>
      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <label className="label">Yangi login</label>
          <input className="input" value={newUser} onChange={(e) => setNewUser(e.target.value)} autoComplete="username" />
        </div>
        <div>
          <label className="label">Joriy parol *</label>
          <input className="input" type="password" value={current} onChange={(e) => setCurrent(e.target.value)} autoComplete="current-password" required />
        </div>
        <div>
          <label className="label">Yangi parol</label>
          <input className="input" type="password" value={pw1} onChange={(e) => setPw1(e.target.value)} autoComplete="new-password" placeholder="kamida 8 belgi" />
        </div>
        <div>
          <label className="label">Yangi parolni takrorlang</label>
          <input className="input" type="password" value={pw2} onChange={(e) => setPw2(e.target.value)} autoComplete="new-password" />
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <button className="btn btn-primary" disabled={busy}>Hisobni yangilash</button>
        {msg && <span className={`text-sm ${msg.ok ? "text-ok" : "text-err"}`}>{msg.text}</span>}
      </div>
    </form>
  );
}
