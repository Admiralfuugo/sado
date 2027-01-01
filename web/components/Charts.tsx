"use client";
import { useEffect, useRef, useState } from "react";

export const fmt = (n: number) => Math.round(n).toLocaleString("en-US").replace(/,/g, " ");
export const signed = (n: number) => (n > 0 ? "+" : n < 0 ? "−" : "") + fmt(Math.abs(n));

const pad = (n: number) => String(n).padStart(2, "0");
export const hm = (d: Date) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
export const dm = (d: Date) => `${pad(d.getDate())}.${pad(d.getMonth() + 1)}`;

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(0);
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setW(Math.round(e.contentRect.width)));
    if (ref.current) ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

/** Butun sonli, yaxlit o'q belgilari. */
function ticks(min: number, max: number, count = 4): number[] {
  const raw = Math.max((max - min) / count, 1);
  const p = 10 ** Math.floor(Math.log10(raw));
  const step = Math.max(1, [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw)!);
  const out = [];
  for (let v = Math.floor(min / step) * step; ; v += step) { out.push(v); if (v >= max) break; }
  return out.length > 1 ? out : [out[0] - step, out[0], out[0] + step];
}

function Tip({ x, w, children }: { x: number; w: number; children: React.ReactNode }) {
  const right = x > w / 2;
  return (
    <div className="chart-tip" style={right ? { right: w - x + 12 } : { left: x + 12 }}>{children}</div>
  );
}

export type Pt = { t: string; v: number };
export type Mark = { id: number; title: string; published_at: string };

