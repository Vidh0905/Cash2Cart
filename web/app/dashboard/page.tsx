"use client";
import { useState } from "react";
import { AlertTriangle, Boxes, CalendarDays, CheckCircle2, Hourglass, IndianRupee, ListChecks, Sparkles, TrendingUp } from "lucide-react";
import { Card, Skeleton } from "@/components/ui";
import { Kpi } from "@/components/kpi-card";
import { CashChart, DonutChart, RevenueChart, STATUS_COLOR } from "@/components/charts";
import { Empty } from "@/components/empty";
import { Rise } from "@/components/rise";
import { useDash } from "@/components/dashboard-provider";
import { useInsights } from "@/lib/use-insights";
import { WhatsAppSummary } from "@/components/whatsapp";
import { cn, fmtCompact } from "@/lib/utils";
import { STATUS_LABEL } from "@/lib/labels";

const ROW = {
  danger: "bg-red-500/10 text-red-700 dark:text-red-300",
  warn: "bg-amber-500/10 text-amber-800 dark:text-amber-300",
  info: "bg-emerald-500/10 text-emerald-800 dark:text-emerald-300",
};
const DOT = { danger: "bg-red-500", warn: "bg-amber-500", info: "bg-emerald-500" };

function Title({ icon: Icon, children }: { icon: React.ComponentType<{ className?: string }>; children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-2 font-semibold">
      <span className="grid h-7 w-7 place-items-center rounded-lg bg-primary/10 text-primary"><Icon className="h-4 w-4" /></span>
      {children}
    </div>
  );
}

const Note = ({ children }: { children: React.ReactNode }) => (
  <div className="flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-200">
    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
    {children}
  </div>
);

