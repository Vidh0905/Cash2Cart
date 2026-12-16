"use client";
import { useState } from "react";
import { Copy, MessageCircle } from "lucide-react";
import { toast } from "sonner";
import { Button, Drawer } from "@/components/ui";
import { api } from "@/lib/api";
import { getLang } from "@/lib/lang";
import { fmtINR } from "@/lib/utils";
import type { WaOrder } from "@/lib/types";

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    toast.success("Copied");
  } catch {
    toast.error("Could not copy. Select the text and copy it by hand.");
  }
}

/** Opens WhatsApp with today's summary typed in, ready to send to yourself or your partner. */
export function WhatsAppSummary() {
  const [busy, setBusy] = useState(false);
  return (
    <Button
      variant="outline"
      size="sm"
      loading={busy}
      onClick={async () => {
        setBusy(true);
        try {
          const r = await api<{ link: string }>(`/whatsapp/summary?lang=${getLang()}`);
          window.open(r.link, "_blank", "noopener");
        } catch (e: any) {
          toast.error(e.message);
        } finally {
          setBusy(false);
        }
      }}
    >
      <MessageCircle className="h-4 w-4" /> Share on WhatsApp
    </Button>
  );
}

/** One ready-to-send order message per supplier. */
export function WhatsAppOrders() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [orders, setOrders] = useState<WaOrder[] | null>(null);

  async function load() {
    setBusy(true);
    try {
      const r = await api<{ orders: WaOrder[] }>(`/whatsapp/orders?lang=${getLang()}`);
      setOrders(r.orders);
      setOpen(true);
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button variant="outline" loading={busy} onClick={load}>
        <MessageCircle className="h-4 w-4" /> Order messages
      </Button>
      <Drawer open={open} onClose={() => setOpen(false)} title="Order messages for suppliers">
        {orders && orders.length === 0 && <p className="text-sm text-muted-foreground">Nothing to order right now.</p>}
        <div className="space-y-4">
          {orders?.map((o, i) => (
            <div key={i} className="space-y-2 rounded-xl border p-3 text-sm">
              <div className="font-medium">
                {o.supplier ?? "Supplier"} <span className="text-xs text-muted-foreground">({o.items} products, about {fmtINR(o.total_cost)})</span>
              </div>
              <pre className="whitespace-pre-wrap rounded-lg bg-muted/60 p-2 text-xs">{o.text}</pre>
              <div className="flex gap-2">
                <a href={o.link} target="_blank" rel="noopener noreferrer" className="inline-flex h-9 items-center gap-1 rounded-xl bg-primary px-3 text-xs font-medium text-primary-foreground">
                  <MessageCircle className="h-3 w-3" /> Open in WhatsApp
                </a>
                <Button size="sm" variant="outline" onClick={() => copy(o.text)}><Copy className="h-3 w-3" /> Copy</Button>
              </div>
            </div>
          ))}
        </div>
        <p className="mt-4 text-xs text-muted-foreground">Add a supplier name and WhatsApp number in the product details file to send straight to them.</p>
      </Drawer>
    </>
  );
}
