"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { toast } from "sonner";
import { AuthShell } from "@/components/auth-form";
import { Button, Input } from "@/components/ui";
import { post } from "@/lib/api";

function Form() {
  const router = useRouter();
  const token = useSearchParams().get("token") ?? "";
  const [pw, setPw] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  return (
    <form
      className="space-y-4"
      onSubmit={async (e) => {
        e.preventDefault();
        if (pw.length < 12) return setErr("At least 12 characters, with upper, lower, number and symbol");
        setBusy(true);
        setErr("");
        try { await post("/reset", { token, password: pw }); toast.success("Password updated"); router.push("/login"); }
        catch (e: any) { setErr(e.message); }
        finally { setBusy(false); }
      }}
    >
      <h1 className="text-2xl font-semibold tracking-tight">Choose new password</h1>
      <Input type="password" placeholder="New password" value={pw} onChange={(e) => setPw(e.target.value)} />
      {err && <p className="text-sm text-red-600">{err}</p>}
      <Button type="submit" className="w-full" loading={busy} disabled={!token}>Update password</Button>
      <Link href="/login" className="block text-center text-sm text-primary hover:underline">Back to log in</Link>
    </form>
  );
}

export default function Page() {
  return (
    <AuthShell>
      <Suspense>
        <Form />
      </Suspense>
    </AuthShell>
  );
}