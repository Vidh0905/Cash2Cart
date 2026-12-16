"use client";
import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  return (
    <button
      type="button"
      aria-label="Toggle dark and light mode"
      title="Toggle theme"
      onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
      className="group relative grid h-9 w-9 place-items-center rounded-xl border bg-card text-muted-foreground transition hover:text-foreground hover:shadow-soft active:scale-95"
    >
      <Sun className="h-4 w-4 transition-transform duration-500 group-hover:rotate-45 dark:hidden" />
      <Moon className="hidden h-4 w-4 transition-transform duration-500 group-hover:-rotate-12 dark:block" />
    </button>
  );
}