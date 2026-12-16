"use client";
import { useEffect, useRef, useState } from "react";
import { CheckCircle2, Download, FileSpreadsheet, FileUp, Loader2, PlugZap, ReceiptText } from "lucide-react";
import { toast } from "sonner";
import { Button, Card } from "@/components/ui";
import { api, post } from "@/lib/api";
import { useDash } from "@/components/dashboard-provider";
import { cn } from "@/lib/utils";

type Rep = { rows_in: number; rows_out: number; dropped: number; cost_defaulted: number; skus: number; warnings?: string[] };

function UploadCard({ kind, title, hint, ok, onDone }: { kind: string; title: string; hint: string; ok: boolean; onDone: () => void }) {
  const [drag, setDrag] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [rep, setRep] = useState<Rep | null>(null);
  const ref = useRef<HTMLInputElement>(null);

  async function send(f: File) {
    setFile(f);
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", f);
      const r = await api(`/upload/${kind}`, { method: "POST", body: fd });
      setRep(r.report);
      toast.success(`${title}: ${r.rows} rows loaded`);
      onDone();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-3 p-5">
      <div className="flex items-center justify-between">
        <div className="font-medium">{title}</div>
        {ok && <span className="inline-flex items-center gap-1 text-xs text-emerald-600"><CheckCircle2 className="h-4 w-4" /> loaded</span>}
      </div>
      <div
        onClick={() => ref.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files?.[0]; if (f) send(f); }}
        className={cn("flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed p-6 text-center text-sm text-muted-foreground transition", drag && "border-primary bg-primary/5")}
      >
        <FileUp className="h-6 w-6" />
        {busy ? "Reading your file..." : file ? `${file.name} (${(file.size / 1024).toFixed(0)} KB)` : "Drop your file here or click to choose"}
        <span className="text-xs">{hint}</span>
        <input ref={ref} type="file" accept=".csv,.xlsx,.xls,.pdf" hidden onChange={(e) => e.target.files?.[0] && send(e.target.files[0])} />
      </div>
      {rep && (
        <div className="rounded-xl bg-muted/60 p-3 text-xs">
          {rep.rows_out} of {rep.rows_in} rows used. {rep.dropped} skipped (blank or wrong values).
          {kind === "sales" && ` ${rep.skus} products found.`}
          {(rep as any).products_found > 0 && ` ${(rep as any).products_found} product names/details picked up.`}
          {rep.warnings?.map((w) => <div key={w} className="mt-1 text-amber-700 dark:text-amber-300">{w}</div>)}
        </div>
      )}
      <a href={`/api/template/${kind}`} className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
        <Download className="h-3 w-3" /> Download sample {kind} file
      </a>
    </Card>
  );
}

type Job = { id: number; status: "queued" | "running" | "done" | "failed"; progress: number; message?: string | null; error?: string | null; result?: any };
const SOURCES = [
  { key: "auto", label: "Detect automatically" },
  { key: "flipkart", label: "Flipkart Seller Hub" },
  { key: "amazon", label: "Amazon Seller Central" },
  { key: "shopify", label: "Shopify (Orders / Products)" },
];

// Big files run as a background job: we upload, then poll until it finishes.
function JobCard({
  title, icon, endpoint, accept, hint, button, sources, template, onDone,
}: {
  title: string; icon: React.ReactNode; endpoint: (source: string) => string; accept: string; hint: string; button: string;
  sources?: { key: string; label: string }[]; template?: { href: string; label: string }; onDone: () => void;
}) {
  const [source, setSource] = useState(sources?.[0]?.key ?? "");
  const [job, setJob] = useState<Job | null>(null);
  const [name, setName] = useState("");
  const [drag, setDrag] = useState(false);
  const ref = useRef<HTMLInputElement>(null);
  const busy = !!job && (job.status === "queued" || job.status === "running");

  async function send(f: File) {
    setName(f.name);
    setJob(null);
    try {
      const fd = new FormData();
      fd.append("file", f);
      let j: Job = await api(endpoint(source), { method: "POST", body: fd });
      setJob(j);
      while (j.status === "queued" || j.status === "running") {
        await new Promise((r) => setTimeout(r, 1200));
        j = await api(`/jobs/${j.id}`);
        setJob(j);
      }
      if (j.status === "done") { toast.success("File loaded"); onDone(); }
      else toast.error(j.error || "Upload failed");
    } catch (e: any) {
      toast.error(e.message);
    }
  }

  const saved = job?.result?.saved as Record<string, number> | undefined;
  return (
    <Card className="space-y-3 p-5">
      <div className="flex items-center gap-2 font-medium">{icon} {title}</div>
      {sources && (
        <select className="rounded-lg border bg-background px-3 py-2 text-sm" value={source} onChange={(e) => setSource(e.target.value)} disabled={busy}>
          {sources.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
        </select>
      )}
      <div
        onClick={() => !busy && ref.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files?.[0]; if (f && !busy) send(f); }}
        className={cn("flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed p-6 text-center text-sm text-muted-foreground transition", drag && "border-primary bg-primary/5")}
      >
        {busy ? <Loader2 className="h-6 w-6 animate-spin" /> : <FileUp className="h-6 w-6" />}
        {busy ? `Working... ${Math.round((job?.progress ?? 0) * 100)}%` : name || button}
        <span className="text-xs">{hint}</span>
        <input ref={ref} type="file" accept={accept} hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) send(f); e.target.value = ""; }} />
      </div>
      {busy && job?.message && <div className="text-xs">{job.message}</div>}
      {job?.status === "failed" && <div className="rounded-xl bg-red-50 p-3 text-xs text-red-700 dark:bg-red-950 dark:text-red-300">{job.error}</div>}
      {job?.status === "done" && (
        <div className="rounded-xl bg-muted/60 p-3 text-xs">
          Loaded from {job.result?.source}: {saved && Object.entries(saved).map(([k, v]) => `${v} ${k}`).join(", ")}.
          {job.result?.notes?.map((n: string) => <div key={n} className="mt-1 text-amber-700 dark:text-amber-300">{n}</div>)}
          {job.result?.sales_report?.warnings?.map((w: string) => <div key={w} className="mt-1 text-amber-700 dark:text-amber-300">{w}</div>)}
        </div>
      )}
      {template && (
        <a href={template.href} className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
          <Download className="h-3 w-3" /> {template.label}
        </a>
      )}
    </Card>
  );
}

