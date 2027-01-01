"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";

type Src = { id: number; name: string; url: string; enabled: boolean; last_error: string | null };

export default function Sources() {
  const [list, setList] = useState<Src[]>([]);
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => api<Src[]>("/api/sources").then(setList).catch((e) => setMsg(e.message));
  useEffect(() => { load(); }, []);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api("/api/sources", { method: "POST", body: JSON.stringify({ name, url, enabled: true }) });
      setName(""); setUrl(""); setMsg(""); load();
    } catch (e: any) { setMsg(e.message); }
  }
  async function toggle(s: Src) {
    await api(`/api/sources/${s.id}`, { method: "PUT", body: JSON.stringify({ ...s, enabled: !s.enabled }) });
    load();
  }
  async function remove(s: Src) {
    if (!confirm(`${s.name} o'chirilsinmi?`)) return;
    await api(`/api/sources/${s.id}`, { method: "DELETE" });
    load();
  }

  return (
    <Shell>
      <h1 className="h1">Yangilik manbalari (RSS)</h1>
      <form onSubmit={add} className="card mb-4 grid gap-3 md:grid-cols-[200px_1fr_auto]">
        <input className="input" placeholder="Nomi (masalan: Kun.uz)" value={name} onChange={(e) => setName(e.target.value)} required />
        <input className="input" placeholder="RSS havola: https://…/rss" value={url} onChange={(e) => setUrl(e.target.value)} required type="url" />
        <button className="btn btn-primary">➕ Qo'shish</button>
      </form>
      {msg && <p className="text-err mb-3 text-sm">{msg}</p>}
      <div className="card divider p-0">
        {list.map((s) => (
          <div key={s.id} className="flex flex-wrap items-center gap-3 p-3">
            <input type="checkbox" checked={s.enabled} onChange={() => toggle(s)} className="h-4 w-4" />
            <div className="min-w-0 flex-1">
              <div className="font-medium">{s.name}</div>
              <div className="muted truncate">{s.url}</div>
              {s.last_error && <div className="text-err text-xs">⚠️ {s.last_error}</div>}
            </div>
            <button className="btn" onClick={() => remove(s)}>🗑</button>
          </div>
        ))}
      </div>
    </Shell>
  );
}
