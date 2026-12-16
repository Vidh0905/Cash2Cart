import { cn } from "@/lib/utils";

type V = "default" | "outline" | "ghost" | "danger";
type S = "sm" | "md" | "lg";

export const btn = (variant: V = "default", size: S = "md", extra?: string) =>
  cn(
    "inline-flex items-center justify-center gap-2 rounded-xl font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50",
    variant === "default" && "bg-primary text-primary-foreground shadow-sm hover:opacity-90",
    variant === "outline" && "border bg-card hover:bg-muted",
    variant === "ghost" && "hover:bg-muted",
    variant === "danger" && "bg-red-600 text-white hover:bg-red-700",
    size === "sm" && "h-8 px-3 text-xs",
    size === "md" && "h-10 px-4 text-sm",
    size === "lg" && "h-12 px-6 text-base",
    extra,
  );