export default function Overview() {
  const { data, loading, needsData, error, params, cashSet, isGuest } = useDash();
  const ins = useInsights();
  const [range, setRange] = useState(60);

  if (needsData) return <Empty />;
  if (!data)
    return error ? (
      <Card className="p-6 text-sm text-red-600">{error}</Card>
    ) : (
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-36" />)}</div>
        <Skeleton className="h-48" />
        <Skeleton className="h-80" />
      </div>
    );

  const s30 = data.summary["30"];
  const last30 = data.sales.hist_revenue.slice(-30).reduce((a, b) => a + b, 0);
  const delta = last30 > 0 && s30 ? s30.revenue / last30 - 1 : null;
  const risk = (data.inventory_counts.critical ?? 0) + (data.inventory_counts.reorder ?? 0);
  const ranges = [30, 60, 90].filter((r) => r <= params.horizon);
  const runway = data.runway_days;
  const cashKnown = cashSet || isGuest; // demo guests use sample cash; real users must enter their own
  const stockSlices = (["critical", "reorder", "overstock", "ok"] as const).map((k) => ({
    name: STATUS_LABEL[k],
    value: data.inventory_counts[k] ?? 0,
    color: STATUS_COLOR[k],
  }));
  const stockTotal = stockSlices.reduce((a, b) => a + b.value, 0);

  return (
    <div className={cn("space-y-6 transition-opacity duration-300", loading && "opacity-70")}>
      {(data.warnings?.length || ins?.notes.length) ? (
        <Rise className="space-y-2">
          {data.warnings?.map((w) => <Note key={w}>{w}</Note>)}
          {ins?.notes.map((n) => <Note key={n}>{n}</Note>)}
        </Rise>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Rise i={0}>
          <Kpi
            label="Cash will last"
            icon={Hourglass}
            value={!cashKnown ? "Add cash" : runway != null ? (runway > 0 ? `${runway} days` : "Today") : `${params.horizon}+ days`}
            num={cashKnown && runway != null && runway > 0 ? runway : undefined}
            fmt={(n) => `${Math.round(n)} days`}
            sub={!cashKnown ? "enter cash in hand in Settings" : isGuest && !cashSet ? "based on sample cash of Rs 10L" : runway != null ? "then your cash runs out" : "cash stays positive"}
            danger={cashKnown && runway != null && runway < 30}
          />
        </Rise>
        <Rise i={1}>
          <Kpi
            label="Expected sales, next 30 days"
            icon={IndianRupee}
            value={s30 ? fmtCompact(s30.revenue) : "-"}
            num={s30?.revenue}
            fmt={fmtCompact}
            delta={delta}
            sub="vs last 30 days"
            spark={data.sales.hist_revenue.slice(-14)}
          />
        </Rise>
        <Rise i={2}>
          <Kpi
            label="Expected profit, next 30 days"
            icon={TrendingUp}
            value={s30 ? fmtCompact(s30.profit) : "-"}
            num={s30?.profit}
            fmt={fmtCompact}
            sub="after expenses"
            danger={!!s30 && s30.profit < 0}
          />
        </Rise>
        <Rise i={3}>
          <Kpi label="Products to order" icon={Boxes} value={String(risk)} num={risk} fmt={(n) => String(Math.round(n))} sub={`out of ${data.meta.skus} products`} danger={risk > 0} />
        </Rise>
      </div>

      <Rise i={4} className={cn("grid gap-4", stockTotal > 0 && "lg:grid-cols-[1fr_300px]")}>
        <Card className="p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <Title icon={ListChecks}>What to do today</Title>
            <WhatsAppSummary />
          </div>
          {data.actions.length === 0 ? (
            <div className="flex items-center gap-2 rounded-xl bg-emerald-500/10 px-3 py-3 text-sm text-emerald-800 dark:text-emerald-300">
              <CheckCircle2 className="h-4 w-4" /> All clear. Nothing needs your attention today.
            </div>
          ) : (
            <ul className="space-y-2 text-sm">
              {data.actions.map((a, i) => (
                <li key={i} className={cn("animate-fade-up flex items-start gap-3 rounded-xl px-3 py-2.5", ROW[a.level])} style={{ animationDelay: `${300 + i * 60}ms` }}>
                  <span className={cn("mt-1.5 h-2 w-2 shrink-0 rounded-full", DOT[a.level])} />
                  <span className="text-foreground">{a.text}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
        {stockTotal > 0 && (
          <Card className="p-5">
            <div className="mb-3"><Title icon={Boxes}>Stock health</Title></div>
            <DonutChart data={stockSlices} height={170} center={{ top: String(stockTotal), bottom: "products" }} />
            <ul className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs">
              {stockSlices.map((s) => (
                <li key={s.name} className="flex items-center justify-between gap-2">
                  <span className="flex min-w-0 items-center gap-1.5 text-muted-foreground">
                    <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: s.color }} />
                    <span className="truncate">{s.name}</span>
                  </span>
                  <span className="font-medium tabular-nums">{s.value}</span>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </Rise>

      {(data.festivals_upcoming?.length ?? 0) > 0 && (
        <Rise i={5}>
          <Card className="p-5">
            <div className="mb-3"><Title icon={CalendarDays}>Festivals coming up</Title></div>
            <ul className="space-y-2 text-sm">
              {data.festivals_upcoming!.slice(0, 5).map((f) => (
                <li key={f.key + f.from} className="flex items-center justify-between gap-3">
                  <span><span className="font-medium">{f.label}</span> <span className="text-muted-foreground">· {f.from}</span></span>
                  <span className={cn("shrink-0 rounded-full px-2 py-0.5 text-xs font-medium", f.lift_pct >= 0 ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400" : "bg-red-500/10 text-red-600 dark:text-red-400")}>
                    {f.lift_pct >= 0 ? "+" : ""}{f.lift_pct}% sales
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        </Rise>
      )}

      {ins && ins.story.length > 0 && (
        <Rise i={6}>
          <Card className="p-5">
            <div className="mb-3"><Title icon={Sparkles}>Your business in short</Title></div>
            <ul className="space-y-2 text-sm text-muted-foreground">
              {ins.story.map((t) => (
                <li key={t} className="flex gap-2.5"><span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />{t}</li>
              ))}
            </ul>
          </Card>
        </Rise>
      )}

      <Rise i={7}>
        <Card className="p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <Title icon={TrendingUp}>Expected sales</Title>
            <div className="flex gap-1 rounded-xl bg-muted p-1">
              {ranges.map((r) => (
                <button key={r} onClick={() => setRange(r)} className={cn("rounded-lg px-3 py-1 text-xs font-medium transition", range === r ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground")}>
                  {r} days
                </button>
              ))}
            </div>
          </div>
          <RevenueChart d={data} range={range} />
          <p className="mt-2 text-xs text-muted-foreground">The green line is what we expect. The shaded area is the range your sales will most likely fall in. Tap a name below the chart to hide or show it.</p>
        </Card>
      </Rise>

      <Rise i={8}>
        <Card className="p-5">
          <div className="mb-3"><Title icon={Hourglass}>How your cash will move</Title></div>
          <CashChart d={data} range={params.horizon} height={260} />
        </Card>
      </Rise>
    </div>
  );
}