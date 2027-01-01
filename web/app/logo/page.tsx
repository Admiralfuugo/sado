"use client";
import { useEffect, useRef, useState } from "react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";

export default function Logo() {
  const [cfg, setCfg] = useState<any>(null);
  const [preview, setPreview] = useState("");
  const [msg, setMsg] = useState("");
  const [ver, setVer] = useState(0);
  const timer = useRef<any>();

  useEffect(() => { api("/api/settings").then(setCfg).catch((e) => setMsg(e.message)); }, []);
  useEffect(() => {
    if (!cfg) return;
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      try {
        const q = `scale=${cfg.logo_scale}&margin=${cfg.logo_margin}&opacity=${cfg.logo_opacity}`;
        const blob = await api<Blob>(`/api/logo/preview?${q}`);
        setPreview((old) => { if (old) URL.revokeObjectURL(old); return URL.createObjectURL(blob); });
      } catch (e: any) { setMsg(e.message); }
    }, 250);
  }, [cfg?.logo_scale, cfg?.logo_margin, cfg?.logo_opacity, ver]);

  async function upload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      await api("/api/logo", { method: "POST", body: fd });
      setMsg("Logo yuklandi ✅");
      setVer((v) => v + 1);
    } catch (e: any) { setMsg(e.message); }
  }
  async function save() {
    try {
      await api("/api/settings", { method: "PUT", body: JSON.stringify({
        logo_enabled: cfg.logo_enabled, logo_scale: cfg.logo_scale, logo_margin: cfg.logo_margin, logo_opacity: cfg.logo_opacity,
      }) });
      setMsg("Saqlandi ✅ — keyingi rasmlar shu sozlama bilan chiqadi");
    } catch (e: any) { setMsg(e.message); }
  }
  const set = (k: string, v: any) => setCfg({ ...cfg, [k]: v });

  if (!cfg) return <Shell><p className="muted">{msg || "Yuklanmoqda…"}</p></Shell>;
  return (
    <Shell>
      <h1 className="h1">Logo</h1>
      <div className="grid gap-4 md:grid-cols-[1fr_280px]">
        <div className="card">
          {preview ? <img src={preview} alt="Ko'rinish" className="w-full rounded-lg" /> : <p className="muted">Ko'rinish yuklanmoqda…</p>}
          <p className="muted mt-2">Logo har bir AI rasmning pastki o'ng burchagiga avtomatik qo'yiladi.</p>
        </div>
        <div className="card space-y-4">
          <div>
            <label className="label">Logo fayli (shaffof fonli PNG tavsiya etiladi)</label>
            <input type="file" accept="image/png,image/jpeg,image/webp" onChange={upload} className="text-sm" />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={!!cfg.logo_enabled} onChange={(e) => set("logo_enabled", e.target.checked)} /> Logoni qo'yish
          </label>
          <Slider label="O'lchami" value={cfg.logo_scale} min={0.05} max={0.35} step={0.01} fmt={(v) => `${Math.round(v * 100)}%`} onChange={(v) => set("logo_scale", v)} />
          <Slider label="Chetdan masofa" value={cfg.logo_margin} min={0} max={0.1} step={0.005} fmt={(v) => `${(v * 100).toFixed(1)}%`} onChange={(v) => set("logo_margin", v)} />
          <Slider label="Shaffoflik" value={cfg.logo_opacity} min={0.2} max={1} step={0.05} fmt={(v) => `${Math.round(v * 100)}%`} onChange={(v) => set("logo_opacity", v)} />
          <button className="btn btn-primary w-full" onClick={save}>💾 Saqlash</button>
          {msg && <p className="muted">{msg}</p>}
        </div>
      </div>
    </Shell>
  );
}

function Slider({ label, value, min, max, step, fmt, onChange }: { label: string; value: number; min: number; max: number; step: number; fmt: (v: number) => string; onChange: (v: number) => void }) {
  return (
    <div>
      <label className="label flex justify-between"><span>{label}</span><span>{fmt(value)}</span></label>
      <input type="range" className="w-full" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
    </div>
  );
}
