import { cn } from "@/lib/utils";

/** Fades a block in on page load. `i` staggers siblings (70ms apart). */
export function Rise({ i = 0, className, children }: { i?: number; className?: string; children: React.ReactNode }) {
  return (
    <div className={cn("animate-fade-up", className)} style={{ animationDelay: `${i * 70}ms` }}>
      {children}
    </div>
  );
}