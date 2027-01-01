"use client";
import Link from "next/link";
import { useState } from "react";
import TopBar from "@/components/TopBar";
import { api, setToken } from "@/lib/api";

export default function Login() {
  const [user, setUser] = useState("");
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const r = await api<{ token: string }>("/api/login", { method: "POST", body: JSON.stringify({ username: user, password: pw }) });
      setToken(r.token);
      location.href = "/";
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
        <form onSubmit={submit} className="card w-full max-w-md space-y-5 p-6">
          <h1 className="text-2xl font-extrabold">Kirish</h1>
          <div>
            <label className="label" htmlFor="u">Email yoki login</label>
            <input id="u" className="input" value={user} onChange={(e) => setUser(e.target.value)} autoComplete="username" autoFocus required />
          </div>
          <div>
            <label className="label" htmlFor="p">Parol</label>
            <input id="p" className="input" type="password" value={pw} onChange={(e) => setPw(e.target.value)} autoComplete="current-password" required />
          </div>
          {err && <p className="text-err text-sm">{err}</p>}
          <button className="btn btn-primary w-full px-4" disabled={busy}>Kirish</button>
          <div className="flex justify-between text-sm">
            <Link href="/register/" className="link">Ro'yxatdan o'tish</Link>
            <Link href="/reset/" className="link">Parolni unutdim</Link>
          </div>
        </form>
      </div>
    </>
  );
}
