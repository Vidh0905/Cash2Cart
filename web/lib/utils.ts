import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...i: ClassValue[]) => twMerge(clsx(i));

const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const inrC = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", notation: "compact", maximumFractionDigits: 1 });

export const fmtINR = (n: number) => inr.format(n ?? 0);
export const fmtCompact = (n: number) => inrC.format(n ?? 0);
export const fmtNum = (n: number, d = 1) => (n ?? 0).toLocaleString("en-IN", { maximumFractionDigits: d });
export const fmtPct = (n: number, d = 0) => `${(n * 100).toFixed(d)}%`;