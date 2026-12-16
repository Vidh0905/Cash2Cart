"use client";
import Link from "next/link";
import { useState } from "react";
import { AuthShell } from "@/components/auth-form";
import { Button, Input } from "@/components/ui";
import { post } from "@/lib/api";

export default function Page() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [err, setErr] = useState("");
  return (
    <AuthShell>
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setErr("");
          try { await post("/forgot", { email }); setSent(true); }
          catch (e: any) { setErr(e.message); }
          finally { setBusy(false); }
        }}
      >
        <h1 className="text-2xl font-semibold tracking-tight">Reset password</h1>
        {sent ? (
          <p className="text-sm text-muted-foreground">If that email exists, a reset link is on its way. Valid 30 minutes.</p>
        ) : (
          <>
            <Input type="email" placeholder="you@company.com" value={email} onChange={(e) => setEmail(e.target.value)} required />
            {err && <p className="text-sm text-red-600">{err}</p>}
            <Button type="submit" className="w-full" loading={busy}>Send reset link</Button>
          </>
        )}
        <Link href="/login" className="block text-center text-sm text-primary hover:underline">Back to log in</Link>
      </form>
    </AuthShell>
  );
}