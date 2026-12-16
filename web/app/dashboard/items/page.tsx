"use client";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Boxes, IndianRupee, Minus, PackageX, Pencil, Plus, Search, Trash2, TriangleAlert } from "lucide-react";
import { toast } from "sonner";
import { Badge, Button, Card, Input, Skeleton, btn } from "@/components/ui";
import { ProductName } from "@/components/product-name";
import { ItemForm, type Item } from "@/components/item-form";
import { useDash } from "@/components/dashboard-provider";
import { api, post } from "@/lib/api";
import { STATUS_LABEL } from "@/lib/labels";
import { cn, fmtCompact, fmtINR, fmtNum } from "@/lib/utils";

const FILTERS = [
  { key: "all", label: "All" },
  { key: "attention", label: "Needs ordering" },
  { key: "out", label: "Out of stock" },
  { key: "new", label: "No sales yet" },
] as const;
type FilterKey = (typeof FILTERS)[number]["key"];

function Stepper({ item, onChange, onSet }: { item: Item; onChange: (d: number) => void; onSet: (v: number) => void }) {
  const [text, setText] = useState("");
  useEffect(() => setText(item.current_stock == null ? "" : String(item.current_stock)), [item.current_stock]);
  const commit = () => {
    const v = Number(text);
    if (text.trim() === "" || !Number.isFinite(v) || v < 0) return setText(item.current_stock == null ? "" : String(item.current_stock));
    if (v !== item.current_stock) onSet(v);
  };
  const side = "flex h-9 w-9 items-center justify-center transition-colors hover:bg-muted active:scale-95 disabled:opacity-40";
  return (
    <div className="inline-flex items-center overflow-hidden rounded-xl border bg-background">
      <button aria-label={`Take one ${item.name ?? item.sku} out of stock`} className={side} disabled={(item.current_stock ?? 0) <= 0} onClick={() => onChange(-1)}>
        <Minus className="h-4 w-4" />
      </button>
      <input
        aria-label="Stock in hand"
        inputMode="decimal"
        placeholder="-"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
        className="h-9 w-16 border-x bg-transparent text-center text-sm font-medium outline-none focus:bg-muted/50"
      />
      <button aria-label={`Add one ${item.name ?? item.sku} to stock`} className={side} onClick={() => onChange(1)}>
        <Plus className="h-4 w-4" />
      </button>
    </div>
  );
}

function Stat({ icon: Icon, label, value, tone }: { icon: any; label: string; value: string; tone?: "danger" }) {
  return (
    <Card className="flex items-center gap-3 p-4">
      <div className={cn("rounded-xl bg-muted p-2.5", tone === "danger" && "bg-red-500/10 text-red-600 dark:text-red-400")}><Icon className="h-4 w-4" /></div>
      <div className="min-w-0">
        <div className="truncate text-xs text-muted-foreground">{label}</div>
        <div className="text-xl font-semibold leading-tight">{value}</div>
      </div>
    </Card>
  );
}

