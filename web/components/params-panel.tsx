"use client";
import { Button, Input, Slider } from "@/components/ui";
import { useDash } from "@/components/dashboard-provider";
import { toast } from "sonner";
import { post, qs } from "@/lib/api";

function Num({ label, hint, value, step, onValue }: { label: string; hint?: string; value: number; step: number; onValue: (v: number) => void }) {
  return (
    <label className="block space-y-1 text-sm">
      <span className="text-muted-foreground">{label}</span>
      <Input type="number" value={value} step={step} min={0} onChange={(e) => onValue(Number(e.target.value) || 0)} />
      {hint && <span className="block text-xs text-muted-foreground">{hint}</span>}
    </label>
  );
}

export function ParamsPanel() {
  const { params: p, setParams, reset } = useDash();
  return (
    <div className="space-y-5">
      <Num label="Cash in hand today (Rs)" hint="Bank balance plus cash you can use." value={p.opening_cash} step={10000} onValue={(v) => setParams({ opening_cash: v })} />
      <Num label="Cost to place one supplier order (Rs)" hint="Transport, calls, handling. Used to decide order size." value={p.ordering_cost} step={50} onValue={(v) => setParams({ ordering_cost: v })} />
      <div className="space-y-1">
        <Slider label={`Keep products available ${(p.service * 100).toFixed(0)}% of the time`} min={0.8} max={0.99} step={0.01} value={p.service} onValue={(v) => setParams({ service: v })} />
        <span className="block text-xs text-muted-foreground">Higher = fewer missed sales, but more money in stock.</span>
      </div>
      <div className="space-y-1">
        <Slider label={`Cost of keeping stock ${(p.holding_rate * 100).toFixed(0)}% per year`} min={0.05} max={0.5} step={0.01} value={p.holding_rate} onValue={(v) => setParams({ holding_rate: v })} />
        <span className="block text-xs text-muted-foreground">Rent, damage, interest on money tied up in stock.</span>
      </div>
      <Num label="GST you pay (%)" hint="Optional. Used for products without their own GST % in your product details file." value={p.gst_rate} step={1} onValue={(v) => setParams({ gst_rate: Math.min(v, 28) })} />
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={p.gst_inclusive} onChange={(e) => setParams({ gst_inclusive: e.target.checked })} />
        <span className="text-muted-foreground">My selling prices already include GST</span>
      </label>
      <div className="space-y-3 rounded-xl border p-3">
        <div className="text-sm font-medium">Planning a sale?</div>
        <Num label="Discount (%)" hint="0 = no sale. We estimate extra units from how your customers reacted to past price cuts." value={p.promo_discount} step={5} onValue={(v) => setParams({ promo_discount: Math.min(v, 70) })} />
        {p.promo_discount > 0 && (
          <div className="grid grid-cols-2 gap-3">
            <Num label="Starts in (days)" value={p.promo_start} step={1} onValue={(v) => setParams({ promo_start: Math.min(Math.round(v), 179) })} />
            <Num label="Lasts (days)" value={p.promo_days} step={1} onValue={(v) => setParams({ promo_days: Math.min(Math.max(Math.round(v), 1), 60) })} />
          </div>
        )}
      </div>
      <Num label="Loan EMI per month (Rs)" hint="Optional. Taken out of your cash every 30 days." value={p.loan_emi} step={1000} onValue={(v) => setParams({ loan_emi: v })} />
      <label className="block space-y-2 text-sm">
        <span className="text-muted-foreground">Look ahead</span>
        <select
          className="h-10 w-full rounded-xl border border-input bg-background px-3 text-sm"
          value={p.horizon}
          onChange={(e) => setParams({ horizon: Number(e.target.value) })}
        >
          {[30, 60, 90, 120, 180].map((h) => (
            <option key={h} value={h}>Next {h} days</option>
          ))}
        </select>
      </label>
      <Button
        variant="outline"
        onClick={() =>
          post(`/alerts/email?${qs({ horizon: p.horizon, opening_cash: p.opening_cash })}`)
            .then(() => toast.success("Sent to your email"))
            .catch((e) => toast.error(e.message))
        }
      >
        Email me today's to-do list
      </Button>
      <Button variant="outline" onClick={reset}>Reset to default</Button>
    </div>
  );
}
