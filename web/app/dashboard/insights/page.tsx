"use client";
import type { ReactNode } from "react";
import { Card, Skeleton } from "@/components/ui";
import { ProductName } from "@/components/product-name";
import { BarsChart, DonutChart, PALETTE } from "@/components/charts";
import { Empty } from "@/components/empty";
import { useDash } from "@/components/dashboard-provider";
import { useInsights } from "@/lib/use-insights";
import { fmtCompact, fmtINR } from "@/lib/utils";

function Row({ left, right, sub }: { left: ReactNode; right: string; sub?: string }) {
  return (
    <li className="flex items-center justify-between gap-3 rounded-xl bg-muted/60 px-3 py-2 text-sm">
      <span className="min-w-0 font-medium">{left}</span>
      <span className="text-right text-muted-foreground">{right}{sub && <span className="block text-xs">{sub}</span>}</span>
    </li>
  );
}

export default function InsightsPage() {
  const { needsData } = useDash();
  const ins = useInsights();
  if (needsData) return <Empty />;
  if (!ins) return <Skeleton className="h-96" />;
  const best = [...ins.weekdays].sort((a, b) => b.revenue - a.revenue)[0];

  return (
    <div className="space-y-6">
      {ins.notes.map((n) => (
        <div key={n} className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-200">{n}</div>
      ))}

      <Card className="p-5">
        <div className="mb-3 font-medium">What your data says</div>
        <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">{ins.story.map((t) => <li key={t}>{t}</li>)}</ul>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-3 font-medium">Sales and profit by month</div>
          <BarsChart
            rows={ins.monthly.map((m) => ({ x: m.month.slice(2), Sales: m.revenue, Profit: m.profit }))}
            keys={[{ k: "Sales", name: "Sales" }, { k: "Profit", name: "Profit before expenses", color: "hsl(var(--muted-foreground))" }]}
          />
        </Card>
        <Card className="p-5">
          <div className="mb-1 font-medium">Which day sells most</div>
          <p className="mb-3 text-xs text-muted-foreground">Average sales per weekday, last 8 weeks. Best day: {best.day}.</p>
          <BarsChart rows={ins.weekdays.map((w) => ({ x: w.day.slice(0, 3), Sales: w.revenue }))} keys={[{ k: "Sales", name: "Sales" }]} />
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-3 font-medium">Best sellers (last 90 days)</div>
          <ul className="space-y-2">
            {ins.best_sellers.map((b) => (
              <Row key={b.sku} left={<ProductName sku={b.sku} name={b.name} />} right={`${fmtCompact(b.revenue)} (${b.share_pct}% of sales)`} sub={`you keep ${b.margin_pct}% as profit`} />
            ))}
          </ul>
        </Card>

        <Card className="p-5">
          <div className="mb-1 font-medium">Money stuck in slow stock</div>
          <div className="mb-3 text-2xl font-semibold">{fmtINR(ins.slow_stock.total)}</div>
          {ins.slow_stock.items.length ? (
            <ul className="space-y-2">
              {ins.slow_stock.items.map((s) => (
                <Row key={s.sku} left={<ProductName sku={s.sku} name={s.name} />} right={fmtINR(s.money_stuck)} sub={`${Math.round(s.days_cover)} days of stock`} />
              ))}
            </ul>
          ) : <p className="text-sm text-muted-foreground">No product has too much stock. Good.</p>}
        </Card>

        <Card className="p-5">
          <div className="mb-1 font-medium">Low profit products</div>
          <p className="mb-3 text-xs text-muted-foreground">You keep less than 20% of the price. Check price or buying cost.</p>
          {ins.low_margin.length ? (
            <ul className="space-y-2">
              {ins.low_margin.map((l) => <Row key={l.sku} left={<ProductName sku={l.sku} name={l.name} />} right={`${l.margin_pct}% profit`} sub={`sales ${fmtCompact(l.revenue)}`} />)}
            </ul>
          ) : <p className="text-sm text-muted-foreground">All your main products have healthy profit.</p>}
        </Card>

        <Card className="p-5">
          <div className="mb-3 font-medium">Where your expenses go (last 90 days)</div>
          {ins.expenses.length ? (
            <div className="grid items-center gap-4 sm:grid-cols-[150px_minmax(0,1fr)] lg:grid-cols-1 xl:grid-cols-[150px_minmax(0,1fr)]">
              <DonutChart
                data={ins.expenses.map((e, i) => ({ name: e.category, value: e.amount, color: PALETTE[i % PALETTE.length] }))}
                height={150}
                fmt={fmtINR}
                center={{ top: fmtCompact(ins.expenses.reduce((a, e) => a + e.amount, 0)), bottom: "total" }}
              />
              <ul className="space-y-2">
                {ins.expenses.map((e, i) => (
                  <Row
                    key={e.category}
                    left={
                      <span className="flex items-center gap-2">
                        <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} />
                        {e.category}
                      </span>
                    }
                    right={fmtINR(e.amount)}
                    sub={`${e.share_pct}% of expenses`}
                  />
                ))}
              </ul>
            </div>
          ) : <p className="text-sm text-muted-foreground">Upload your expenses to see this.</p>}
        </Card>
      </div>
    </div>
  );
}