export default function ItemsPage() {
  const { data, refresh } = useDash();
  const [items, setItems] = useState<Item[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState<FilterKey>("all");
  const [cat, setCat] = useState("");
  const [form, setForm] = useState<{ open: boolean; item: Item | null }>({ open: false, item: null });
  const [del, setDel] = useState<Item | null>(null);
  const [deleting, setDeleting] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const load = useCallback(() => {
    api<{ items: Item[] }>("/items")
      .then((r) => { setItems(r.items); setError(null); })
      .catch((e) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  // Recalculate the order plan once the owner stops clicking, not after every click.
  const softRefresh = useCallback(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(refresh, 900);
  }, [refresh]);
  useEffect(() => () => clearTimeout(timer.current), []);

  const plan = useMemo(() => new Map((data?.inventory ?? []).map((r) => [r.sku, r])), [data]);
  const categories = useMemo(() => Array.from(new Set((items ?? []).map((i) => i.category).filter(Boolean) as string[])).sort(), [items]);

  const needsOrder = (i: Item) => ["critical", "reorder"].includes(plan.get(i.sku)?.status ?? "");
  const shown = useMemo(() => {
    const t = q.trim().toLowerCase();
    return (items ?? []).filter((i) => {
      if (cat && i.category !== cat) return false;
      if (filter === "attention" && !needsOrder(i)) return false;
      if (filter === "out" && i.current_stock !== 0) return false;
      if (filter === "new" && i.has_sales) return false;
      return !t || [i.name, i.sku, i.category, i.supplier].some((x) => x?.toLowerCase().includes(t));
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [items, q, cat, filter, plan]);

  async function stock(item: Item, body: { change?: number; set_to?: number }) {
    const next = body.set_to ?? Math.max(0, (item.current_stock ?? 0) + (body.change ?? 0));
    setItems((l) => l && l.map((i) => (i.sku === item.sku ? { ...i, current_stock: next } : i)));
    try {
      const r = await post<{ current_stock: number }>("/items/stock", { sku: item.sku, ...body });
      setItems((l) => l && l.map((i) => (i.sku === item.sku ? { ...i, current_stock: r.current_stock } : i)));
      softRefresh();
    } catch (e: any) {
      toast.error(e.message);
      load();
    }
  }

  async function remove(history: boolean) {
    if (!del) return;
    setDeleting(true);
    try {
      await api(`/items/${encodeURIComponent(del.sku)}?history=${history}`, { method: "DELETE" });
      toast.success(`${del.name ?? del.sku} deleted`);
      setDel(null);
      load();
      refresh();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setDeleting(false);
    }
  }

  const saved = () => { load(); refresh(); };

  function status(i: Item) {
    const p = plan.get(i.sku);
    if (p) return <Badge tone={p.status}>{STATUS_LABEL[p.status]}</Badge>;
    const muted = "inline-flex rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium text-muted-foreground";
    if (i.current_stock == null) return <span className={muted}>Stock not set</span>;
    return <span className={muted}>{i.has_sales ? "Calculating" : "New, no sales yet"}</span>;
  }

  const actions = (i: Item) => (
    <div className="flex justify-end gap-1">
      <button aria-label="Edit item" title="Edit" onClick={() => setForm({ open: true, item: i })} className="rounded-lg p-2 text-muted-foreground transition hover:bg-muted hover:text-foreground"><Pencil className="h-4 w-4" /></button>
      <button aria-label="Delete item" title="Delete" onClick={() => setDel(i)} className="rounded-lg p-2 text-muted-foreground transition hover:bg-red-500/10 hover:text-red-600"><Trash2 className="h-4 w-4" /></button>
    </div>
  );

  if (error && !items) return <Card className="p-6 text-sm text-red-600">{error}</Card>;
  if (!items)
    return (
      <div className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-20" />)}</div>
        <Skeleton className="h-96" />
      </div>
    );

  const stockValue = items.reduce((a, i) => a + (i.current_stock ?? 0) * (i.cost ?? 0), 0);
  const outCount = items.filter((i) => i.current_stock === 0).length;
  const orderCount = items.filter(needsOrder).length;

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat icon={Boxes} label="Total items" value={String(items.length)} />
        <Stat icon={IndianRupee} label="Stock value (at cost)" value={fmtCompact(stockValue)} />
        <Stat icon={TriangleAlert} label="Need ordering" value={String(orderCount)} tone={orderCount ? "danger" : undefined} />
        <Stat icon={PackageX} label="Out of stock" value={String(outCount)} tone={outCount ? "danger" : undefined} />
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="relative w-full sm:w-72">
          <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
          <Input className="pl-9" placeholder="Search by name, code or supplier" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        {categories.length > 0 && (
          <select aria-label="Category" value={cat} onChange={(e) => setCat(e.target.value)} className="h-10 rounded-xl border border-input bg-background px-3 text-sm outline-none focus:ring-2 focus:ring-ring">
            <option value="">All categories</option>
            {categories.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        )}
        <Button className="ml-auto" onClick={() => setForm({ open: true, item: null })}><Plus className="h-4 w-4" /> Add item</Button>
      </div>

      <div className="-mt-2 flex flex-wrap gap-1">
        {FILTERS.map((f) => (
          <button key={f.key} onClick={() => setFilter(f.key)} className={cn("rounded-full px-3 py-1.5 text-xs font-medium transition-colors", filter === f.key ? "bg-primary text-primary-foreground" : "bg-muted hover:bg-muted/70")}>
            {f.label}
          </button>
        ))}
      </div>

      {items.length === 0 ? (
        <Card className="mx-auto flex max-w-lg flex-col items-center gap-4 p-10 text-center">
          <div className="rounded-2xl bg-muted p-4"><Boxes className="h-8 w-8 text-muted-foreground" /></div>
          <h2 className="text-xl font-semibold">No items yet</h2>
          <p className="text-sm text-muted-foreground">Add your first item here, or upload your sales and stock files to bring in everything at once.</p>
          <div className="flex gap-2">
            <Button onClick={() => setForm({ open: true, item: null })}><Plus className="h-4 w-4" /> Add item</Button>
            <Link href="/dashboard/data" className={btn("outline")}>Upload my data</Link>
          </div>
        </Card>
      ) : (
        <>
          {/* Desktop and tablet: table */}
          <Card className="hidden overflow-hidden md:block">
            <div className="max-h-[68vh] overflow-auto">
              <table className="w-full text-sm">
                <thead className="sticky top-0 z-10 bg-card shadow-[0_1px_0_hsl(var(--border))]">
                  <tr className="text-left text-xs font-medium text-muted-foreground">
                    <th className="p-3">Item</th>
                    <th className="p-3">Stock in hand</th>
                    <th className="p-3">Status</th>
                    <th className="p-3">Price</th>
                    <th className="p-3">Sold, last 30 days</th>
                    <th className="p-3">Supplier</th>
                    <th className="w-24 p-3" />
                  </tr>
                </thead>
                <tbody>
                  {shown.map((i) => (
                    <tr key={i.sku} className="border-t transition-colors hover:bg-muted/40">
                      <td className="max-w-[16rem] p-3"><ProductName sku={i.sku} name={i.name} category={i.category} /></td>
                      <td className="p-3"><Stepper item={i} onChange={(d) => stock(i, { change: d })} onSet={(v) => stock(i, { set_to: v })} /></td>
                      <td className="whitespace-nowrap p-3">{status(i)}</td>
                      <td className="whitespace-nowrap p-3">
                        {i.price != null ? fmtINR(i.price) : "-"}
                        {i.cost != null && <span className="block text-xs text-muted-foreground">cost {fmtINR(i.cost)}</span>}
                      </td>
                      <td className="p-3">{i.has_sales ? fmtNum(i.sold_30d, 0) : "-"}</td>
                      <td className="max-w-[10rem] truncate p-3 text-muted-foreground">{i.supplier ?? "-"}</td>
                      <td className="p-3">{actions(i)}</td>
                    </tr>
                  ))}
                  {shown.length === 0 && <tr><td colSpan={7} className="p-10 text-center text-muted-foreground">No items match.</td></tr>}
                </tbody>
              </table>
            </div>
          </Card>

          {/* Phones: cards */}
          <div className="space-y-3 md:hidden">
            {shown.map((i) => (
              <Card key={i.sku} className="space-y-3 p-4">
                <div className="flex items-start justify-between gap-2">
                  <ProductName sku={i.sku} name={i.name} category={i.category} />
                  {status(i)}
                </div>
                <div className="flex items-center justify-between gap-2">
                  <Stepper item={i} onChange={(d) => stock(i, { change: d })} onSet={(v) => stock(i, { set_to: v })} />
                  <div className="text-right text-xs text-muted-foreground">
                    <div className="text-sm font-medium text-foreground">{i.price != null ? fmtINR(i.price) : "No price yet"}</div>
                    {i.has_sales && <div>{fmtNum(i.sold_30d, 0)} sold in 30 days</div>}
                  </div>
                </div>
                <div className="flex items-center justify-between border-t pt-2">
                  <span className="truncate text-xs text-muted-foreground">{i.supplier ?? "No supplier added"}</span>
                  {actions(i)}
                </div>
              </Card>
            ))}
            {shown.length === 0 && <Card className="p-8 text-center text-sm text-muted-foreground">No items match.</Card>}
          </div>
        </>
      )}

      <ItemForm open={form.open} item={form.item} categories={categories} onClose={() => setForm((f) => ({ ...f, open: false }))} onSaved={saved} />

      {del && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Delete item">
          <div className="absolute inset-0 bg-black/40" onClick={() => !deleting && setDel(null)} />
          <Card className="relative w-full max-w-md space-y-4 p-6 shadow-xl">
            <div>
              <h3 className="text-lg font-semibold">Delete {del.name ?? del.sku}?</h3>
              <p className="mt-1 text-sm text-muted-foreground">
                {del.has_sales
                  ? "This item has past sales. You can keep that history so your sales totals and forecasts stay the same, or remove it completely."
                  : "This removes the item and its stock. This cannot be undone."}
              </p>
            </div>
            <div className="flex flex-col gap-2">
              {del.has_sales ? (
                <>
                  <Button variant="outline" loading={deleting} onClick={() => remove(false)}>Delete item, keep sales history</Button>
                  <Button variant="danger" loading={deleting} onClick={() => remove(true)}>Delete item and its sales history</Button>
                </>
              ) : (
                <Button variant="danger" loading={deleting} onClick={() => remove(false)}>Delete item</Button>
              )}
              <Button variant="ghost" disabled={deleting} onClick={() => setDel(null)}>Cancel</Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}