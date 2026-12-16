"use client";
import { Fragment, useEffect, useMemo, useState } from "react";
import { ColumnDef, flexRender, getCoreRowModel, getFilteredRowModel, getSortedRowModel, SortingState, useReactTable } from "@tanstack/react-table";
import { ArrowUpDown, Download, Search, SlidersHorizontal } from "lucide-react";
import { Badge, Button, Card, Drawer, Input, Skeleton } from "@/components/ui";
import { SkuChart } from "@/components/charts";
import { ProductName } from "@/components/product-name";
import { Empty } from "@/components/empty";
import { ParamsPanel } from "@/components/params-panel";
import { useDash } from "@/components/dashboard-provider";
import { api } from "@/lib/api";
import { WhatsAppOrders } from "@/components/whatsapp";
import { cn, fmtINR, fmtNum } from "@/lib/utils";
import { CONFIDENCE_LABEL, STATUS_HELP, STATUS_LABEL } from "@/lib/labels";
import type { Row } from "@/lib/types";

const ORDER = { critical: 0, reorder: 1, overstock: 2, ok: 3 } as const;
const CHIPS = ["all", "critical", "reorder", "overstock", "ok"] as const;

function exportPO(rows: Row[]) {
  const head = "product,name,order_quantity,approx_cost_per_unit,approx_total_cost,delivery_days,runs_out_on";
  const lines = rows
    .filter((r) => r.order_qty > 0)
    .map((r) => [r.sku, JSON.stringify(r.name ?? ""), r.order_qty, (r.order_cost / r.order_qty).toFixed(2), r.order_cost, r.lead_time_days, r.stockout_date ?? ""].join(","));
  const url = URL.createObjectURL(new Blob([[head, ...lines].join("\n")], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "order_list.csv";
  a.click();
  URL.revokeObjectURL(url);
}

function Detail({ r, horizon }: { r: Row; horizon: number }) {
  const [s, setS] = useState<any>(null);
  useEffect(() => {
    api(`/sku/${encodeURIComponent(r.sku)}?horizon=${horizon}`).then(setS).catch(() => {});
  }, [r.sku, horizon]);
  const stat = (k: string, v: string) => (
    <div><div className="text-xs text-muted-foreground">{k}</div><div className="font-medium">{v}</div></div>
  );
  return (
    <div className="grid gap-4 p-4 md:grid-cols-[220px_1fr]">
      <div className="grid grid-cols-2 gap-3 text-sm">
        {stat("Extra buffer stock", fmtNum(r.safety_stock))}
        {stat("Best order size", fmtNum(r.eoq))}
        {stat("Reorder when stock hits", fmtNum(r.reorder_point))}
        {stat("Stock lasts (days)", fmtNum(r.days_cover))}
        {stat("How sure are we", s ? CONFIDENCE_LABEL[s.explain.confidence] ?? "-" : "...")}
        {r.abc && stat("Importance / steadiness", `${r.abc} / ${r.xyz}`)}
        {r.order_adjusted && stat("Order size", "rounded to pack / minimum")}
      </div>
      <div>
        {s ? <SkuChart s={s} /> : <Skeleton className="h-44" />}
        {s && <p className="mt-2 text-xs text-muted-foreground">{s.explain.text}</p>}
        {s && s.censored_days > 0 && <p className="mt-1 text-xs text-muted-foreground">{s.censored_days} out-of-stock days were not counted as low demand.</p>}
        {r.dead_stock_action && (
          <p className="mt-2 rounded-lg bg-blue-500/10 p-2 text-xs text-blue-700 dark:text-blue-300">
            {r.dead_stock_action} Could free about {fmtINR(r.cash_freed ?? 0)}.
          </p>
        )}
      </div>
    </div>
  );
}

export default function Inventory() {
  const { data, needsData, params } = useDash();
  const [sorting, setSorting] = useState<SortingState>([]);
  const [q, setQ] = useState("");
  const [chip, setChip] = useState<(typeof CHIPS)[number]>("all");
  const [open, setOpen] = useState<string | null>(null);
  const [sel, setSel] = useState<Set<string>>(new Set());
  const [drawer, setDrawer] = useState(false);

  const rows = useMemo(() => (data?.inventory ?? []).filter((r) => chip === "all" || r.status === chip), [data, chip]);

  const cols = useMemo<ColumnDef<Row>[]>(
    () => [
      {
        id: "sku",
        header: "Product",
        // Search and sort use name + code + category, so owners can type "rice" or "SKU004".
        accessorFn: (r) => `${r.name ?? ""} ${r.sku} ${r.category ?? ""}`.trim().toLowerCase(),
        cell: (i) => <ProductName sku={i.row.original.sku} name={i.row.original.name} category={i.row.original.category} className="min-w-[10rem]" />,
      },
      { accessorKey: "abc", header: "ABC/XYZ", cell: (i) => (i.row.original.abc ? `${i.row.original.abc}/${i.row.original.xyz}` : "-") },
      { accessorKey: "status", header: "Status", cell: (i) => <Badge tone={i.getValue<string>()}>{STATUS_LABEL[i.getValue<string>()]}</Badge>, sortingFn: (a, b) => ORDER[a.original.status] - ORDER[b.original.status] },
      { accessorKey: "stock", header: "In stock", cell: (i) => fmtNum(i.getValue<number>()) },
      { accessorKey: "daily_demand", header: "Sells per day", cell: (i) => fmtNum(i.getValue<number>(), 2) },
      { accessorKey: "lead_time_days", header: "Delivery (days)" },
      { accessorKey: "reorder_point", header: "Reorder level", cell: (i) => fmtNum(i.getValue<number>()) },
      { accessorKey: "days_cover", header: "Stock lasts (days)", cell: (i) => fmtNum(i.getValue<number>()) },
      { accessorKey: "stockout_date", header: "Runs out on", cell: (i) => i.getValue<string | null>() ?? "-" },
      { accessorKey: "order_qty", header: "Order quantity", cell: (i) => <span>{i.getValue<number>()}{i.row.original.order_adjusted && <span title="Rounded up to your minimum order or pack size"> *</span>}</span> },
      { accessorKey: "order_cost", header: "Order cost", cell: (i) => fmtINR(i.getValue<number>()) },
    ],
    [],
  );

  const table = useReactTable({
    data: rows,
    columns: cols,
    state: { sorting, globalFilter: q },
    onSortingChange: setSorting,
    onGlobalFilterChange: setQ,
    globalFilterFn: (row, _id, value) => String(row.getValue("sku")).includes(String(value ?? "").toLowerCase()),
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });

  if (needsData) return <Empty />;
  if (!data) return <Skeleton className="h-96" />;

  const shown = table.getRowModel().rows.map((r) => r.original);
  const toExport = sel.size ? shown.filter((r) => sel.has(r.sku)) : shown;
  const toggle = (sku: string) => setSel((s) => { const n = new Set(s); n.has(sku) ? n.delete(sku) : n.add(sku); return n; });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative w-full sm:w-64">
          <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
          <Input className="pl-9" placeholder="Search by name or code" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="flex flex-wrap gap-1">
          {CHIPS.map((c) => (
            <button key={c} onClick={() => setChip(c)} className={cn("rounded-full px-3 py-1.5 text-xs font-medium ", chip === c ? "bg-primary text-primary-foreground" : "bg-muted")}>
              {c === "all" ? "All" : STATUS_LABEL[c]}
            </button>
          ))}
        </div>
        <div className="flex w-full flex-wrap gap-2 sm:ml-auto sm:w-auto">
          <WhatsAppOrders />
          <Button variant="outline" onClick={() => setDrawer(true)}><SlidersHorizontal className="h-4 w-4" /> Settings</Button>
          <Button onClick={() => exportPO(toExport)}><Download className="h-4 w-4" /> Download order list{sel.size ? ` (${sel.size})` : ""}</Button>
        </div>
      </div>

      {data.inventory_missing && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-200">
          You have not uploaded your current stock, so the numbers below assume 14 days of stock for every product. Upload your stock file on the Upload data page for real advice.
        </div>
      )}
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {(["critical", "reorder", "overstock", "ok"] as const).map((k) => (
          <span key={k}><span className="font-medium text-foreground">{STATUS_LABEL[k]}:</span> {STATUS_HELP[k]}</span>
        ))}
      </div>

      <Card className="overflow-hidden">
        <div className="max-h-[65vh] overflow-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 z-10 bg-card shadow-[0_1px_0_hsl(var(--border))]">
              {table.getHeaderGroups().map((hg) => (
                <tr key={hg.id}>
                  <th className="w-10 p-3" />
                  {hg.headers.map((h) => (
                    <th key={h.id} className="cursor-pointer select-none whitespace-nowrap p-3 text-left text-xs font-medium text-muted-foreground" onClick={h.column.getToggleSortingHandler()}>
                      <span className="inline-flex items-center gap-1">{flexRender(h.column.columnDef.header, h.getContext())}<ArrowUpDown className="h-3 w-3" /></span>
                    </th>
                  ))}
                </tr>
              ))}
            </thead>
            <tbody>
              {table.getRowModel().rows.map((row) => (
                <Fragment key={row.id}>
                  <tr className="cursor-pointer border-t hover:bg-muted/50" onClick={() => setOpen(open === row.original.sku ? null : row.original.sku)}>
                    <td className="p-3" onClick={(e) => e.stopPropagation()}>
                      <input type="checkbox" checked={sel.has(row.original.sku)} onChange={() => toggle(row.original.sku)} />
                    </td>
                    {row.getVisibleCells().map((c) => (
                      <td key={c.id} className="whitespace-nowrap p-3">{flexRender(c.column.columnDef.cell, c.getContext())}</td>
                    ))}
                  </tr>
                  {open === row.original.sku && (
                    <tr className="border-t bg-muted/30">
                      <td colSpan={cols.length + 1}><Detail r={row.original} horizon={params.horizon} /></td>
                    </tr>
                  )}
                </Fragment>
              ))}
              {shown.length === 0 && (
                <tr><td colSpan={cols.length + 1} className="p-10 text-center text-muted-foreground">No products match.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Drawer open={drawer} onClose={() => setDrawer(false)} title="Planning settings">
        <ParamsPanel />
      </Drawer>
    </div>
  );
}