"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Boxes, Lightbulb, LayoutDashboard, LineChart, LogOut, Package, Settings, Upload, Wallet } from "lucide-react";
import { post } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useDash } from "@/components/dashboard-provider";
import { ThemeToggle } from "@/components/theme-toggle";
import { Tour } from "@/components/tour";

const NAV = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/dashboard/forecast", label: "Sales forecast", icon: LineChart },
  { href: "/dashboard/insights", label: "Insights", icon: Lightbulb },
  { href: "/dashboard/inventory", label: "Stock & orders", icon: Boxes },
  { href: "/dashboard/items", label: "My items", icon: Package },
  { href: "/dashboard/cashflow", label: "Cash flow", icon: Wallet },
  { href: "/dashboard/data", label: "Upload data", icon: Upload },
  { href: "/dashboard/settings", label: "Settings", icon: Settings },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const { email, isGuest } = useDash();
  const cur = NAV.find((n) => n.href === path) ?? NAV[0];

  async function logout() {
    await post("/logout").catch(() => {});
    router.replace("/login");
  }

  const link = (n: (typeof NAV)[number], mobile = false) => (
    <Link
      key={n.href}
      href={n.href}
      className={cn(
        "flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium text-muted-foreground transition hover:bg-muted hover:text-foreground",
        n.href === path && "bg-muted text-foreground",
        mobile && "shrink-0",
      )}
    >
      <n.icon className="h-4 w-4" />
      {n.label}
    </Link>
  );

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r bg-card p-4 md:flex">
        <Link href="/" className="mb-6 flex items-center gap-2 px-2 text-lg font-semibold">
          <span className="rounded-lg bg-primary p-1.5 text-primary-foreground"><Boxes className="h-4 w-4" /></span>
          Cash2Cart
        </Link>
        <nav className="flex flex-col gap-1">{NAV.map((n) => link(n))}</nav>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b bg-background/80 px-4 py-3 backdrop-blur md:px-8">
          <div className="text-sm text-muted-foreground">
            Workspace / <span className="font-medium text-foreground">{cur.label}</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="hidden text-sm text-muted-foreground sm:block">{isGuest ? "Demo guest" : email}</span>
            <ThemeToggle />
            <button aria-label="Log out" onClick={logout} className="grid h-9 w-9 place-items-center rounded-xl hover:bg-muted">
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </header>
        <nav className="flex gap-1 overflow-x-auto border-b px-4 py-2 md:hidden">{NAV.map((n) => link(n, true))}</nav>
        <main className="mx-auto max-w-6xl space-y-6 p-4 md:p-8">{children}</main>
      </div>
      {isGuest && <Tour />}
    </div>
  );
}