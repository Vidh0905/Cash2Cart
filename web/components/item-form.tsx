"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button, Drawer, Input } from "@/components/ui";
import { api } from "@/lib/api";

export type Item = {
  sku: string;
  name: string | null;
  category: string | null;
  current_stock: number | null;
  lead_time_days: number | null;
  gst_rate: number | null;
  moq: number | null;
  pack_size: number | null;
  supplier: string | null;
  supplier_phone: string | null;
  price: number | null;
  cost: number | null;
  sold_30d: number;
  has_sales: boolean;
};

type Form = {
  name: string;
  sku: string;
  category: string;
  current_stock: string;
  lead_time_days: string;
  gst_rate: string;
  moq: string;
  pack_size: string;
  supplier: string;
  supplier_phone: string;
};

const EMPTY: Form = {
  name: "", sku: "", category: "", current_stock: "", lead_time_days: "",
  gst_rate: "", moq: "", pack_size: "", supplier: "", supplier_phone: "",
};

const s = (v: string | number | null) => (v == null ? "" : String(v));
const toForm = (i: Item): Form => ({
  name: s(i.name), sku: i.sku, category: s(i.category), current_stock: s(i.current_stock),
  lead_time_days: s(i.lead_time_days), gst_rate: s(i.gst_rate), moq: s(i.moq), pack_size: s(i.pack_size),
  supplier: s(i.supplier), supplier_phone: s(i.supplier_phone),
});
const num = (v: string) => (v.trim() === "" ? null : Number(v));
const text = (v: string) => (v.trim() === "" ? null : v.trim());

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="block space-y-1.5 text-sm">
      <span className="font-medium">{label}</span>
      {children}
      {hint && <span className="block text-xs text-muted-foreground">{hint}</span>}
    </label>
  );
}

export function ItemForm({
  open, item, categories, onClose, onSaved,
}: {
  open: boolean;
  item: Item | null; // null = add a new item
  categories: string[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const [f, setF] = useState<Form>(EMPTY);
  const [busy, setBusy] = useState(false);
  const editing = item !== null;

  useEffect(() => {
    if (open) setF(item ? toForm(item) : EMPTY);
  }, [open, item]);

  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement>) => setF((p) => ({ ...p, [k]: e.target.value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!f.name.trim()) return toast.error("Please enter the item name");
    const numbers = [f.current_stock, f.lead_time_days, f.gst_rate, f.moq, f.pack_size].map(num);
    if (numbers.some((n) => n !== null && !Number.isFinite(n))) return toast.error("Please enter numbers only in the number boxes");

    const body: Record<string, unknown> = {
      name: f.name.trim(),
      category: text(f.category),
      lead_time_days: num(f.lead_time_days),
      gst_rate: num(f.gst_rate),
      moq: num(f.moq),
      pack_size: num(f.pack_size),
      supplier: text(f.supplier),
      supplier_phone: text(f.supplier_phone),
    };
    if (num(f.current_stock) !== null) body.current_stock = num(f.current_stock);
    if (!editing && text(f.sku)) body.sku = text(f.sku);

    setBusy(true);
    try {
      if (editing) {
        await api(`/items/${encodeURIComponent(item!.sku)}`, { method: "PATCH", body: JSON.stringify(body) });
        toast.success("Item updated");
      } else {
        await api("/items", { method: "POST", body: JSON.stringify(body) });
        toast.success(`${f.name.trim()} added`);
      }
      onSaved();
      onClose();
    } catch (err: any) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Drawer open={open} onClose={onClose} title={editing ? "Edit item" : "Add a new item"}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Item name *">
          <Input value={f.name} onChange={set("name")} placeholder="e.g. Basmati Rice 5kg" autoFocus maxLength={200} />
        </Field>

        <Field label="Item code (SKU)" hint={editing ? "The code cannot be changed after the item is created." : "Optional. Leave blank and we will make one for you."}>
          <Input value={f.sku} onChange={set("sku")} placeholder="e.g. RICE-5KG" disabled={editing} maxLength={100} />
        </Field>

        <Field label="Category">
          <Input value={f.category} onChange={set("category")} list="item-categories" placeholder="e.g. Grocery" maxLength={100} />
          <datalist id="item-categories">{categories.map((c) => <option key={c} value={c} />)}</datalist>
        </Field>

        <div className="grid grid-cols-2 gap-3">
          <Field label="Stock in hand" hint={editing ? "Sets the exact number you have now." : undefined}>
            <Input type="number" inputMode="decimal" min={0} step="any" value={f.current_stock} onChange={set("current_stock")} placeholder="0" />
          </Field>
          <Field label="Delivery days" hint="Days supplier takes to deliver">
            <Input type="number" inputMode="numeric" min={1} max={365} value={f.lead_time_days} onChange={set("lead_time_days")} placeholder="7" />
          </Field>
        </div>

        <details className="rounded-xl border p-3 text-sm" open={editing && !!(item?.supplier || item?.moq || item?.pack_size || item?.gst_rate)}>
          <summary className="cursor-pointer font-medium">More details (optional)</summary>
          <div className="mt-3 space-y-3">
            <div className="grid grid-cols-3 gap-3">
              <Field label="GST %"><Input type="number" inputMode="decimal" min={0} max={40} step="any" value={f.gst_rate} onChange={set("gst_rate")} /></Field>
              <Field label="Min order"><Input type="number" inputMode="decimal" min={0} step="any" value={f.moq} onChange={set("moq")} /></Field>
              <Field label="Pack size"><Input type="number" inputMode="decimal" min={1} step="any" value={f.pack_size} onChange={set("pack_size")} /></Field>
            </div>
            <Field label="Supplier name"><Input value={f.supplier} onChange={set("supplier")} maxLength={200} /></Field>
            <Field label="Supplier WhatsApp number" hint="Used to send order messages in one tap."><Input type="tel" inputMode="tel" value={f.supplier_phone} onChange={set("supplier_phone")} maxLength={30} /></Field>
          </div>
        </details>

        {!editing && (
          <p className="rounded-xl bg-muted/60 p-3 text-xs text-muted-foreground">
            Price and sales forecasts for this item start once it has sales. Add its sales through the Upload data page.
          </p>
        )}

        <div className="flex gap-2 pt-2">
          <Button type="submit" loading={busy} className="flex-1">{editing ? "Save changes" : "Add item"}</Button>
          <Button type="button" variant="outline" onClick={onClose}>Cancel</Button>
        </div>
      </form>
    </Drawer>
  );
}