export function GrowthChart({ data, marks, longRange }: { data: Pt[]; marks: Mark[]; longRange: boolean }) {
  const [ref, w] = useWidth();
  const [hover, setHover] = useState<number | null>(null);
  const H = 260, L = 56, R = 16, T = 16, B = 28;
  const pts = data.map((d) => ({ x: new Date(d.t).getTime(), v: d.v }));
  const x0 = pts[0].x, x1 = pts[pts.length - 1].x;
  const vals = pts.map((p) => p.v);
  const tk = ticks(Math.min(...vals), Math.max(...vals));
  const lo = tk[0], hi = tk[tk.length - 1];
  const X = (t: number) => L + ((t - x0) / (x1 - x0 || 1)) * (w - L - R);
  const Y = (v: number) => H - B - ((v - lo) / (hi - lo || 1)) * (H - T - B);
  const line = pts.map((p, i) => `${i ? "L" : "M"}${X(p.x).toFixed(1)},${Y(p.v).toFixed(1)}`).join("");
  const area = `${line}L${X(x1)},${H - B}L${X(x0)},${H - B}Z`;
  const valueAt = (t: number) => {
    const i = Math.max(1, pts.findIndex((p) => p.x >= t));
    const a = pts[i - 1], b = pts[i];
    return a.v + ((b.v - a.v) * (t - a.x)) / (b.x - a.x || 1);
  };
  const posts = marks.map((m) => ({ ...m, x: new Date(m.published_at).getTime() })).filter((m) => m.x >= x0 && m.x <= x1);
  const sameDay = x1 - x0 < 36 * 3600e3;
  const n = Math.max(2, Math.min(6, Math.floor((w - L - R) / 90)));
  const xt = Array.from({ length: n }, (_, i) => x0 + ((x1 - x0) * i) / (n - 1));

  function move(clientX: number, box: DOMRect) {
    const px = clientX - box.left;
    let best = 0;
    pts.forEach((p, i) => { if (Math.abs(X(p.x) - px) < Math.abs(X(pts[best].x) - px)) best = i; });
    setHover(best);
  }
  const h = hover != null ? pts[Math.min(hover, pts.length - 1)] : null;
  const near = h ? posts.filter((m) => Math.abs(X(m.x) - X(h.x)) < 10) : [];

  return (
    <div ref={ref} className="relative" style={{ height: H }}>
      {w > 0 && (
        <svg width={w} height={H} role="img" tabIndex={0} className="absolute left-0 top-0 outline-none" style={{ touchAction: "pan-y" }}
          aria-label={`Obunachilar soni: ${fmt(vals[0])} dan ${fmt(vals[vals.length - 1])} gacha. Strelkalar bilan ko'ring.`}
          onPointerMove={(e) => move(e.clientX, e.currentTarget.getBoundingClientRect())}
          onPointerLeave={() => setHover(null)} onBlur={() => setHover(null)}
          onFocus={() => setHover((v) => v ?? pts.length - 1)}
          onKeyDown={(e) => {
            const d = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0;
            if (d) { e.preventDefault(); setHover((v) => Math.max(0, Math.min(pts.length - 1, (v ?? pts.length - 1) + d))); }
          }}>
          {tk.map((v) => (
            <g key={v}>
              <line x1={L} x2={w - R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" />
              <text x={L - 8} y={Y(v) + 4} textAnchor="end" className="chart-axis">{fmt(v)}</text>
            </g>
          ))}
          {xt.map((t, i) => (
            <text key={i} x={X(t)} y={H - 8} textAnchor={i === 0 ? "start" : i === n - 1 ? "end" : "middle"} className="chart-axis">
              {sameDay ? hm(new Date(t)) : longRange ? dm(new Date(t)) : `${dm(new Date(t))} ${hm(new Date(t))}`}
            </text>
          ))}
          <path d={area} fill="var(--chart-up)" opacity="0.12" />
          <path d={line} fill="none" stroke="var(--chart-up)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
          {h && <line x1={X(h.x)} x2={X(h.x)} y1={T} y2={H - B} stroke="var(--muted)" />}
          {posts.map((m) => (
            <circle key={m.id} cx={X(m.x)} cy={Y(valueAt(m.x))} r="5" fill="var(--text)" stroke="var(--card-solid)" strokeWidth="2" />
          ))}
          {h && <circle cx={X(h.x)} cy={Y(h.v)} r="4.5" fill="var(--chart-up)" stroke="var(--card-solid)" strokeWidth="2" />}
        </svg>
      )}
      {h && (
        <Tip x={X(h.x)} w={w}>
          <div className="text-base font-bold">{fmt(h.v)}</div>
          <div className="muted text-xs">{dm(new Date(h.x))} {hm(new Date(h.x))}</div>
          {near.map((m) => <div key={m.id} className="mt-1 text-xs">Post: {m.title}</div>)}
        </Tip>
      )}
    </div>
  );
}

export type Bar = { date: string; value: number; detail?: string };

/** Kunlik ustunlar; manfiy qiymatlar noldan pastga tushadi. */
export function DayBars({ data, isChange, unit }: { data: Bar[]; isChange?: boolean; unit: string }) {
  const [ref, w] = useWidth();
  const [hover, setHover] = useState<number | null>(null);
  const H = 190, L = 48, R = 8, T = 22, B = 28;
  const vals = data.map((d) => d.value);
  const tk = ticks(Math.min(0, ...vals), Math.max(0, ...vals, isChange ? 0 : 1), 3);
  const lo = tk[0], hi = tk[tk.length - 1];
  const Y = (v: number) => H - B - ((v - lo) / (hi - lo || 1)) * (H - T - B);
  const slot = (w - L - R) / data.length;
  const bw = Math.max(3, Math.min(24, slot - 2));
  const every = Math.max(1, Math.ceil(44 / slot));
  const show = (v: number) => (isChange ? signed(v) : fmt(v));
  const day = (s: string) => `${s.slice(8, 10)}.${s.slice(5, 7)}`;
  const bar = (x: number, v: number) => {
    const y0 = Y(0), y = Y(v), r = Math.min(4, Math.abs(y - y0), bw / 2), s = v >= 0 ? 1 : -1;
    return `M${x},${y0}V${y + s * r}Q${x},${y} ${x + r},${y}H${x + bw - r}Q${x + bw},${y} ${x + bw},${y + s * r}V${y0}Z`;
  };
  const h = hover != null ? data[hover] : null;
  return (
    <div ref={ref} className="relative" style={{ height: H }} onPointerLeave={() => setHover(null)}>
      {w > 0 && (
        <svg width={w} height={H} className="absolute left-0 top-0">
          {tk.map((v) => (
            <g key={v}>
              <line x1={L} x2={w - R} y1={Y(v)} y2={Y(v)} stroke={v === 0 ? "var(--muted)" : "var(--line)"} />
              <text x={L - 8} y={Y(v) + 4} textAnchor="end" className="chart-axis">{show(v)}</text>
            </g>
          ))}
          {data.map((d, i) => {
            const cx = L + slot * (i + 0.5);
            return (
              <g key={d.date} tabIndex={0} role="img" aria-label={`${day(d.date)}: ${show(d.value)} ${unit}`} className="outline-none"
                onPointerMove={() => setHover(i)} onFocus={() => setHover(i)} onBlur={() => setHover(null)}>
                <rect x={L + slot * i} y={T} width={slot} height={H - T - B} fill="transparent" />
                {d.value !== 0 && <path d={bar(cx - bw / 2, d.value)} fill={d.value < 0 ? "var(--chart-down)" : "var(--chart-up)"} opacity={hover == null || hover === i ? 1 : 0.55} />}
                {i % every === 0 && <text x={cx} y={H - 8} textAnchor="middle" className="chart-axis">{day(d.date)}</text>}
              </g>
            );
          })}
        </svg>
      )}
      {h && (
        <Tip x={L + slot * (hover! + 0.5)} w={w}>
          <div className="text-base font-bold">{show(h.value)} <span className="text-xs font-medium">{unit}</span></div>
          <div className="muted text-xs">{day(h.date)}</div>
          {h.detail && <div className="mt-1 text-xs">{h.detail}</div>}
        </Tip>
      )}
    </div>
  );
}
