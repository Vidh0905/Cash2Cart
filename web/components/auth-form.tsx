"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, Boxes, Check, Eye, EyeOff, Lock, Mail, PackageCheck, TrendingUp, Wallet } from "lucide-react";
import { Button, Input } from "@/components/ui";
import { LandingImage } from "@/components/landing-image";
import { ThemeToggle } from "@/components/theme-toggle";
import { post } from "@/lib/api";
import { cn } from "@/lib/utils";

const POINTS = ["Forecast sales for the next 30, 60 and 90 days", "Know what to order before stock runs out", "See how many days your cash will last"];

export function AuthShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_1.05fr]">
      {/* FORM SIDE */}
      <div className="relative flex flex-col px-6 py-6 sm:px-12 lg:px-16">
        <div className="flex items-center justify-between">
          <Link href="/" className="group inline-flex items-center gap-2 text-sm text-muted-foreground transition hover:text-foreground">
            <ArrowLeft className="h-4 w-4 transition group-hover:-translate-x-0.5" /> Back to home
          </Link>
          <ThemeToggle />
        </div>

        <div className="flex flex-1 items-center">
          <div className="mx-auto w-full max-w-sm animate-fade-up py-10">
            <Link href="/" className="mb-8 flex items-center gap-2 text-lg font-semibold tracking-tight">
              <span className="rounded-lg bg-primary p-1.5 text-primary-foreground shadow-glow"><Boxes className="h-4 w-4" /></span>
              Cash2Cart
            </Link>
            {children}
          </div>
        </div>

        <p className="text-center text-xs text-muted-foreground">Your data stays in your own account.</p>
      </div>

      {/* VISUAL SIDE */}
      <div className="relative hidden overflow-hidden bg-gradient-to-br from-emerald-600 to-emerald-950 text-white lg:block">
        <LandingImage src="/images/auth-side.jpg" alt="" sizes="50vw" quality={90} priority className="absolute inset-0 bg-none" />
        <div className="absolute inset-0 bg-gradient-to-t from-emerald-950/80 via-emerald-950/15 to-transparent" />
        <div className="absolute -right-24 -top-24 h-80 w-80 animate-float-slow rounded-full bg-white/10 blur-3xl" />
        <div className="absolute -bottom-24 -left-16 h-80 w-80 animate-float rounded-full bg-teal-300/10 blur-3xl" />

        <div className="relative flex h-full flex-col justify-end p-12 xl:justify-between xl:p-16">
          {/* floating cards: right edge only, keeps face clear. hidden below xl */}
          <div className="hidden space-y-3 xl:block">
            <div className="ml-auto w-52 animate-float rounded-2xl border border-white/20 bg-emerald-950/40 p-3.5 backdrop-blur-md">
              <div className="flex items-center gap-2 text-xs text-emerald-100/90"><Wallet className="h-3.5 w-3.5" /> Cash will last</div>
              <div className="mt-1 text-2xl font-semibold tracking-tight">41 days</div>
              <div className="mt-2.5 h-1.5 overflow-hidden rounded-full bg-white/15"><div className="h-full w-[68%] rounded-full bg-emerald-300" /></div>
            </div>
            <div className="ml-auto w-52 animate-float-slow rounded-2xl border border-white/20 bg-emerald-950/40 p-3.5 backdrop-blur-md">
              <div className="flex items-center gap-2 text-xs text-emerald-100/90"><TrendingUp className="h-3.5 w-3.5" /> Sales, next 30 days</div>
              <div className="mt-1 text-xl font-semibold tracking-tight">₹8.4L <span className="text-sm font-medium text-emerald-300">+12%</span></div>
            </div>
            <div className="ml-auto flex w-52 items-center gap-3 rounded-2xl border border-white/20 bg-emerald-950/40 p-3 text-sm backdrop-blur-md">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-amber-400/20 text-amber-300"><PackageCheck className="h-4 w-4" /></span>
              <div>
                <div className="font-medium leading-tight">Basmati Rice 5kg</div>
                <div className="text-xs text-emerald-100/80">Reorder in 3 days</div>
              </div>
            </div>
            <p className="pr-1 text-right text-[11px] text-emerald-100/70">Sample data</p>
          </div>

          <div>
            <h2 className="max-w-md text-3xl font-semibold leading-tight tracking-tight xl:text-4xl">Order smarter. Keep your cash safe.</h2>
            <ul className="mt-6 space-y-3 text-emerald-50/90">
              {POINTS.map((p) => (
                <li key={p} className="flex items-start gap-3 text-sm">
                  <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-white/15"><Check className="h-3 w-3" /></span>
                  {p}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const strength = (p: string) =>
  [p.length >= 8, p.length >= 12, /[a-z]/.test(p) && /[A-Z]/.test(p), /\d/.test(p), /[^A-Za-z0-9]/.test(p)].filter(Boolean).length;
const LABELS = ["", "Very weak", "Weak", "Okay", "Good", "Strong"];

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [pw, setPw] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [touched, setTouched] = useState(false);
  const [err, setErr] = useState("");

  const emailErr = touched && !EMAIL_RE.test(email) ? "Enter a valid email" : "";
  const minLen = mode === "login" ? 1 : 12;
  const pwOk = mode === "login" || (pw.length >= 12 && /[a-z]/.test(pw) && /[A-Z]/.test(pw) && /\d/.test(pw) && /[^a-zA-Z0-9]/.test(pw));
  const pwErr = touched && !pwOk ? (pw.length < minLen ? "At least 12 characters" : "Use upper, lower, number and symbol") : "";
  const score = strength(pw);
  const login = mode === "login";

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setTouched(true);
    setErr("");
    if (!EMAIL_RE.test(email) || !pwOk || !pw) return;
    setBusy(true);
    try {
      await post(login ? "/login" : "/signup", { email, password: pw });
      router.push("/dashboard");
      router.refresh();
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function demo() {
    setDemoBusy(true);
    setErr("");
    try {
      await post("/guest");
      router.push("/dashboard");
      router.refresh();
    } catch (e: any) {
      setErr(e.message);
      setDemoBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-5" noValidate>
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">{login ? "Welcome back" : "Create your account"}</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          {login ? "Log in to see today's orders, sales forecast and cash position." : "Takes a minute. Or skip it and look around with demo data first."}
        </p>
      </div>

      <div className="space-y-1.5">
        <label htmlFor="email" className="text-sm font-medium">Email</label>
        <div className="relative">
          <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input id="email" type="email" autoComplete="email" placeholder="you@yourshop.com" value={email} onChange={(e) => setEmail(e.target.value)} className={cn("pl-10", emailErr && "border-red-500")} />
        </div>
        {emailErr && <p className="text-xs text-red-600">{emailErr}</p>}
      </div>

      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <label htmlFor="password" className="text-sm font-medium">Password</label>
          {login && <Link href="/forgot" className="text-xs font-medium text-primary hover:underline">Forgot password?</Link>}
        </div>
        <div className="relative">
          <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input id="password" type={show ? "text" : "password"} autoComplete={login ? "current-password" : "new-password"} placeholder={login ? "Your password" : "At least 12 characters, mixed"} value={pw} onChange={(e) => setPw(e.target.value)} className={cn("px-10", pwErr && "border-red-500")} />
          <button type="button" aria-label={show ? "Hide password" : "Show password"} onClick={() => setShow(!show)} className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground transition hover:text-foreground">
            {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          </button>
        </div>
        {pwErr && <p className="text-xs text-red-600">{pwErr}</p>}
        {!login && pw && (
          <div className="pt-1">
            <div className="flex gap-1">
              {[1, 2, 3, 4, 5].map((i) => (
                <span key={i} className={cn("h-1 flex-1 rounded-full bg-muted transition-colors duration-300", i <= score && (score <= 2 ? "bg-red-500" : score <= 3 ? "bg-amber-500" : "bg-emerald-500"))} />
              ))}
            </div>
            <p className="mt-1 text-xs text-muted-foreground">{LABELS[score]}</p>
          </div>
        )}
      </div>

      {err && <p className="animate-fade-up rounded-xl bg-red-500/10 px-3 py-2 text-sm text-red-600">{err}</p>}

      <Button type="submit" size="lg" className="w-full" loading={busy}>{login ? "Log in" : "Create account"}</Button>

      <div className="flex items-center gap-3 text-xs text-muted-foreground">
        <span className="h-px flex-1 bg-border" /> or <span className="h-px flex-1 bg-border" />
      </div>

      <Button type="button" variant="outline" size="lg" className="w-full" loading={demoBusy} onClick={demo}>Try the live demo, no sign up</Button>

      <p className="text-center text-sm text-muted-foreground">
        {login ? "New to Cash2Cart? " : "Already have an account? "}
        <Link href={login ? "/signup" : "/login"} className="font-medium text-primary hover:underline">{login ? "Create an account" : "Log in"}</Link>
      </p>
    </form>
  );
}