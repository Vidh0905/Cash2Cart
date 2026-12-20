"use client";
import { useEffect, useState } from "react";
import { Button, Card, Skeleton, Slider } from "@/components/ui";
import { CashChart } from "@/components/charts";
import { Empty } from "@/components/empty";
import { DEFAULTS, useDash } from "@/components/dashboard-provider";
import { api, qs } from "@/lib/api";
import { cn, fmtCompact } from "@/lib/utils";
import type { Dashboard } from "@/lib/types";

export default function Cashflow() {
  const { data, needsData, loading, params, setParams, cashSet, isGuest } = useDash();
  const [base, setBase] = useState<Dashboard | null>(null);

  const key = JSON.stringify({ ...params, sales_mult: 1, supplier_delay: 0, delay: DEFAULTS.delay, supplier_terms: 0 });
  useEffect(() => {
    const t = setTimeout(() => {
      api<Dashboard>(`/dashboard?${qs(JSON.parse(key))}`).then(setBase).catch(() => {});
    }, 300);
    return () => clearTimeout(t);
  }, [key]);

  if (needsData) return <Empty />;
  if (!data) return <Skeleton className="h-96" />;

  const pct = Math.round((params.sales_mult - 1) * 100);
  const changed = params.sales_mult !== 1 || params.supplier_delay !== 0 || params.delay !== DEFAULTS.delay || params.supplier_terms !== 0;

  return (
    <div className="space-y-6">
      {!cashSet && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-200">
          {isGuest
            ? "Demo uses sample cash of Rs 10,00,000. Change it in Settings (Cash in hand today)."
            : "This view uses a placeholder cash balance of Rs 10,00,000. Enter your real balance in Settings (Cash in hand today) to get a true runway."}
        </div>
      )}
      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <Card className={cn("p-5 transition-opacity", loading && "opacity-70")}>
          <div className="mb-3 flex items-center justify-between">
            <div className="font-medium">Cash in hand (dashed line = if nothing changes)</div>
            <div className="text-sm text-muted-foreground">
              {!cashSet && !isGuest ? "Add your cash balance to see runway" : data.runway_days != null ? <span className="font-medium text-red-600">Cash runs out in {data.runway_days} days</span> : "Cash stays positive"}
            </div>
          </div>
          <CashChart d={data} base={changed ? base : null} range={params.horizon} height={340} />
        </Card>

        <Card className="space-y-5 p-5">
          <div className="font-medium">What if...</div>
          <Slider label={`Sales change ${pct >= 0 ? "+" : ""}${pct}%`} min={0.5} max={1.5} step={0.05} value={params.sales_mult} onValue={(v) => setParams({ sales_mult: v })} />
          <Slider label={`Supplier delivers ${params.supplier_delay} days late`} min={0} max={30} step={1} value={params.supplier_delay} onValue={(v) => setParams({ supplier_delay: v })} />
          <Slider label={`Customers pay you after ${params.delay} days`} min={0} max={60} step={1} value={params.delay} onValue={(v) => setParams({ delay: v })} />
          <Slider label={`You pay supplier after ${params.supplier_terms} days`} min={0} max={60} step={1} value={params.supplier_terms} onValue={(v) => setParams({ supplier_terms: v })} />
          <Button variant="outline" onClick={() => setParams({ sales_mult: 1, supplier_delay: 0, delay: DEFAULTS.delay, supplier_terms: 0 })}>Reset</Button>
        </Card>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {["30", "60", "90"].filter((k) => data.summary[k]).map((k) => (
          <Card key={k} className="p-5">
            <div className="text-sm text-muted-foreground">Cash after {k} days</div>
            <div className={cn("mt-2 text-2xl font-semibold", data.summary[k].end_balance < 0 && "text-red-600")}>{fmtCompact(data.summary[k].end_balance)}</div>
            <div className="text-xs text-muted-foreground">profit in this time {fmtCompact(data.summary[k].profit)}</div>
          </Card>
        ))}
        <Card className="p-5">
          <div className="text-sm text-muted-foreground">Supplier orders to pay</div>
          <div className="mt-2 text-2xl font-semibold">{fmtCompact(data.po.total)}</div>
          <div className="text-xs text-muted-foreground">{data.po.count} orders to suppliers</div>
        </Card>
      </div>
    </div>
  );
}