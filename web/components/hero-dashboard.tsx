"use client";
import { AlertTriangle, TrendingUp } from "lucide-react";
import { CountUp } from "@/components/count-up";

const LINE = "M0 128 C40 118 70 132 110 104 S180 86 220 92 S290 54 340 62 S410 34 460 40 S520 22 560 14";
const ORDERS = [
  { sku: "RC-5KG-014", name: "Basmati Rice 5kg", left: "3 days", tone: "text-red-600 dark:text-red-400 bg-red-500/10" },
  { sku: "OIL-1L-007", name: "Sunflower Oil 1L", left: "6 days", tone: "text-amber-700 dark:text-amber-400 bg-amber-500/10" },
  { sku: "TEA-250-021", name: "Tea Leaves 250g", left: "9 days", tone: "text-amber-700 dark:text-amber-400 bg-amber-500/10" },
];

/** Animated sample dashboard for the hero. All numbers are demo data. */
export function HeroDashboard() {
  return (
    <div className="relative mx-auto w-full max-w-xl sm:mb-10">
      <div className="absolute -inset-6 -z-10 rounded-[2rem] bg-gradient-to-tr from-emerald-500/25 via-teal-400/10 to-transparent blur-2xl" />
      <div className="rounded-3xl border bg-card p-4 shadow-glow sm:p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-red-400/80" />
            <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
          </div>
          <span className="rounded-full bg-muted px-2.5 py-0.5 text-[11px] text-muted-foreground">Sample data</span>
        </div>

        <div className="grid grid-cols-3 gap-2.5">
          {[
            { k: "Cash will last", v: <><CountUp to={41} /> days</> },
            { k: "Sales, next 30 days", v: <>₹<CountUp to={8.4} decimals={1} />L</> },
            { k: "To order", v: <CountUp to={6} /> },
          ].map((x) => (
            <div key={x.k} className="rounded-2xl border bg-background/60 p-3">
              <div className="text-[11px] leading-tight text-muted-foreground">{x.k}</div>
              <div className="mt-1 text-lg font-semibold tracking-tight sm:text-xl">{x.v}</div>
            </div>
          ))}
        </div>

        <div className="mt-3 rounded-2xl border bg-background/60 p-3">
          <div className="mb-1 flex items-center justify-between text-xs">
            <span className="font-medium">Expected sales</span>
            <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400"><TrendingUp className="h-3 w-3" /> +12% vs last month</span>
          </div>
          <svg viewBox="0 0 560 150" className="h-32 w-full" aria-hidden>
            <defs>
              <linearGradient id="hd-fill" x1="0" x2="0" y1="0" y2="1">
                <stop offset="0%" stopColor="hsl(var(--primary))" stopOpacity="0.28" />
                <stop offset="100%" stopColor="hsl(var(--primary))" stopOpacity="0" />
              </linearGradient>
            </defs>
            {[30, 70, 110].map((y) => (
              <line key={y} x1="0" x2="560" y1={y} y2={y} stroke="hsl(var(--border))" strokeDasharray="3 5" />
            ))}
            <path d={`${LINE} L560 150 L0 150Z`} fill="url(#hd-fill)" className="animate-fade-up [animation-delay:0.9s]" />
            <path d={LINE} fill="none" stroke="hsl(var(--primary))" strokeWidth="3" strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1} className="animate-draw" />
            <circle cx="560" cy="14" r="5" fill="hsl(var(--primary))" />
            <circle cx="560" cy="14" r="5" fill="hsl(var(--primary))" className="origin-[560px_14px] animate-pulse-ring" />
          </svg>
        </div>

        <div className="mt-3 space-y-1.5">
          {ORDERS.map((o) => (
            <div key={o.sku} className="flex items-center justify-between rounded-xl border bg-background/60 px-3 py-2 text-xs">
              <div className="min-w-0">
                <div className="truncate font-medium">{o.name}</div>
                <div className="text-[11px] text-muted-foreground">{o.sku}</div>
              </div>
              <span className={`shrink-0 rounded-full px-2 py-0.5 font-medium ${o.tone}`}>Stock ends in {o.left}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="absolute -bottom-10 -left-3 hidden animate-float rounded-2xl border bg-card px-3 py-2 text-xs shadow-soft sm:block">
        <div className="flex items-center gap-2">
          <span className="grid h-7 w-7 place-items-center rounded-lg bg-amber-500/15 text-amber-600"><AlertTriangle className="h-3.5 w-3.5" /></span>
          <div>
            <div className="font-semibold">Festival rush is coming</div>
            <div className="text-muted-foreground">Order fast-moving stock early</div>
          </div>
        </div>
      </div>
    </div>
  );
}