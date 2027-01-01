"use client";
import { useEffect, useState } from "react";

function applyTheme(t: "light" | "dark") {
  const root = document.documentElement;
  // Almashtirish paytida animatsiyalarni o'chiramiz вЂ” aks holda maydonlar bir lahza kulrang qoladi
  root.classList.add("no-transition");
  root.dataset.theme = t;
  void root.offsetHeight;
  requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove("no-transition")));
}

export function ThemeToggle() {
  const [dark, setDark] = useState<boolean | null>(null);
  useEffect(() => {
    setDark(document.documentElement.dataset.theme !== "light");
    // Foydalanuvchi o'zi tanlamagan bo'lsa, tizim mavzusiga ergashamiz
    const mq = matchMedia("(prefers-color-scheme: light)");
    const onChange = () => {
      let saved: string | null = null;
      try { saved = localStorage.getItem("theme"); } catch {}
      if (saved) return;
      const t = mq.matches ? "light" : "dark";
      applyTheme(t); setDark(t === "dark");
    };
    mq.addEventListener("change", onChange);
    // Boshqa tabda o'zgartirilsa, bu yerda ham yangilanadi
    const onStorage = (e: StorageEvent) => {
      if (e.key === "theme" && (e.newValue === "light" || e.newValue === "dark")) {
        applyTheme(e.newValue); setDark(e.newValue === "dark");
      }
    };
    window.addEventListener("storage", onStorage);
    return () => { mq.removeEventListener("change", onChange); window.removeEventListener("storage", onStorage); };
  }, []);
  function toggle() {
    const t = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    applyTheme(t);
    try { localStorage.setItem("theme", t); } catch {}
    setDark(t === "dark");
  }
  return (
    <button onClick={toggle} aria-label="Mavzuni almashtirish" title={dark ? "Kunduzgi rejim" : "Tungi rejim"}
      className="glass flex h-9 w-9 items-center justify-center rounded-[10px]">
      {dark === null ? null : dark ? (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>
      ) : (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" /></svg>
      )}
    </button>
  );
}

export default function TopBar({ children }: { children?: React.ReactNode }) {
  return (
    <header className="glass sticky top-0 z-20 flex h-14 items-center gap-3 border-x-0 border-t-0 px-4">
      <div className="flex h-9 w-9 items-center justify-center rounded-[11px]"
        style={{ background: "radial-gradient(circle at 50% 40%, #1a4fff, #020a4a)", boxShadow: "0 0 0 1px rgba(95,176,255,.45), 0 0 16px -2px rgba(47,107,255,.7)" }}>
        <img src="/logo.png" alt="SADO 365" className="h-7 w-7 object-contain" />
      </div>
      <span className="text-[15px] font-extrabold tracking-wide">SADO <span className="gradient-text">365</span></span>
      <div className="ml-auto flex items-center gap-2">{children}<ThemeToggle /></div>
    </header>
  );
}
