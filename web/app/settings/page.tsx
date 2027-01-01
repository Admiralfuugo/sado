"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import AccountCard from "@/components/AccountCard";
import { api } from "@/lib/api";

type F = {
  key: string; label: string; hint?: string;
  type?: "text" | "password" | "number" | "time" | "bool" | "mode" | "list" | "select";
  options?: [string, string][];
  when?: [string, ...string[]]; // faqat shu sozlama shu qiymatlardan birida bo'lsa ko'rinadi
};

const GROUPS: { title: string; fields: F[] }[] = [
  { title: "📢 Kanal", fields: [
    { key: "channel_name", label: "Kanal nomi" },
    { key: "channel_id", label: "Kanal ID", hint: "@tezkorxabar_uz yoki -100… (bot kanalga admin bo'lishi kerak)" },
    { key: "channel_link", label: "Kanal havolasi", hint: "https://t.me/tezkorxabar_uz — postlar imzosida" },
    { key: "instagram_link", label: "Instagram havolasi", hint: "https://instagram.com/sado_365 — bo'lsa, post ostida «✈️ Telegram | 📸 Instagram»" },
  ]},
  { title: "🤖 Telegram bot", fields: [
    { key: "bot_token", label: "Bot tokeni", type: "password", hint: "@BotFather → /newbot → tokenni shu yerga qo'ying" },
    { key: "admin_chat_id", label: "Admin Telegram ID", hint: "Botga /start yozing — u ID'ingizni aytadi" },
  ]},
  { title: "🧠 Matn AI", fields: [
    { key: "text_provider", label: "Matn provayderi", type: "select", options: [["gemini", "Google Gemini (bepul)"], ["claude", "Claude (pullik)"]] },
    { key: "gemini_api_key", label: "Gemini API kaliti", type: "password", hint: "aistudio.google.com → Get API key (bepul)", when: ["text_provider", "gemini"] },
    { key: "gemini_model", label: "Gemini modeli", hint: "Masalan: gemini-3.5-flash-lite", when: ["text_provider", "gemini"] },
    { key: "anthropic_api_key", label: "Claude (Anthropic) API kaliti", type: "password", hint: "console.anthropic.com", when: ["text_provider", "claude"] },
    { key: "anthropic_model", label: "Claude modeli", when: ["text_provider", "claude"] },
  ]},
  { title: "🖼 Rasm AI", fields: [
    { key: "images_enabled", label: "Rasm yaratish", type: "bool", hint: "O'chirilsa, maqolaning o'z rasmi ishlatiladi" },
    { key: "image_provider", label: "Rasm provayderi", type: "select", hint: "Kartochka: fon, sarlavha va logo. AI xizmati ishlamasa, Pollinations, maqola rasmi, oxirida kartochka ishlatiladi",
      options: [["card", "SADO kartochka (bepul, kalitsiz)"], ["cloudflare", "Cloudflare FLUX (bepul limit)"], ["pollinations", "Pollinations (bepul, kalitsiz)"], ["openai", "OpenAI (pullik)"]] },
    { key: "card_background", label: "Kartochka foni", type: "select", when: ["image_provider", "card"],
      hint: "AI fon uchun pastga Cloudflare kalitini kiriting. Kalitsiz Pollinations ishlatiladi: sekinroq va o'z yozuvi bilan",
      options: [["ai", "Post mazmuniga mos AI rasm"], ["plain", "Oddiy ko'k fon (darhol tayyor)"]] },
    { key: "cf_account_id", label: "Cloudflare Account ID", hint: "dash.cloudflare.com → o'ng tomonda Account ID", when: ["image_provider", "card", "cloudflare"] },
    { key: "cf_api_token", label: "Cloudflare API token", type: "password", hint: "My Profile → API Tokens → \"Workers AI\" shabloni", when: ["image_provider", "card", "cloudflare"] },
    { key: "cf_image_model", label: "Cloudflare modeli", when: ["image_provider", "cloudflare"] },
    { key: "openai_api_key", label: "OpenAI API kaliti", type: "password", hint: "platform.openai.com", when: ["image_provider", "openai"] },
    { key: "image_model", label: "OpenAI rasm modeli", when: ["image_provider", "openai"] },
  ]},
  { title: "⏱ Ish rejimi va jadval", fields: [
    { key: "mode", label: "Rejim", type: "mode" },
    { key: "posts_per_day", label: "Kuniga yangilik soni", type: "number" },
    { key: "min_interval_min", label: "Postlar orasidagi minimal vaqt (daqiqa)", type: "number" },
    { key: "active_from", label: "Ish boshlanishi", type: "time" },
    { key: "active_to", label: "Ish tugashi", type: "time" },
    { key: "min_score", label: "Minimal muhimlik bahosi (1-10)", type: "number" },
    { key: "digest_enabled", label: "Kunlik dayjest", type: "bool" },
    { key: "digest_time", label: "Dayjest vaqti", type: "time" },
    { key: "polls_enabled", label: "So'rovnoma / viktorina", type: "bool" },
    { key: "poll_times", label: "So'rovnoma vaqtlari", type: "list", hint: "Vergul bilan: 13:00, 18:00" },
    { key: "timezone", label: "Vaqt zonasi" },
  ]},
];

