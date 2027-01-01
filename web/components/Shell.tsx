"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api, getChannel, getToken, setChannel, setToken } from "@/lib/api";
import TopBar from "./TopBar";

// Zamonaviy chiziqli ikonkalar (Lucide uslubida)
const ICONS: Record<string, React.ReactNode> = {
  home: <><path d="M3 10.5 12 3l9 7.5" /><path d="M5 9.5V20a1 1 0 0 0 1 1h4v-6h4v6h4a1 1 0 0 0 1-1V9.5" /></>,
  posts: <><rect x="3" y="4" width="18" height="16" rx="2.5" /><path d="M7 9h10M7 13h10M7 17h6" /></>,
  isend: <><path d="M21 3 10 14" /><path d="m21 3-7 18-4-7-7-4z" /></>,
  settings: <><path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0" /><circle cx="16" cy="6" r="2" /><circle cx="10" cy="12" r="2" /><circle cx="18" cy="18" r="2" /></>,
  logo: <><rect x="3" y="3" width="18" height="18" rx="3" /><circle cx="9" cy="9" r="2" /><path d="m21 15-4.5-4.5L7 20" /></>,
  sources: <><path d="M4 11a9 9 0 0 1 9 9" /><path d="M4 4a16 16 0 0 1 16 16" /><circle cx="5" cy="19" r="1.5" /></>,
  stats: <><path d="M3 3v18h18" /><path d="m7 15 4-4 3 3 6-7" /></>,
  admin: <><path d="M12 3 4 6v6c0 4.5 3.4 8.3 8 9 4.6-.7 8-4.5 8-9V6z" /><path d="m9 12 2 2 4-4" /></>,
  logout: <><path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3" /><path d="M10 17l-5-5 5-5M5 12h11" /></>,
};

function Icon({ name, size = 18 }: { name: string; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>{ICONS[name]}</svg>
  );
}

const NAV = [
  ["/", "home", "Bosh sahifa"],
  ["/posts/", "posts", "Postlar"],
  ["/isend/", "isend", "Isend"],
  ["/settings/", "settings", "Sozlamalar"],
  ["/logo/", "logo", "Logo"],
  ["/sources/", "sources", "Manbalar"],
  ["/stats/", "stats", "Statistika"],
];

export default function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [ok, setOk] = useState(false);
  const [channels, setChannels] = useState<{ id: number; name: string }[]>([]);
  const [cur, setCur] = useState("");
  const [isAdmin, setIsAdmin] = useState(false);
  useEffect(() => {
    if (!getToken()) { location.href = "/login/"; return; }
    api<{ id: number; name: string }[]>("/api/channels").then((list) => {
      if (!list.length) { location.href = "/setup/"; return; }
      let c = getChannel();
      if (!list.some((x) => String(x.id) === c)) { c = String(list[0].id); setChannel(c); }
      setChannels(list);
      setCur(c!);
      setOk(true);
    }).catch(() => {});
    api<{ superadmin: boolean }>("/api/account").then((a) => setIsAdmin(a.superadmin)).catch(() => {});
  }, []);
  if (!ok) return null;
  const active = (h: string) => path === h || path + "/" === h;
  const logout = () => { setToken(null); setChannel(null); location.href = "/login/"; };
  const pick = (v: string) => {
    if (v === "new") { location.href = "/setup/?add=1"; return; }
    setChannel(v);
    location.reload();
  };
  return (
    <>
      <TopBar>
        <select className="input !h-9 !w-auto max-w-[11rem] !py-0 text-sm" value={cur} onChange={(e) => pick(e.target.value)}
          aria-label="Kanal" title="Kanalni tanlash">
          {channels.map((c) => <option key={c.id} value={c.id}>📣 {c.name}</option>)}
          <option value="new">➕ Kanal qo'shish</option>
        </select>
        <button className="btn" onClick={logout}><Icon name="logout" size={16} /><span className="hidden sm:inline">Chiqish</span></button>
      </TopBar>
      <div className="mx-auto max-w-7xl md:flex md:gap-6 md:p-6">
        <aside className="px-4 pt-4 md:w-60 md:shrink-0 md:px-0 md:pt-0">
          <nav className="card flex gap-1 overflow-x-auto p-2 md:sticky md:top-20 md:flex-col">
            {(isAdmin ? [...NAV, ["/admin/", "admin", "Platforma"]] : NAV).map(([h, icon, l]) => {
              const on = active(h);
              return (
                <Link key={h} href={h} className={`nav-item ${on ? "nav-active" : ""}`}>
                  <span className={`nav-icon ${on ? "nav-icon-active" : ""}`}><Icon name={icon} /></span>
                  {l}
                </Link>
              );
            })}
          </nav>
        </aside>
        <main className="min-w-0 flex-1 p-4 md:p-0">{children}</main>
      </div>
    </>
  );
}
