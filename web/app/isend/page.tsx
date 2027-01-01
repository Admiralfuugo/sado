"use client";
import { useEffect, useState } from "react";
import PostCard from "@/components/PostCard";
import Shell from "@/components/Shell";
import { api, Post, STATUS_LABELS } from "@/lib/api";

const TABS = ["pending", "approved", "published", "failed", "rejected"];

export default function Isend() {
  const [tab, setTab] = useState("pending");
  const [posts, setPosts] = useState<Post[] | null>(null);
  const [bot, setBot] = useState("");
  const [msg, setMsg] = useState("");

  const load = () => api<Post[]>(`/api/posts?isend=true&status=${tab}`).then(setPosts).catch((e) => setMsg(e.message));
  useEffect(() => { api("/api/status").then((s) => setBot(s.bot_username || "")).catch(() => {}); }, []);
  useEffect(() => {
    let live = true;
    const get = () => api<Post[]>(`/api/posts?isend=true&status=${tab}`).then((p) => live && setPosts(p)).catch((e) => live && setMsg(e.message));
    setPosts(null);
    get();
    const t = setInterval(get, 15000); // botdan kelgan post o'zi paydo bo'ladi
    return () => { live = false; clearInterval(t); };
  }, [tab]);

  return (
    <Shell>
      <h1 className="h1">Isend</h1>
      <p className="mb-5 max-w-2xl text-sm">
        Telegramda {bot ? <a className="font-semibold underline" href={`https://t.me/${bot}`} target="_blank" rel="noreferrer">@{bot}</a> : "bot"}ga
        post yuboring yoki forward qiling. U kanal uslubida qayta yoziladi, rasmi tayyorlanadi va shu yerga tushadi. Siz tasdiqlamaguningizcha kanalga chiqmaydi.
      </p>
      <div className="mb-4 flex gap-1 overflow-x-auto">
        {TABS.map((t) => (
          <button key={t} onClick={() => setTab(t)} className={`btn whitespace-nowrap ${tab === t ? "btn-primary" : ""}`}>{STATUS_LABELS[t]}</button>
        ))}
      </div>
      {msg && <p className="text-err mb-3 text-sm">{msg}</p>}
      {posts?.length === 0 && <p className="muted">Bu bo'limda post yo'q.</p>}
      <div className="space-y-4">
        {posts?.map((p) => <PostCard key={p.id} post={p} onChange={load} onMsg={setMsg} />)}
      </div>
    </Shell>
  );
}
