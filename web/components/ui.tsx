"use client";
import * as React from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";
import { btn } from "@/lib/btn";

export { btn };
type V = "default" | "outline" | "ghost" | "danger";
type S = "sm" | "md" | "lg";

export function Spinner() {
  return <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />;
}

type BtnProps = React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: V; size?: S; loading?: boolean };
export const Button = React.forwardRef<HTMLButtonElement, BtnProps>(
  ({ className, variant, size, loading, children, disabled, ...p }, ref) => (
    <button ref={ref} disabled={disabled || loading} className={btn(variant, size, className)} {...p}>
      {loading && <Spinner />}
      {children}
    </button>
  ),
);
Button.displayName = "Button";

export const Card = ({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("rounded-2xl border bg-card text-card-foreground shadow-sm", className)} {...p} />
);

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...p }, ref) => (
    <input
      ref={ref}
      className={cn(
        "h-10 w-full rounded-xl border border-input bg-background px-3 text-sm outline-none transition focus:ring-2 focus:ring-ring",
        className,
      )}
      {...p}
    />
  ),
);
Input.displayName = "Input";

export const Skeleton = ({ className }: { className?: string }) => (
  <div className={cn("animate-pulse rounded-xl bg-muted", className)} />
);

const TONES: Record<string, string> = {
  critical: "bg-red-500/10 text-red-600 dark:text-red-400",
  reorder: "bg-amber-500/10 text-amber-700 dark:text-amber-400",
  overstock: "bg-blue-500/10 text-blue-600 dark:text-blue-400",
  ok: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
};
export const Badge = ({ tone = "ok", children }: { tone?: string; children: React.ReactNode }) => (
  <span className={cn("inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium capitalize", TONES[tone])}>
    {children}
  </span>
);

export function Slider({
  label,
  value,
  min,
  max,
  step,
  onValue,
}: {
  label: React.ReactNode;
  value: number;
  min: number;
  max: number;
  step: number;
  onValue: (v: number) => void;
}) {
  return (
    <label className="block space-y-2 text-sm">
      <span className="text-muted-foreground">{label}</span>
      <input
        type="range"
        className="w-full accent-[hsl(var(--primary))]"
        value={value}
        min={min}
        max={max}
        step={step}
        onChange={(e) => onValue(Number(e.target.value))}
      />
    </label>
  );
}

export function Drawer({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <aside className="absolute right-0 top-0 h-full w-full max-w-sm overflow-y-auto border-l bg-card p-6 shadow-xl">
        <div className="mb-6 flex items-center justify-between">
          <h3 className="font-semibold">{title}</h3>
          <button onClick={onClose} aria-label="Close" className="-mr-2 grid h-10 w-10 place-items-center rounded-xl hover:bg-muted">
            <X className="h-4 w-4" />
          </button>
        </div>
        {children}
      </aside>
    </div>
  );
}