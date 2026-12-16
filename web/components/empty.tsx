"use client";
import Link from "next/link";
import { useState } from "react";
import { Database, FileUp, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Button, Card, btn } from "@/components/ui";
import { post } from "@/lib/api";
import { useDash } from "@/components/dashboard-provider";

export function Empty() {
  const { refresh } = useDash();
  const [busy, setBusy] = useState(false);
  async function demo() {
    setBusy(true);
    try {
      await post("/demo");
      refresh();
    } catch (e: any) {
      toast.error(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card className="animate-fade-up relative mx-auto mt-10 flex max-w-lg flex-col items-center gap-4 overflow-hidden p-10 text-center">
      <div className="pointer-events-none absolute -top-16 left-1/2 h-40 w-72 -translate-x-1/2 rounded-full bg-primary/15 blur-3xl" />
      <div className="relative animate-float rounded-2xl bg-primary/10 p-4 text-primary"><Database className="h-8 w-8" /></div>
      <h2 className="relative text-xl font-semibold">No data yet</h2>
      <p className="relative text-sm text-muted-foreground">Upload your sales file (Excel, CSV or PDF), or try the demo data to see how Cash2Cart works.</p>
      <div className="relative flex flex-wrap justify-center gap-2">
        <Button onClick={demo} loading={busy}><Sparkles className="h-4 w-4" /> Load demo data</Button>
        <Link href="/dashboard/data" className={btn("outline")}><FileUp className="h-4 w-4" /> Upload my data</Link>
      </div>
    </Card>
  );
}