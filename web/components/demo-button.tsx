"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui";
import { post } from "@/lib/api";

export function DemoButton({ variant = "default", label = "Try live demo" }: { variant?: "default" | "outline"; label?: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  return (
    <Button
      size="lg"
      variant={variant}
      loading={busy}
      onClick={async () => {
        setBusy(true);
        try { await post("/guest"); router.push("/dashboard"); }
        catch (e: any) { toast.error(e.message); setBusy(false); }
      }}
    >
      {label}
    </Button>
  );
}