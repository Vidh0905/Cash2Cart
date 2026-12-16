import type { Config } from "tailwindcss";

const c = (v: string) => `hsl(var(--${v}))`;

const config: Config = {
  darkMode: ["class"],
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: c("background"),
        foreground: c("foreground"),
        card: c("card"),
        "card-foreground": c("card-foreground"),
        muted: c("muted"),
        "muted-foreground": c("muted-foreground"),
        border: c("border"),
        input: c("input"),
        primary: c("primary"),
        "primary-foreground": c("primary-foreground"),
        ring: c("ring"),
      },
      borderRadius: { xl: "0.875rem", "2xl": "1.125rem" },
      fontFamily: { sans: ["var(--font-inter)", "system-ui", "sans-serif"] },
      boxShadow: {
        soft: "0 1px 2px hsl(var(--foreground) / 0.04), 0 8px 24px -8px hsl(var(--foreground) / 0.10)",
        glow: "0 0 0 1px hsl(var(--primary) / 0.15), 0 20px 50px -20px hsl(var(--primary) / 0.45)",
      },
      keyframes: {
        "fade-up": { "0%": { opacity: "0", transform: "translateY(18px)" }, "100%": { opacity: "1", transform: "translateY(0)" } },
        float: { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-8px)" } },
        draw: { to: { strokeDashoffset: "0" } },
        marquee: { "0%": { transform: "translateX(0)" }, "100%": { transform: "translateX(-50%)" } },
        "pulse-ring": { "0%": { transform: "scale(0.8)", opacity: "0.6" }, "100%": { transform: "scale(2.2)", opacity: "0" } },
      },
      animation: {
        "fade-up": "fade-up 0.7s cubic-bezier(0.22,1,0.36,1) both",
        float: "float 6s ease-in-out infinite",
        "float-slow": "float 9s ease-in-out infinite",
        draw: "draw 2s ease-out 0.3s forwards",
        marquee: "marquee 32s linear infinite",
        "pulse-ring": "pulse-ring 2s ease-out infinite",
      },
    },
  },
  plugins: [],
};
export default config;