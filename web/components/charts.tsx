"use client";
import { useId, useState } from "react";
import {
  Area, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, Pie, PieChart,
  ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { fmtCompact, fmtINR, fmtNum } from "@/lib/utils";
import type { Dashboard } from "@/lib/types";

const axis = { stroke: "hsl(var(--muted-foreground))", fontSize: 11, tickLine: false, axisLine: false } as const;
const P = "hsl(var(--primary))";
const M = "hsl(var(--muted-foreground))";
const RED = "#ef4444";
const GREEN = "#10b981";
const AMBER = "#f59e0b";
const BLUE = "#3b82f6";
/** Colours for categories (expenses etc). Readable on both dark and light. */
export const PALETTE = ["#10b981", "#3b82f6", "#f59e0b", "#8b5cf6", "#ec4899", "#14b8a6", "#f97316", "#64748b"];
export const STATUS_COLOR: Record<string, string> = { critical: RED, reorder: AMBER, overstock: BLUE, ok: GREEN };
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const ANIM = { animationDuration: 900, animationEasing: "ease-out" } as const;

/** "2026-12-25" or "12-25" -> "25 Dec" */
const day = (iso: string) => {
  const p = iso.split("-");
  const mm = Number(p[p.length - 2]);
  const dd = Number(p[p.length - 1]);
  return `${dd} ${MONTHS[mm - 1] ?? ""}`;
};
const useUid = () => useId().replace(/:/g, "");

function ChartTip({ active, payload, label, fmt = fmtINR }: any) {
  if (!active || !payload?.length) return null;
  const rows = payload.filter((p: any) => !String(p.name).startsWith("_") && p.value != null);
  if (!rows.length) return null;
  return (
    <div className="rounded-xl border bg-card/95 px-3 py-2 text-xs shadow-soft backdrop-blur">
      <div className="mb-1.5 font-semibold">{label}</div>
      {rows.map((p: any) => (
        <div key={p.name} className="flex items-center justify-between gap-5 py-0.5">
          <span className="flex items-center gap-1.5 text-muted-foreground">
            <span className="h-2 w-2 rounded-full" style={{ background: p.color || p.stroke }} />
            {p.name}
          </span>
          <span className="font-medium tabular-nums">{fmt(p.value)}</span>
        </div>
      ))}
    </div>
  );
}

function useHidden() {
  const [hidden, setHidden] = useState<Record<string, boolean>>({});
  return { hidden, toggle: (o: any) => setHidden((h) => ({ ...h, [o.dataKey]: !h[o.dataKey] })) };
}

const legend = { iconType: "circle" as const, iconSize: 8, wrapperStyle: { fontSize: 12, paddingTop: 8, cursor: "pointer" } };
const cursor = { stroke: "hsl(var(--muted-foreground))", strokeOpacity: 0.35, strokeDasharray: "3 3" };

export function RevenueChart({ d, range, height = 300 }: { d: Dashboard; range: number; height?: number }) {
  const { hidden, toggle } = useHidden();
  const uid = useUid();
  const H = d.sales.hist_dates.length;
  const past = d.sales.hist_dates.slice(Math.max(0, H - 30)).map((x, i) => ({ d: day(x), "Past sales": d.sales.hist_revenue[Math.max(0, H - 30) + i] }));
  const rows = [
    ...past,
    ...d.sales.dates.slice(0, range).map((x, i) => ({
      d: day(x),
      "Expected sales": d.sales.revenue[i],
      _lo: d.sales.revenue_low[i],
      _band: d.sales.revenue_high[i] - d.sales.revenue_low[i],
    })),
  ];
  const todayLabel = rows[past.length]?.d;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={rows} margin={{ left: 0, right: 8, top: 8 }}>
        <defs>
          <linearGradient id={`rf${uid}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={P} stopOpacity={0.28} />
            <stop offset="100%" stopColor={P} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
        <XAxis dataKey="d" {...axis} minTickGap={36} />
        <YAxis {...axis} tickFormatter={fmtCompact} width={56} />
        <Tooltip content={<ChartTip />} cursor={cursor} />
        <Legend onClick={toggle} {...legend} />
        {todayLabel && <ReferenceLine x={todayLabel} stroke={M} strokeDasharray="4 4" strokeOpacity={0.6} label={{ value: "Today", position: "insideTopLeft", fontSize: 11, fill: M }} />}
        <Area dataKey="_lo" stackId="b" stroke="none" fill="none" legendType="none" isAnimationActive={false} activeDot={false} />
        <Area dataKey="_band" stackId="b" stroke="none" fill={P} fillOpacity={0.13} legendType="none" activeDot={false} {...ANIM} />
        <Line dataKey="Past sales" stroke={M} dot={false} strokeWidth={2} hide={hidden["Past sales"]} activeDot={{ r: 4 }} {...ANIM} />
        <Line dataKey="Expected sales" stroke={P} dot={false} strokeWidth={2.75} hide={hidden["Expected sales"]} activeDot={{ r: 5, strokeWidth: 2, stroke: "hsl(var(--card))" }} {...ANIM} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function CashChart({ d, base, range, height = 300 }: { d: Dashboard; base?: Dashboard | null; range: number; height?: number }) {
  const { hidden, toggle } = useHidden();
  const uid = useUid();
  const rows = d.cashflow.dates.slice(0, range).map((x, i) => ({
    d: day(x),
    "Cash in hand": d.cashflow.balance[i],
    "Without changes": base ? base.cashflow.balance[i] : undefined,
    _lo: d.cashflow.balance_low[i],
    _band: d.cashflow.balance_high[i] - d.cashflow.balance_low[i],
  }));
  const goesNegative = rows.some((r) => (r["Cash in hand"] ?? 0) < 0);
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={rows} margin={{ left: 0, right: 8, top: 8 }}>
        <defs>
          <linearGradient id={`cg${uid}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={P} stopOpacity={0.32} />
            <stop offset="100%" stopColor={P} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
        <XAxis dataKey="d" {...axis} minTickGap={36} />
        <YAxis {...axis} tickFormatter={fmtCompact} width={56} />
        <Tooltip content={<ChartTip />} cursor={cursor} />
        <Legend onClick={toggle} {...legend} />
        <ReferenceLine y={0} stroke={RED} strokeDasharray="4 4" label={goesNegative ? { value: "Cash runs out below this line", position: "insideBottomLeft", fontSize: 11, fill: RED } : undefined} />
        <Area dataKey="_lo" stackId="b" stroke="none" fill="none" legendType="none" isAnimationActive={false} activeDot={false} />
        <Area dataKey="_band" stackId="b" stroke="none" fill={P} fillOpacity={0.11} legendType="none" activeDot={false} {...ANIM} />
        <Area dataKey="Cash in hand" stroke={P} strokeWidth={2.75} fill={`url(#cg${uid})`} hide={hidden["Cash in hand"]} activeDot={{ r: 5, strokeWidth: 2, stroke: "hsl(var(--card))" }} {...ANIM} />
        {base && <Line dataKey="Without changes" stroke={M} strokeDasharray="5 5" dot={false} hide={hidden["Without changes"]} {...ANIM} />}
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function Spark({ values }: { values: number[] }) {
  const uid = useUid();
  const rows = values.map((v, i) => ({ i, v }));
  return (
    <ResponsiveContainer width="100%" height={40}>
      <ComposedChart data={rows} margin={{ top: 4, bottom: 2, left: 0, right: 0 }}>
        <defs>
          <linearGradient id={`sp${uid}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={P} stopOpacity={0.3} />
            <stop offset="100%" stopColor={P} stopOpacity={0} />
          </linearGradient>
        </defs>
        <Area dataKey="v" type="monotone" stroke={P} strokeWidth={2} fill={`url(#sp${uid})`} {...ANIM} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function SkuChart({ s }: { s: { hist_dates: string[]; hist: number[]; dates: string[]; fc: number[] } }) {
  const rows = [
    ...s.hist_dates.map((x, i) => ({ d: day(x), "Past sales": s.hist[i] })),
    ...s.dates.slice(0, 30).map((x, i) => ({ d: day(x), "Expected sales": s.fc[i] })),
  ];
  return (
    <ResponsiveContainer width="100%" height={180}>
      <ComposedChart data={rows} margin={{ left: 0, right: 8, top: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
        <XAxis dataKey="d" {...axis} minTickGap={36} />
        <YAxis {...axis} width={32} />
        <Tooltip content={<ChartTip fmt={(v: number) => `${fmtNum(v)} units`} />} cursor={cursor} />
        <Line dataKey="Past sales" stroke={M} dot={false} strokeWidth={2} {...ANIM} />
        <Line dataKey="Expected sales" stroke={P} dot={false} strokeWidth={2.5} {...ANIM} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function BarsChart({ rows, keys, height = 240 }: { rows: Record<string, any>[]; keys: { k: string; name: string; color?: string }[]; height?: number }) {
  const uid = useUid();
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={rows} margin={{ left: 0, right: 8, top: 8 }} barCategoryGap="22%">
        <defs>
          {keys.map((k, i) => {
            const c = k.color ?? P;
            return (
              <linearGradient key={k.k} id={`bg${uid}${i}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={c} stopOpacity={1} />
                <stop offset="100%" stopColor={c} stopOpacity={0.55} />
              </linearGradient>
            );
          })}
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
        <XAxis dataKey="x" {...axis} />
        <YAxis {...axis} tickFormatter={fmtCompact} width={56} />
        <Tooltip content={<ChartTip />} cursor={{ fill: "hsl(var(--muted))", fillOpacity: 0.6 }} />
        {keys.length > 1 && <Legend {...legend} />}
        {keys.map((k, i) => (
          <Bar key={k.k} dataKey={k.k} name={k.name} fill={`url(#bg${uid}${i})`} radius={[8, 8, 0, 0]} {...ANIM} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

/* ---------- Donut: part of a whole (stock health, expenses) ---------- */
export type Slice = { name: string; value: number; color: string };

function SliceTip({ active, payload, fmt, total }: any) {
  if (!active || !payload?.length) return null;
  const p = payload[0];
  const share = total > 0 ? Math.round((p.value / total) * 100) : 0;
  return (
    <div className="rounded-xl border bg-card px-3 py-2 text-xs shadow-lg">
      <div className="flex items-center gap-1.5 font-semibold">
        <span className="h-2 w-2 rounded-full" style={{ background: p.payload.color }} />
        {p.name}
      </div>
      <div className="mt-1 tabular-nums text-muted-foreground">
        {fmt(p.value)} <span className="text-foreground">({share}%)</span>
      </div>
    </div>
  );
}

export function DonutChart({
  data, height = 200, center, fmt = (n: number) => fmtNum(n, 0),
}: {
  data: Slice[]; height?: number; center?: { top: string; bottom?: string }; fmt?: (n: number) => string;
}) {
  const rows = data.filter((d) => d.value > 0);
  const total = rows.reduce((a, b) => a + b.value, 0);
  if (!rows.length) return null;
  return (
    <div className="relative w-full" style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Tooltip content={<SliceTip fmt={fmt} total={total} />} wrapperStyle={{ zIndex: 50, outline: "none" }} />
          <Pie
            data={rows}
            dataKey="value"
            nameKey="name"
            innerRadius="64%"
            outerRadius="94%"
            paddingAngle={rows.length > 1 ? 3 : 0}
            cornerRadius={6}
            stroke="none"
            {...ANIM}
          >
            {rows.map((r) => (
              <Cell key={r.name} fill={r.color} />
            ))}
          </Pie>
        </PieChart>
      </ResponsiveContainer>
      {center && (
        <div className="pointer-events-none absolute inset-0 z-0 grid place-items-center text-center">
          <div>
            <div className="text-2xl font-semibold leading-none tracking-tight">{center.top}</div>
            {center.bottom && <div className="mt-1 text-xs text-muted-foreground">{center.bottom}</div>}
          </div>
        </div>
      )}
    </div>
  );
}

/* ---------- Movers: up (green) and down (red) bars around zero ---------- */
export function MoversChart({ rows }: { rows: { name: string; value: number }[] }) {
  const short = (t: string) => (t.length > 18 ? `${t.slice(0, 17)}…` : t);
  const height = Math.max(120, rows.length * 36 + 36);
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={rows} layout="vertical" margin={{ left: 0, right: 16, top: 4, bottom: 4 }} barCategoryGap="28%">
        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" horizontal={false} />
        <XAxis type="number" {...axis} tickFormatter={(v: number) => `${v > 0 ? "+" : ""}${v}%`} />
        <YAxis type="category" dataKey="name" {...axis} width={120} tickFormatter={short} />
        <Tooltip
          content={<ChartTip fmt={(v: number) => `${v > 0 ? "+" : ""}${v}% vs month before`} />}
          cursor={{ fill: "hsl(var(--muted))", fillOpacity: 0.6 }}
        />
        <ReferenceLine x={0} stroke={M} strokeOpacity={0.6} />
        <Bar dataKey="value" name="Change" radius={4} {...ANIM}>
          {rows.map((r, i) => (
            <Cell key={i} fill={r.value >= 0 ? GREEN : RED} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}