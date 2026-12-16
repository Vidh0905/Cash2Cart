import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { Providers } from "@/components/providers";
import { EntryMark } from "@/components/entry-mark";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

export const metadata: Metadata = {
  title: "Cash2Cart - know when you run out of stock and cash",
  description: "See future sales, know what to order, and see how long your cash lasts. Upload your file, get answers in seconds.",
  openGraph: {
    title: "Cash2Cart",
    description: "Know when you will run out of stock, and out of cash.",
    type: "website",
  },
  twitter: { card: "summary" },
};

export const viewport: Viewport = {
  themeColor: "#0d1017",
  colorScheme: "dark light",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.variable} font-sans`}>
        <EntryMark />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}