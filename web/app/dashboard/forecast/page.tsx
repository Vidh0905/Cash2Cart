"use client";
import { useState } from "react";
import { Card, Skeleton } from "@/components/ui";
import { MoversChart, RevenueChart } from "@/components/charts";
import { ProductName } from "@/components/product-name";
import { Empty } from "@/components/empty";
import { useDash } from "@/components/dashboard-provider";
import { useInsights } from "@/lib/use-insights";
import { cn, fmtCompact } from "@/lib/utils";

export default function Forecast() {
  const { data, needsData, params } = useDash();
  const ins = useInsights();
  const [range, setRange] = useState(60);
  if (needsData) return <Empty />;
  if (!data) return <Skeleton className="h-96" />;
  const ranges = [30, 60, 90].filter((r) => r <= params.horizon);
  return (
    <div className="space-y-6">
      <Card className="p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="font-medium">Expected sales and likely range</div>
          <div className="flex gap-1">
            {ranges.map((r) => (
              <button key={r} onClick={() => setRange(r)} className={cn("rounded-lg px-3 py-1 text-xs font-medium", range === r ? "bg-primary text-primary-foreground" : "bg-muted")}>
                {r} days
              </button>
            ))}
          </div>
        </div>
        <RevenueChart d={data} range={range} height={340} />
        <p className="mt-2 text-xs text-muted-foreground">Shaded area: sales should stay inside it about 8 days out of 10.</p>
      </Card>

      <div className="grid gap-4 sm:grid-cols-3">
        {["30", "60", "90"].filter((k) => data.summary[k]).map((k) => (
          <Card key={k} className="p-5">
            <div className="text-sm text-muted-foreground">Expected sales, next {k} days</div>
            <div className="mt-2 text-3xl font-semibold">{fmtCompact(data.summary[k].revenue)}</div>
            <div className="text-xs text-muted-foreground">expected profit {fmtCompact(data.summary[k].profit)}</div>
          </Card>
        ))}
      </div>

      {ins && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="p-5 lg:col-span-2">
            <div className="mb-1 font-medium">Which products are moving</div>
            <p className="mb-3 text-xs text-muted-foreground">Change in sales compared with the month before. Green bars are going up, red bars are slowing down.</p>
            {ins.growing.length + ins.falling.length > 0 ? (
              <MoversChart
                rows={[
                  ...ins.growing.map((g) => ({ name: g.name || g.sku, value: g.change_pct })),
                  ...ins.falling.map((g) => ({ name: g.name || g.sku, value: g.change_pct })),
                ]}
              />
            ) : <p className="text-sm text-muted-foreground">No product is clearly growing or slowing down right now.</p>}
          </Card>
          {ins.hard_to_predict.length > 0 && (
            <Card className="p-5 lg:col-span-2">
              <div className="mb-1 font-medium">Products that are hard to predict</div>
              <p className="mb-3 text-xs text-muted-foreground">Their sales jump around, so our guess is less sure. Keep a little extra stock.</p>
              <ul className="grid gap-2 text-sm sm:grid-cols-2">
                {ins.hard_to_predict.map((h) => (
                  <li key={h.sku} className="flex items-center justify-between gap-3 rounded-xl bg-muted/60 px-3 py-2"><ProductName sku={h.sku} name={h.name} /><span className="shrink-0 text-muted-foreground">{h.reason}</span></li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}