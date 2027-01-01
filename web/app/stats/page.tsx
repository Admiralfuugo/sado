"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { DayBars, GrowthChart, Mark, Pt, dm, fmt, hm, signed } from "@/components/Charts";
import { api, STATUS_LABELS } from "@/lib/api";

type Change = { delta: number; percent: number; since: string; full: boolean } | null;
type After = { delta: number | null; state: "waiting" | "done" };
type Impact = Mark & { kind: string; link: string; before: number | null; now: number | null; h1: After; h6: After; h24: After };
type Data = {
  range: string; current: number | null; updated_at: string | null; change_24h: Change; change_7d: Change;
  series: Pt[]; daily: { date: string; delta: number }[]; impact: Impact[];
  posts_per_day: { date: string; news: number; poll: number; digest: number }[];
  posts_total: number; by_status: Record<string, number>;
};

const RANGES: [string, string][] = [["24h", "24 soat"], ["7d", "7 kun"], ["30d", "30 kun"]];
const KIND: Record<string, string> = { news: "Yangilik", poll: "So'rovnoma", digest: "Dayjest" };
const when = (s: string) => { const d = new Date(s); return `${dm(d)} ${hm(d)}`; };

export default function Stats() {
  const [range, setRange] = useState("24h");
  const [d, setD] = useState<Data | null>(null);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    let live = true;
    const load = () => api<Data>(`/api/stats?range=${range}`)
      .then((r) => { if (live) { setD(r); setMsg(""); } })
      .catch((e) => { if (live) setMsg(e.message); });
    load();
    const t = setInterval(load, 60000);
    return () => { live = false; clearInterval(t); };
  }, [range]);

  if (!d) return <Shell><p className="muted">{msg || "Yuklanmoqda…"}</p></Shell>;
  const label = RANGES.find(([k]) => k === d.range)![1];
  return (
    <Shell>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <h1 className="h1 !mb-0">Statistika</h1>
        {d.updated_at && <span className="muted">Oxirgi o'lchov: {when(d.updated_at)}</span>}
      </div>
      <div className="mb-4 flex gap-1" role="group" aria-label="Davr">
        {RANGES.map(([k, l]) => (
          <button key={k} aria-pressed={range === k} className={`btn ${range === k ? "btn-primary" : ""}`} onClick={() => setRange(k)}>{l}</button>
        ))}
      </div>
      {msg && <p className="text-err mb-3 text-sm">{msg}</p>}

      <div className="transition-opacity" style={{ opacity: d.range === range ? 1 : 0.5 }}>
        <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Tile label="Obunachilar" value={d.current != null ? fmt(d.current) : "—"} />
          <ChangeTile label="Oxirgi 24 soat" c={d.change_24h} />
          <ChangeTile label="Oxirgi 7 kun" c={d.change_7d} />
          <Tile label={`Chiqqan postlar, ${label}`} value={fmt(d.posts_total)} />
        </div>

        <section className="card mb-4">
          <h2 className="font-semibold">Obunachilar soni</h2>
          <p className="muted mb-3 text-xs">Har 10 daqiqada o'lchanadi. Chiziqdagi nuqtalar post chiqqan vaqtni bildiradi.</p>
          {d.series.length > 1
            ? <GrowthChart data={d.series} marks={d.impact} longRange={d.range === "30d"} />
            : <p className="muted">Grafik uchun kamida 2 ta o'lchov kerak.</p>}
        </section>

        <section className="card mb-4">
          <h2 className="font-semibold">Postdan keyingi o'zgarish</h2>
          <p className="muted mb-3 text-xs">Post chiqishidan oldingi songa nisbatan obunachilar qanchaga o'zgargani. Boshqa sabablar ham ta'sir qilishi mumkin.</p>
          {d.impact.length ? (
            <div className="overflow-x-auto">
              <table className="stat-table">
                <thead><tr><th>Post</th><th>Oldin</th><th>1 soat</th><th>6 soat</th><th>24 soat</th><th>Hozirgacha</th></tr></thead>
                <tbody>
                  {d.impact.map((p) => (
                    <tr key={p.id}>
                      <td>
                        {p.link ? <a href={p.link} target="_blank" rel="noreferrer" className="font-semibold hover:underline">{p.title}</a> : <b>{p.title}</b>}
                        <div className="muted text-xs">{KIND[p.kind]} · {when(p.published_at)}</div>
                      </td>
                      <td>{p.before != null ? fmt(p.before) : "—"}</td>
                      <td><Delta a={p.h1} /></td><td><Delta a={p.h6} /></td><td><Delta a={p.h24} /></td>
                      <td><Delta a={{ delta: p.now, state: "done" }} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <p className="muted">Bu davrda post chiqmagan.</p>}
        </section>

        <div className="mb-4 grid gap-4 lg:grid-cols-2">
          <section className="card">
            <h2 className="mb-3 font-semibold">Kunlik o'sish</h2>
            {d.daily.length
              ? <DayBars isChange unit="obunachi" data={d.daily.map((x) => ({ date: x.date, value: x.delta }))} />
              : <p className="muted">Hali o'lchov yo'q.</p>}
          </section>
          <section className="card">
            <h2 className="mb-3 font-semibold">Kunlik postlar</h2>
            {d.posts_per_day.length
              ? <DayBars unit="post" data={d.posts_per_day.map((x) => ({
                  date: x.date, value: x.news + x.poll + x.digest,
                  detail: `${x.news} yangilik, ${x.poll} so'rovnoma, ${x.digest} dayjest`,
                }))} />
              : <p className="muted">Bu davrda post chiqmagan.</p>}
          </section>
        </div>

        <section className="card">
          <h2 className="mb-2 font-semibold">Barcha postlar holati</h2>
          <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
            {Object.entries(d.by_status).map(([k, v]) => <span key={k}><span className="muted">{STATUS_LABELS[k] || k}</span> <b>{v}</b></span>)}
          </div>
        </section>
      </div>
    </Shell>
  );
}

function Tile({ label, value, children }: { label: string; value: string; children?: React.ReactNode }) {
  return (
    <div className="card">
      <div className="muted">{label}</div>
      <div className="mt-1 text-2xl font-bold md:text-3xl">{value}</div>
      {children}
    </div>
  );
}

function ChangeTile({ label, c }: { label: string; c: Change }) {
  if (!c) return <Tile label={label} value="—"><div className="muted text-xs">Ma'lumot yig'ilmoqda</div></Tile>;
  return (
    <Tile label={label} value={signed(c.delta)}>
      <div className="mt-1 flex flex-wrap gap-x-2 text-xs">
        <span className={c.delta > 0 ? "text-ok" : c.delta < 0 ? "text-err" : ""}>
          {c.delta > 0 ? "▲" : c.delta < 0 ? "▼" : "●"} {Math.abs(c.percent).toFixed(2)}%
        </span>
        {!c.full && <span style={{ color: "var(--muted)" }}>{when(c.since)} dan beri</span>}
      </div>
    </Tile>
  );
}

function Delta({ a }: { a: After }) {
  if (a.state === "waiting") return <span className="muted">kutilmoqda</span>;
  if (a.delta == null) return <span className="muted" title="Shu paytda o'lchov bo'lmagan">—</span>;
  return (
    <span className={`font-semibold ${a.delta > 0 ? "text-ok" : a.delta < 0 ? "text-err" : ""}`}>
      {a.delta > 0 ? "▲ " : a.delta < 0 ? "▼ " : ""}{signed(a.delta)}
    </span>
  );
}
