"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { Button, Card } from "@/components/ui";
import { ParamsPanel } from "@/components/params-panel";
import { useDash } from "@/components/dashboard-provider";
import { api, post } from "@/lib/api";
import { toast } from "sonner";
import { getLang, setLang, type Lang } from "@/lib/lang";

type Cat = { catalog: { key: string; label: string; kind: string }[]; selected: string[] };

function Festivals() {
  const { refresh } = useDash();
  const [c, setC] = useState<Cat | null>(null);
  useEffect(() => { api<Cat>("/festivals").then(setC).catch(() => {}); }, []);
  if (!c) return null;
  async function toggle(key: string) {
    const next = c!.selected.includes(key) ? c!.selected.filter((k) => k !== key) : [...c!.selected, key];
    try {
      const r = await api<{ selected: string[] }>("/festivals", { method: "PUT", body: JSON.stringify({ selected: next }) });
      setC({ ...c!, selected: r.selected });
      refresh();
    } catch (e: any) { toast.error(e.message); }
  }
  return (
    <Card className="space-y-3 p-5">
      <div className="font-medium">Festivals that matter to your shop</div>
      <p className="text-xs text-muted-foreground">We learn how much each one moves your sales from your own history (needs about a year of sales). Switch off the ones that do not matter to you.</p>
      <div className="grid gap-2 sm:grid-cols-2">
        {c.catalog.map((f) => (
          <label key={f.key} className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={c.selected.includes(f.key)} onChange={() => toggle(f.key)} />
            {f.label}{f.kind === "season" && <span className="text-xs text-muted-foreground">(approx. dates)</span>}
          </label>
        ))}
      </div>
    </Card>
  );
}

export default function Settings() {
  const router = useRouter();
  const { theme, setTheme } = useTheme();
  const { email, isGuest } = useDash();
  const [lang, setL] = useState<Lang>("en");
  useEffect(() => setL(getLang()), []);
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card className="space-y-4 p-5">
        <div className="font-medium">Account</div>
        <div className="text-sm text-muted-foreground">{isGuest ? "Demo guest (data deleted after 24h)" : email}</div>
        <div className="flex gap-2">
          {["light", "dark", "system"].map((t) => (
            <Button key={t} size="sm" variant={theme === t ? "default" : "outline"} onClick={() => setTheme(t)} className="capitalize">{t}</Button>
          ))}
        </div>
        <div className="space-y-1 text-sm">
          <div className="text-muted-foreground">Language for WhatsApp messages</div>
          <div className="flex gap-2">
            {([["en", "English"], ["hi", "हिन्दी"]] as const).map(([k, label]) => (
              <Button key={k} size="sm" variant={lang === k ? "default" : "outline"} onClick={() => { setLang(k); setL(k); }}>{label}</Button>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap gap-3 text-sm">
          <a className="text-primary hover:underline" href="/api/account/export">Download all my data</a>
        </div>
        <Button variant="danger" onClick={async () => { await post("/logout").catch(() => {}); router.replace("/login"); }}>Log out</Button>
      </Card>
      <Card className="space-y-4 p-5">
        <div className="font-medium">Planning settings</div>
        <ParamsPanel />
      </Card>
      <Festivals />
    </div>
  );
}