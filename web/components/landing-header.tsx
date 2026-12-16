"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Boxes, Menu, X } from "lucide-react";
import { btn } from "@/lib/btn";
import { cn } from "@/lib/utils";
import { ThemeToggle } from "@/components/theme-toggle";

const LINKS = [
  { href: "#features", label: "Features" },
  { href: "#how", label: "How it works" },
  { href: "#faq", label: "FAQ" },
];

export function LandingHeader() {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);

  return (
    <header className={cn("sticky top-0 z-40 transition-all", scrolled || open ? "border-b bg-background/80 backdrop-blur-xl" : "border-b border-transparent")}>
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-6">
        <Link href="/" className="flex items-center gap-2 text-lg font-semibold tracking-tight">
          <span className="rounded-lg bg-primary p-1.5 text-primary-foreground shadow-glow">
            <Boxes className="h-4 w-4" />
          </span>
          Cash2Cart
        </Link>

        <nav className="hidden items-center gap-7 text-sm font-medium text-muted-foreground md:flex">
          {LINKS.map((l) => (
            <a key={l.href} href={l.href} className="transition hover:text-foreground">
              {l.label}
            </a>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Link href="/login" className={cn(btn("ghost"), "hidden sm:inline-flex")}>
            Log in
          </Link>
          <Link href="/signup" className={cn(btn("default"), "hidden sm:inline-flex")}>
            Get started
          </Link>
          <button type="button" aria-label="Menu" onClick={() => setOpen(!open)} className="grid h-9 w-9 place-items-center rounded-xl border bg-card md:hidden">
            {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {open && (
        <div className="animate-fade-up border-t bg-background px-5 pb-5 pt-3 md:hidden">
          <div className="flex flex-col gap-1 text-sm font-medium">
            {LINKS.map((l) => (
              <a key={l.href} href={l.href} onClick={() => setOpen(false)} className="rounded-xl px-3 py-2.5 hover:bg-muted">
                {l.label}
              </a>
            ))}
          </div>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <Link href="/login" className={btn("outline")}>Log in</Link>
            <Link href="/signup" className={btn("default")}>Get started</Link>
          </div>
        </div>
      )}
    </header>
  );
}