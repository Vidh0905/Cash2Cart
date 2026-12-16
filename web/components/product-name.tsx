import { cn } from "@/lib/utils";

// One place that decides how a product is shown: name first, code (SKU) small underneath.
// If the shop never gave a name, we fall back to the code alone.
export function ProductName({
  sku,
  name,
  category,
  className,
}: {
  sku: string;
  name?: string | null;
  category?: string | null;
  className?: string;
}) {
  if (!name) return <span className={cn("font-medium", className)}>{sku}</span>;
  return (
    <span className={cn("flex min-w-0 flex-col leading-tight", className)}>
      <span className="truncate font-medium">{name}</span>
      <span className="truncate text-xs text-muted-foreground">
        {sku}
        {category ? ` · ${category}` : ""}
      </span>
    </span>
  );
}