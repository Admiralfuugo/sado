"use client";
import { useEffect, useRef, useState } from "react";
import { api, Post } from "@/lib/api";

type ImageMode = "card" | "upload" | "ai" | "none";
const MODES: [ImageMode, string][] = [["card", "Kartochka"], ["upload", "Rasm yuklash"], ["ai", "AI rasm"], ["none", "Rasmsiz"]];

/** **qalin** va [matn](https://…) belgilarini ko'rinishda chizadi (server ham shu qoidani ishlatadi). */
function Rich({ text }: { text: string }) {
  return <>{text.split(/(\*\*[^*\n]+\*\*|\[[^[\]\n]+\]\(https?:\/\/[^\s()]+\))/g).map((s, i) => {
    if (i % 2 === 0) return s;
    if (s.startsWith("**")) return <b key={i}>{s.slice(2, -2)}</b>;
    const m = s.match(/^\[(.+)\]\((.+)\)$/)!;
    return <a key={i} href={m[2]} target="_blank" rel="noreferrer">{m[1]}</a>;
  })}</>;
}

export default function NewPost({ onClose, onDone }: { onClose: () => void; onDone: (status: string, note: string) => void }) {
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [mode, setMode] = useState<ImageMode>("card");
  const [file, setFile] = useState<File | null>(null);
  const [url, setUrl] = useState("");
  const [prompt, setPrompt] = useState("");
  const [logo, setLogo] = useState(true);
  const [sign, setSign] = useState(true);
  const [channel, setChannel] = useState("");
  const [aiCard, setAiCard] = useState(false);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const area = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { api("/api/settings").then((s) => { setChannel(s.channel_name); setAiCard(s.card_background === "ai"); }).catch(() => {}); }, []);
  useEffect(() => {
    if (!file) { setUrl(""); return; }
    const u = URL.createObjectURL(file);
    setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);

  const plain = body.trim().replace(/\*\*([^*\n]+)\*\*/g, "$1").replace(/\[([^[\]\n]+)\]\(https?:\/\/[^\s()]+\)/g, "$1");
  const length = [title.trim(), plain, sign ? `👉 ${channel}` : ""].filter(Boolean).join("\n\n").length;
  const limit = mode === "none" ? 4096 : 1024;
  const problem = !title.trim() && !body.trim() ? "Sarlavha yoki matn yozing"
    : length > limit ? `Matn ${length - limit} belgiga uzun`
    : mode === "upload" && !file ? "Rasm tanlang yoki «Rasmsiz»ni bosing" : "";

  function wrap(kind: "bold" | "link") {
    const t = area.current!;
    const [a, b] = [t.selectionStart, t.selectionEnd];
    const sel = body.slice(a, b) || "matn";
    let out = `**${sel}**`;
    if (kind === "link") {
      const href = window.prompt("Havola manzili", "https://");
      if (!href || !/^https?:\/\/[^\s()]+$/.test(href)) { if (href) setErr("Havola https:// bilan boshlanishi kerak"); return; }
      out = `[${sel}](${href})`;
    }
    setBody(body.slice(0, a) + out + body.slice(b));
    t.focus();
  }

  async function submit(action: "draft" | "queue" | "now") {
    if (action === "now" && !confirm("Post hozir kanalga chiqadi. Davom etasizmi?")) return;
    setErr("");
    setBusy(mode === "ai" || (mode === "card" && aiCard) ? "AI rasm chizilmoqda, 3 daqiqagacha kuting…" : "Saqlanmoqda…");
    const f = new FormData();
    f.set("title", title); f.set("body", body); f.set("image_mode", mode); f.set("image_prompt", prompt);
    f.set("with_logo", String(logo)); f.set("with_signature", String(sign)); f.set("queue", String(action === "queue"));
    if (mode === "upload" && file) f.set("file", file);
    try {
      const p = await api<Post>("/api/posts", { method: "POST", body: f });
      if (action === "queue") return onDone("approved", "Post navbatga qo'yildi. Jadval bo'yicha o'zi chiqadi.");
      if (action === "draft") return onDone("pending", "Post saqlandi va tasdiq kutmoqda.");
      try {
        await api(`/api/posts/${p.id}/publish`, { method: "POST" });
        onDone("published", "Post kanalga chiqdi.");
      } catch (e: any) {
        onDone("failed", `Post saqlandi, lekin kanalga chiqmadi: ${e.message}`);
      }
    } catch (e: any) { setErr(e.message); setBusy(""); }
  }

  return (
    <section className="card mb-6">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-bold">Yangi post</h2>
        <button className="btn" onClick={onClose} disabled={!!busy}>Yopish</button>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <fieldset disabled={!!busy} className="min-w-0 space-y-4">
          <div>
            <label className="label" htmlFor="np-title">Sarlavha</label>
            <input id="np-title" className="input" value={title} maxLength={300} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div>
            <div className="mb-1.5 flex items-end justify-between gap-2">
              <label className="text-sm font-semibold" htmlFor="np-body">Matn</label>
              <div className="flex gap-1">
                <button type="button" className="btn !px-2.5 !py-1" onClick={() => wrap("bold")}>Qalin</button>
                <button type="button" className="btn !px-2.5 !py-1" onClick={() => wrap("link")}>Havola</button>
              </div>
            </div>
            <textarea id="np-body" ref={area} className="input h-48" value={body} onChange={(e) => setBody(e.target.value)} />
            <p className={`mt-1 text-right text-xs ${length > limit ? "text-err" : ""}`}>{length} / {limit}</p>
          </div>
          <div>
            <div className="label">Rasm</div>
            <div className="mb-3 flex flex-wrap gap-1" role="group" aria-label="Rasm turi">
              {MODES.map(([k, l]) => (
                <button key={k} type="button" aria-pressed={mode === k} className={`btn ${mode === k ? "btn-primary" : ""}`} onClick={() => setMode(k)}>{l}</button>
              ))}
            </div>
            {mode === "upload" && <input type="file" aria-label="Rasm fayli" accept="image/jpeg,image/png,image/webp" className="w-full" onChange={(e) => setFile(e.target.files?.[0] || null)} />}
            {mode === "card" && <p className="muted text-xs">Sarlavha va logo{aiCard ? ", foni saqlaganda post mazmuniga qarab chiziladi" : " ko'k fonda"}. Sarlavha bo'lmasa, matnning birinchi qatori yoziladi.</p>}
            {mode === "ai" && (
              <>
                <input className="input" aria-label="Rasm tavsifi" placeholder="Rasmda nima bo'lsin? (ixtiyoriy)" value={prompt} onChange={(e) => setPrompt(e.target.value)} />
                <p className="muted mt-1 text-xs">Bo'sh qoldirsangiz, AI post matniga qarab chizadi.</p>
              </>
            )}
          </div>
          <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
            {mode !== "none" && <label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4" checked={logo} onChange={(e) => setLogo(e.target.checked)} /> Rasmga logo qo'yish</label>}
            <label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4" checked={sign} onChange={(e) => setSign(e.target.checked)} /> Kanal imzosi</label>
          </div>
        </fieldset>

        <div className="min-w-0">
          <div className="label">Ko'rinishi</div>
          <div className="overflow-hidden rounded-xl" style={{ background: "var(--input)", border: "1px solid var(--line)" }}>
            {mode === "upload" && url && <img src={url} alt="" className="max-h-80 w-full object-contain" />}
            {mode === "card" && (
              <div className="flex aspect-video flex-col justify-between p-5 text-white" style={{ background: "radial-gradient(circle at 85% 0%, #0f3fe0, transparent 60%), radial-gradient(circle at 0% 100%, #0a2fc4, transparent 50%), #010733" }}>
                <b className="line-clamp-5 text-xl leading-tight">{title.trim() || plain.split("\n")[0]}</b>
                <span className="text-xs font-bold" style={{ color: "#8fc2ff" }}>{channel}</span>
              </div>
            )}
            {mode === "ai" && <div className="muted flex h-40 items-center justify-center px-4 text-center">AI rasm saqlaganda chiziladi</div>}
            <div className="post-text space-y-3 whitespace-pre-wrap break-words p-4 text-sm">
              {!title.trim() && !body.trim() && <p className="muted">Post matni shu yerda ko'rinadi.</p>}
              {title.trim() && <p><b>{title.trim()}</b></p>}
              {body.trim() && <p><Rich text={body.trim()} /></p>}
              {sign && channel && <p>👉 <span style={{ color: "var(--accent)" }}>{channel}</span></p>}
            </div>
          </div>
          {mode === "upload" && logo && file && <p className="muted mt-2 text-xs">Logo saqlaganda rasmning pastki o'ng burchagiga qo'yiladi.</p>}
        </div>
      </div>
      <div className="mt-5 flex flex-wrap items-center gap-2">
        <button className="btn btn-primary" disabled={!!busy || !!problem} onClick={() => submit("queue")}>Navbatga qo'yish</button>
        <button className="btn" disabled={!!busy || !!problem} onClick={() => submit("now")}>Hozir chiqarish</button>
        <button className="btn" disabled={!!busy || !!problem} onClick={() => submit("draft")}>Qoralama saqlash</button>
        <span className={`text-sm ${err ? "text-err" : "muted"}`} role="status">{err || busy || problem}</span>
      </div>
    </section>
  );
}
