"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import NewPost from "@/components/NewPost";
import PostCard from "@/components/PostCard";
import Shell from "@/components/Shell";
import { api, Post, STATUS_LABELS } from "@/lib/api";

const TABS = ["pending", "approved", "published", "failed", "rejected", "expired"];

export default function Posts() {
  const [tab, setTab] = useState("pending");
  const [posts, setPosts] = useState<Post[]>([]);
  const [msg, setMsg] = useState("");
  const [note, setNote] = useState("");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    const s = new URLSearchParams(location.search).get("s");
    if (s && TABS.includes(s)) setTab(s);
  }, []);
  const load = () => api<Post[]>(`/api/posts?status=${tab}`).then(setPosts).catch((e) => setMsg(e.message));
  useEffect(() => { load(); }, [tab]);

  return (
    <Shell>
      <div className="mb-5 flex items-center justify-between gap-3">
        <h1 className="h1 !mb-0">Postlar</h1>
        {!creating && <button className="btn btn-primary" onClick={() => { setNote(""); setCreating(true); }}>+ Yangi post</button>}
      </div>
      {creating && <NewPost onClose={() => setCreating(false)} onDone={(status, text) => {
        setCreating(false); setNote(text); setMsg("");
        if (status === tab) load(); else setTab(status);
      }} />}
      {note && <p className="mb-3 text-sm font-semibold" role="status">{note}</p>}
      <div className="mb-4 flex gap-1 overflow-x-auto">
        {TABS.map((t) => (
          <button key={t} onClick={() => setTab(t)} className={`btn whitespace-nowrap ${tab === t ? "btn-primary" : ""}`}>
            {STATUS_LABELS[t]}
          </button>
        ))}
        <Link href="/isend/" className="btn whitespace-nowrap">📥 Isend</Link>
      </div>
      {msg && <p className="text-err mb-3 text-sm">{msg}</p>}
      {posts.length === 0 && <p className="muted">Bu bo'limda post yo'q.</p>}
      <div className="space-y-4">
        {posts.map((p) => <PostCard key={p.id} post={p} onChange={load} onMsg={setMsg} />)}
      </div>
    </Shell>
  );
}
