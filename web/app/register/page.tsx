"use client";
import Link from "next/link";
import { useState } from "react";
import TopBar from "@/components/TopBar";
import { api, setChannel, setToken } from "@/lib/api";

export default function Register() {
  const [f, setF] = useState({ name: "", login: "", password: "", again: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [agree, setAgree] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (f.password !== f.again) return setErr("Parollar bir xil emas");
    setBusy(true);
    setErr("");
    try {
      const r = await api<{ token: string }>("/api/register", {
        method: "POST", body: JSON.stringify({ name: f.name, login: f.login, password: f.password }),
      });
      setToken(r.token);
      setChannel(null);
      location.href = "/setup/";
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <TopBar />
      <div className="flex min-h-[calc(100vh-3.5rem)] items-center justify-center p-4">
        <form onSubmit={submit} className="card w-full max-w-md space-y-4 p-6">
          <div>
            <h1 className="text-2xl font-extrabold">Ro'yxatdan o'tish</h1>
            <p className="muted mt-1">Telegram kanalingizni AI yordamida avtomatik yuriting: yangilik yig'ish, o'zbekchaga yozish, rasm va logo, jadval bo'yicha chiqarish.</p>
          </div>
          <div>
            <label className="label" htmlFor="n">Ismingiz</label>
            <input id="n" className="input" value={f.name} onChange={set("name")} autoComplete="name" autoFocus required />
          </div>
          <div>
            <label className="label" htmlFor="l">Email yoki login</label>
            <input id="l" className="input" value={f.login} onChange={set("login")} autoComplete="username" required />
          </div>
          <div>
            <label className="label" htmlFor="p">Parol</label>
            <input id="p" className="input" type="password" minLength={8} value={f.password} onChange={set("password")} autoComplete="new-password" required />
            <p className="muted mt-1">Kamida 8 belgi</p>
          </div>
          <div>
            <label className="label" htmlFor="a">Parolni takrorlang</label>
            <input id="a" className="input" type="password" value={f.again} onChange={set("again")} autoComplete="new-password" required />
          </div>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-0.5" checked={agree} onChange={(e) => setAgree(e.target.checked)} required />
            <span><Link href="/terms/" className="link" target="_blank">Foydalanish shartlari</Link>ga roziman</span>
          </label>
          {err && <p className="text-err text-sm">{err}</p>}
          <button className="btn btn-primary w-full px-4" disabled={busy || !agree}>{busy ? "…" : "Ro'yxatdan o'tish"}</button>
          <p className="muted text-center">Akkauntingiz bormi? <Link href="/login/" className="link">Kirish</Link></p>
        </form>
      </div>
    </>
  );
}
