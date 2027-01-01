export const API = process.env.NEXT_PUBLIC_API_BASE || "";

export function getToken(): string | null {
  try {
    return localStorage.getItem("token");
  } catch {
    return null;
  }
}

export function setToken(t: string | null) {
  try {
    if (t) localStorage.setItem("token", t);
    else localStorage.removeItem("token");
  } catch {}
}

export function getChannel(): string | null {
  try {
    return localStorage.getItem("channel");
  } catch {
    return null;
  }
}

export function setChannel(id: number | string | null) {
  try {
    if (id) localStorage.setItem("channel", String(id));
    else localStorage.removeItem("channel");
  } catch {}
}

const OPEN = ["/api/login", "/api/register", "/api/reset/start", "/api/reset/finish"];

export async function api<T = any>(path: string, opts: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...((opts.headers as any) || {}) };
  const t = getToken();
  if (t) headers["Authorization"] = `Bearer ${t}`;
  const ch = getChannel();
  if (ch) headers["X-Channel"] = ch;
  if (opts.body && !(opts.body instanceof FormData)) headers["Content-Type"] = "application/json";
  const r = await fetch(API + path, { ...opts, headers });
  if (r.status === 401 && !OPEN.includes(path)) {
    setToken(null);
    location.href = "/login/";
    throw new Error("Kirish talab qilinadi");
  }
  if (r.status === 403 && ch && !path.startsWith("/api/channels")) {
    setChannel(null); // tanlangan kanal endi bu akkauntga tegishli emas
    location.reload();
    throw new Error("Kanal topilmadi");
  }
  if (r.status === 409) {
    location.href = "/setup/";
    throw new Error("Avval kanal qo'shing");
  }
  if (!r.ok) {
    let msg = r.statusText;
    try {
      msg = (await r.json()).detail || msg;
    } catch {}
    throw new Error(msg);
  }
  const ct = r.headers.get("content-type") || "";
  return (ct.includes("json") ? r.json() : r.blob()) as Promise<T>;
}

export const media = (f?: string | null) => (f ? `${API}/api/media/${f}` : "");

export type Post = {
  id: number;
  kind: "news" | "poll" | "digest";
  title: string;
  text: string;
  image: string | null;
  manual: boolean;
  original: string | null;
  has_photo: boolean;
  poll: any;
  status: string;
  error: string | null;
  created_at: string;
  published_at: string | null;
};

export const STATUS_LABELS: Record<string, string> = {
  pending: "Tasdiq kutmoqda",
  approved: "Navbatda",
  published: "Chiqarilgan",
  rejected: "Rad etilgan",
  failed: "Xato",
  expired: "Eskirgan",
};
