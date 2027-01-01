"use client";
import { useState } from "react";
import { api, media, Post } from "@/lib/api";

const KIND: Record<string, string> = { news: "Yangilik", poll: "So'rovnoma", digest: "Dayjest" };

export default function PostCard({ post, onChange, onMsg }: { post: Post; onChange: () => void; onMsg: (m: string) => void }) {
  const [edit, setEdit] = useState(false);
  const [text, setText] = useState(post.text);
  const [busy, setBusy] = useState("");
  const [p, setP] = useState(post);

  async function run(label: string, fn: () => Promise<any>, reload = true) {
    setBusy(label);
    onMsg("");
    try {
      const r = await fn();
      if (r && r.id) setP(r);
      if (reload) onChange();
    } catch (e: any) { onMsg(`${label}: ${e.message}`); }
    finally { setBusy(""); }
  }
  const patch = (body: any) => api(`/api/posts/${p.id}`, { method: "PATCH", body: JSON.stringify(body) });
  const editable = ["pending", "approved", "failed", "rejected", "expired"].includes(p.status);

  return (
    <div className="card md:flex md:gap-4">
      {p.image && <img src={media(p.image)} alt="" className="mb-3 w-full rounded-lg md:mb-0 md:w-72 md:self-start" />}
      <div className="min-w-0 flex-1">
        <div className="muted mb-2">
          #{p.id} · {post.original ? "Isend" : p.manual ? "Qo'lda yozilgan" : KIND[p.kind]} · {new Date(p.created_at).toLocaleString()}
          {p.published_at && <> · chiqdi {new Date(p.published_at).toLocaleTimeString()}</>}
        </div>
        {p.kind === "poll" && p.poll ? (
          <div>
            <b>{p.poll.question}</b>
            <ul className="ml-5 mt-1 list-disc">
              {p.poll.options.map((o: string, i: number) => (
                <li key={i}>{o}{p.poll.type === "quiz" && i === p.poll.correct_index ? " ✅" : ""}</li>
              ))}
            </ul>
          </div>
        ) : edit ? (
          <textarea className="input h-56 font-mono text-xs" value={text} onChange={(e) => setText(e.target.value)} />
        ) : (
          <div className="post-text whitespace-pre-wrap break-words text-sm" dangerouslySetInnerHTML={{ __html: p.text }} />
        )}
        {post.original && (
          <details className="mt-3 text-sm">
            <summary className="cursor-pointer font-semibold">Siz yuborgan asl matn</summary>
            <p className="muted mt-2 whitespace-pre-wrap break-words">{post.original}</p>
          </details>
        )}
        {p.error && <p className="text-err mt-2 text-sm">Xato: {p.error}</p>}
        {editable && (
          <div className="mt-3 flex flex-wrap gap-2">
            {edit ? (
              <>
                <button className="btn btn-primary" onClick={() => run("Saqlash", async () => { const r = await patch({ text }); setEdit(false); return r; }, false)}>💾 Saqlash</button>
                <button className="btn" onClick={() => { setText(p.text); setEdit(false); }}>Bekor qilish</button>
              </>
            ) : (
              <>
                {p.status !== "approved" && <button className="btn btn-primary" disabled={!!busy} onClick={() => run("Tasdiqlash", () => patch({ status: "approved" }))}>✅ Tasdiqlash</button>}
                <button className="btn" disabled={!!busy} onClick={() => run("Chiqarish", () => api(`/api/posts/${p.id}/publish`, { method: "POST" }))}>🚀 Hozir chiqarish</button>
                {p.kind !== "poll" && <button className="btn" onClick={() => { setText(p.text); setEdit(true); }}>✏️ Tahrirlash</button>}
                {p.kind === "news" && !p.manual && <>
                  <button className="btn" disabled={!!busy} onClick={() => run("Matn", () => api(`/api/posts/${p.id}/regenerate-text`, { method: "POST" }), false)}>🔄 Matnni qayta yozish</button>
                  <button className="btn" disabled={!!busy} onClick={() => run("Rasm", () => api(`/api/posts/${p.id}/regenerate-image`, { method: "POST" }), false)}>🖼 Yangi rasm</button>
                  {p.has_photo && <button className="btn" disabled={!!busy} onClick={() => run("Asl rasm", () => api(`/api/posts/${p.id}/original-image`, { method: "POST" }), false)}>📷 Asl rasm</button>}
                </>}
                {p.status !== "rejected" && <button className="btn" disabled={!!busy} onClick={() => run("Rad etish", () => patch({ status: "rejected" }))}>❌ Rad etish</button>}
                <button className="btn btn-danger" disabled={!!busy} onClick={() => confirm("Post o'chirilsinmi?") && run("O'chirish", () => api(`/api/posts/${p.id}`, { method: "DELETE" }))}>🗑</button>
              </>
            )}
            {busy && <span className="muted self-center">{busy}…</span>}
          </div>
        )}
      </div>
    </div>
  );
}