export default function Settings() {
  const [s, setS] = useState<any>(null);
  const [msg, setMsg] = useState("");
  useEffect(() => { api("/api/settings").then(setS).catch((e) => setMsg(e.message)); }, []);
  const set = (k: string, v: any) => setS({ ...s, [k]: v });

  async function save() {
    setMsg("Saqlanmoqda…");
    try {
      const body = { ...s, poll_times: typeof s.poll_times === "string" ? s.poll_times.split(",").map((x: string) => x.trim()).filter(Boolean) : s.poll_times };
      const r = await api("/api/settings", { method: "PUT", body: JSON.stringify(body) });
      setS(r.settings);
      setMsg(r.changed.length ? `Saqlandi ✅ (${r.changed.length} ta o'zgarish)` : "O'zgarish yo'q");
    } catch (e: any) { setMsg(e.message); }
  }

  if (!s) return <Shell><p className="muted">{msg || "Yuklanmoqda…"}</p></Shell>;
  return (
    <Shell>
      <h1 className="h1">Sozlamalar</h1>
      <div className="space-y-4">
        {GROUPS.map((g) => (
          <div key={g.title} className="card">
            <h2 className="mb-3 font-semibold">{g.title}</h2>
            <div className="grid gap-4 md:grid-cols-2">
              {g.fields.filter((f) => !f.when || f.when.slice(1).includes(s[f.when[0]])).map((f) => <Field key={f.key} f={f} value={s[f.key]} onChange={(v) => set(f.key, v)} />)}
            </div>
          </div>
        ))}
      </div>
      <div className="glass sticky bottom-4 mt-4 flex items-center gap-3 rounded-2xl p-3">
        <button className="btn btn-primary" onClick={save}>💾 Saqlash</button>
        <span className="muted">{msg}</span>
      </div>
      <div className="mt-6"><AccountCard /></div>
    </Shell>
  );
}

function Field({ f, value, onChange }: { f: F; value: any; onChange: (v: any) => void }) {
  let input;
  if (f.type === "bool") {
    input = (
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} className="h-4 w-4" /> Yoqilgan
      </label>
    );
  } else if (f.type === "mode") {
    input = (
      <select className="input" value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="approval">Tasdiqlash bilan (postlar avval sizga keladi)</option>
        <option value="auto">To'liq avtomatik</option>
      </select>
    );
  } else if (f.type === "select") {
    input = (
      <select className="input" value={value} onChange={(e) => onChange(e.target.value)}>
        {f.options!.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    );
  } else if (f.type === "list") {
    input = <input className="input" value={Array.isArray(value) ? value.join(", ") : value} onChange={(e) => onChange(e.target.value)} />;
  } else if (f.type === "number") {
    input = <input className="input" type="number" value={value} onChange={(e) => onChange(Number(e.target.value))} />;
  } else {
    input = (
      <input className="input" type={f.type === "time" ? "time" : f.type === "password" ? "password" : "text"}
        value={value ?? ""} placeholder={f.type === "password" ? "Yangi qiymat kiriting" : ""}
        onChange={(e) => onChange(e.target.value)} autoComplete="off" />
    );
  }
  return (
    <div>
      <label className="label">{f.label}</label>
      {input}
      {f.hint && <p className="muted mt-1 text-xs">{f.hint}</p>}
    </div>
  );
}
