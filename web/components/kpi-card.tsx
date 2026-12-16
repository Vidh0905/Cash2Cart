"use client";
import { useEffect, useRef, useState } from "react";
import { ArrowDownRight, ArrowUpRight, type LucideIcon } from "lucide-react";
import { Card } from "@/components/ui";
import { Spark } from "@/components/charts";
import { cn } from "@/lib/utils";

/** Tweens a number from its previous value to `to` and renders it with `fmt`. */
function Tween({ to, fmt, fallback }: { to: number; fmt: (n: number) => string; fallback: string }) {
  const [v, setV] = useState<number | null>(null);
  const from = useRef(0);
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      setV(to);
      return;
    }
    const a = from.current;
    const t0 = performance.now();
    let raf = 0;
    const tick = (t: number) => {
      const p = Math.min((t - t0) / 900, 1);
      const cur = a + (to - a) * (1 - Math.pow(1 - p, 3));
      setV(cur);
      from.current = cur;
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [to]);
  return <>{v == null ? fallback : fmt(v)}</>;
}

export function Kpi({
  label, value, sub, delta, spark, icon: Icon, danger, num, fmt,
}: {
  label: string;
  value: string;
  sub?: string;
  delta?: number | null;
  spark?: number[];
  icon: LucideIcon;
  danger?: boolean;
  /** Optional: animate the number. `fmt` must produce the same text as `value` for the final number. */
  num?: number;
  fmt?: (n: number) => string;
}) {
  return (
    <Card className="group relative overflow-hidden p-5 transition duration-300 hover:-translate-y-0.5 hover:shadow-soft">
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span>{label}</span>
        <span className={cn("grid h-8 w-8 place-items-center rounded-xl bg-primary/10 text-primary transition group-hover:scale-110", danger && "bg-red-500/10 text-red-600 dark:text-red-400")}>
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <div className={cn("mt-3 text-3xl font-semibold tracking-tight tabular-nums", danger && "text-red-600 dark:text-red-400")}>
        {num != null && fmt ? <Tween to={num} fmt={fmt} fallback={value} /> : value}
      </div>
      <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
        {delta != null && (
          <span className={cn("inline-flex items-center rounded-full px-1.5 py-0.5 font-medium", delta >= 0 ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400" : "bg-red-500/10 text-red-600 dark:text-red-400")}>
            {delta >= 0 ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
            {Math.abs(delta * 100).toFixed(1)}%
          </span>
        )}
        {sub}
      </div>
      {spark && <div className="mt-2 -mb-1"><Spark values={spark} /></div>}
    </Card>
  );
}