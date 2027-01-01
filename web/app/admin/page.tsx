"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";

type Chan = { id: number; name: string; channel_id: string; active: boolean; paused: boolean; published_7d: number; problems: string[] };
type U = { id: number; login: string; name: string; superadmin: boolean; blocked: boolean; created_at: string; bot: string | null; problems: string[]; channels: Chan[] };
type Data = { totals: Record<string, number>; users: U[] };

export default function Admin() {
  const [d, setD] = useState<Data | null>(null);
  const [err, setErr] = useState("");
  const [q, setQ] = useState("");
  const [onlyBad, setOnlyBad] = useState(false);
  const load = () => api<Data>("/api/admin/overview").then(setD).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  async function block(u: U) {
    const verb = u.blocked ? "blokdan chiqarilsinmi" : "bloklansinmi? U kira olmaydi, boti va kanallari to'xtaydi";
    if (!confirm(`${u.name || u.login} ${verb}?`)) return;
    try {
      await api(`/api/admin/users/${u.id}/block?blocked=${!u.blocked}`, { method: "POST" });
      load();
    } catch (e: any) { alert(e.message); }
  }

  const bad = (u: U) => u.problems.length > 0 || u.channels.some((c) => c.problems.length > 0);
  const list = (d?.users || []).filter((u) =>
    (!onlyBad || bad(u)) &&
    (!q || `${u.name} ${u.login} ${u.channels.map((c) => c.name + c.channel_id).join(" ")}`.toLowerCase().includes(q.toLowerCase())));

  return (
    <Shell>
      <h1 className="h1">Platforma</h1>
      {err && <p className="text-err">{err}</p>}
      {d && (
        <>
          <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
            <Tile label="Foydalanuvchilar" value={d.totals.users} />
            <Tile label="Faol kanallar" value={`${d.totals.active_channels} / ${d.totals.channels}`} />
            <Tile label="7 kunda chiqqan postlar" value={d.totals.published_7d} />
            <Tile label="Muammosi bor" value={d.totals.with_problems} warn={d.totals.with_problems > 0} />
          </div>
          <div className="card mb-4 flex flex-wrap items-center gap-3">
            <input className="input !w-auto flex-1" placeholder="Ism, login yoki kanal bo'yicha qidirish" value={q} onChange={(e) => setQ(e.target.value)} />
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={onlyBad} onChange={(e) => setOnlyBad(e.target.checked)} />Faqat muammolilar
            </label>
            <button className="btn" onClick={load}>Yangilash</button>
          </div>
          <div className="space-y-3">
            {list.map((u) => (
              <div key={u.id} className={`card ${u.blocked ? "opacity-60" : ""}`}>
                <div className="flex flex-wrap items-center gap-2">
                  <b>{u.name || u.login}</b>
                  <span className="muted">{u.login}</span>
                  {u.superadmin && <span className="pill pill-ok">Administrator</span>}
                  {u.blocked && <span className="pill pill-err">Bloklangan</span>}
                  <span className="muted">· {u.bot ? `@${u.bot}` : "bot yo'q"} · {new Date(u.created_at).toLocaleDateString()} dan beri</span>
                  {!u.superadmin && (
                    <button className={`btn ml-auto ${u.blocked ? "" : "btn-danger"}`} onClick={() => block(u)}>
                      {u.blocked ? "Blokdan chiqarish" : "Bloklash"}
                    </button>
                  )}
                </div>
                {u.problems.length > 0 && <p className="text-err mt-2 text-sm">⚠️ {u.problems.join(" · ")}</p>}
                {u.channels.length === 0 ? (
                  <p className="muted mt-2">Kanal hali qo'shilmagan</p>
                ) : (
                  <div className="divider mt-3">
                    {u.channels.map((c) => (
                      <div key={c.id} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-2 text-sm">
                        <span className="font-semibold">📣 {c.name}</span>
                        <span className="muted">{c.channel_id || "ID yo'q"}</span>
                        {c.paused && <span className="pill">Pauza</span>}
                        <span className="muted ml-auto">7 kunda {c.published_7d} ta post</span>
                        {c.problems.map((p) => <p key={p} className="text-err w-full">⚠️ {p}</p>)}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {list.length === 0 && <p className="muted">Hech kim topilmadi</p>}
          </div>
        </>
      )}
    </Shell>
  );
}

function Tile({ label, value, warn }: { label: string; value: number | string; warn?: boolean }) {
  return (
    <div className={`card ${warn ? "warn" : ""}`}>
      <div className="muted">{label}</div>
      <div className="gradient-text mt-1 text-3xl font-extrabold">{value}</div>
    </div>
  );
}
