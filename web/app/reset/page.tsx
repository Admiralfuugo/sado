"use client";
import Link from "next/link";
import { useState } from "react";
import TopBar from "@/components/TopBar";
import { api, setToken } from "@/lib/api";

export default function Reset() {
  const [login, setLogin] = useState("");
  const [sent, setSent] = useState("");
  const [code, setCode] = useState("");
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setErr("");
    try { await fn(); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  const start = (e: React.FormEvent) => {
    e.preventDefault();
    run(async () => {
      const r = await api<{ message: string }>("/api/reset/start", { method: "POST", body: JSON.stringify({ login }) });
      setSent(r.message);
    });
  };
  const finish = (e: React.FormEvent) => {
    e.preventDefault();
    run(async () => {
      const r = await api<{ token: string }>("/api/reset/finish", { method: "POST", body: JSON.stringify({ login, code, password: pw }) });
      setToken(r.token);
      location.href = "/";
    });
  };

  return (
    <>
      <TopBar />
      <div className="flex min-h-[calc(100vh-3.5rem)] items-center justify-center p-4">
        <div className="card w-full max-w-md space-y-4 p-6">
          <h1 className="text-2xl font-extrabold">Parolni tiklash</h1>
          {!sent ? (
            <form onSubmit={start} className="space-y-4">
              <p className="muted">Tiklash kodi akkauntingizga ulangan Telegram botingizga yuboriladi.</p>
              <div>
                <label className="label" htmlFor="l">Email yoki login</label>
                <input id="l" className="input" value={login} onChange={(e) => setLogin(e.target.value)} autoFocus required />
              </div>
              {err && <p className="text-err text-sm">{err}</p>}
              <button className="btn btn-primary w-full px-4" disabled={busy}>Kod yuborish</button>
            </form>
          ) : (
            <form onSubmit={finish} className="space-y-4">
              <p className="muted">{sent}</p>
              <div>
                <label className="label" htmlFor="c">Kod</label>
                <input id="c" className="input" inputMode="numeric" value={code} onChange={(e) => setCode(e.target.value)} autoFocus required />
              </div>
              <div>
                <label className="label" htmlFor="p">Yangi parol</label>
                <input id="p" className="input" type="password" minLength={8} value={pw} onChange={(e) => setPw(e.target.value)} autoComplete="new-password" required />
              </div>
              {err && <p className="text-err text-sm">{err}</p>}
              <button className="btn btn-primary w-full px-4" disabled={busy}>Parolni o'zgartirish</button>
            </form>
          )}
          <p className="muted">Bot hali ulanmagan bo'lsa, kodni ololmaysiz. Unda platforma administratoriga murojaat qiling.</p>
          <p className="muted text-center"><Link href="/login/" className="link">Kirish sahifasiga qaytish</Link></p>
        </div>
      </div>
    </>
  );
}