export default function DataPage() {
  const { refresh } = useDash();
  const [st, setSt] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState(false);
  const load = () => api("/status").then(setSt).catch(() => {});
  useEffect(() => { load(); }, []);
  const done = () => { load(); refresh(); };

  return (
    <div className="space-y-6">
      <Card className="p-5 text-sm text-muted-foreground">
        Upload <b className="text-foreground">Excel, CSV or PDF</b> files from your billing or stock software. PDFs must have a table and be text (not a photo or scan).
        More history means better predictions: 6 to 12 months of sales is ideal, minimum 8 weeks.
      </Card>
      <JobCard
        title="One file for everything"
        icon={<FileSpreadsheet className="h-4 w-4" />}
        endpoint={() => "/upload-combined"}
        accept=".csv,.xlsx,.xls,.pdf"
        button="Drop one file with sales, expenses and stock, or click to choose"
        hint="Add a record_type column (sales / expense / stock), or use one Excel sheet each named Sales, Expenses, Stock. We split it and run all analysis."
        template={{ href: "/api/template-combined", label: "Download sample combined file" }}
        onDone={done}
      />
      <JobCard
        title="Tally records"
        icon={<ReceiptText className="h-4 w-4" />}
        endpoint={() => "/import/tally"}
        accept=".xml"
        button="Drop your Tally XML export here, or click to choose"
        hint="Gateway of Tally > Display > Day Book > Export > XML (with inventory details). Sales, purchases, payments and stock items are read."
        onDone={done}
      />
      <JobCard
        title="Flipkart, Amazon or Shopify"
        icon={<PlugZap className="h-4 w-4" />}
        endpoint={(src) => `/import/${src}`}
        accept=".csv,.tsv,.txt,.xlsx,.xls"
        button="Choose export file"
        hint="Flipkart: Orders report. Amazon: All Orders or Tax (MTR) report. Shopify: Orders or Products export."
        sources={SOURCES}
        onDone={done}
      />
      <div className="grid gap-4 lg:grid-cols-3">
        <UploadCard kind="sales" title="Sales / invoices" hint="Needs: date, product name or code, quantity, selling price. Buying price is optional." ok={!!st.sales} onDone={done} />
        <UploadCard kind="inventory" title="Stock in hand" hint="Needs: product name or code, current stock. Supplier delivery days is optional." ok={!!st.inventory} onDone={done} />
        <UploadCard kind="expenses" title="Expenses" hint="Needs: date and amount. Type (rent, salary...) is optional." ok={!!st.expenses} onDone={done} />
        <UploadCard kind="products" title="Product details (optional)" hint="Needs: product code. Optional: name, GST %, minimum order, pack size, supplier, supplier WhatsApp number." ok={!!st.products} onDone={done} />
        <UploadCard kind="stock_history" title="Daily stock history (optional)" hint="Needs: date, product, closing stock. Days with zero stock are not counted as low demand." ok={!!st.stock_history} onDone={done} />
      </div>
      <Card className="flex items-center justify-between p-5">
        <div>
          <div className="font-medium">Try with demo data</div>
          <div className="text-sm text-muted-foreground">Replaces your data with a sample shop (2 years of sales). Use it to see how everything works.</div>
        </div>
        <Button
          variant="outline"
          loading={busy}
          onClick={async () => {
            setBusy(true);
            try { await post("/demo"); toast.success("Demo data loaded"); done(); }
            catch (e: any) { toast.error(e.message); }
            finally { setBusy(false); }
          }}
        >
          Load demo data
        </Button>
      </Card>
    </div>
  );
}