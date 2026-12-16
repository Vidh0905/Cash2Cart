"use client";
import { useEffect } from "react";

/**
 * Browser session ke shuru mein ek chhota session-cookie lagata hai.
 * Middleware isi cookie se pata karta hai ki user ne landing page dekha ya nahi.
 * Browser band karte hi ye cookie khatam, agli baar phir landing se shuru.
 */
export function EntryMark() {
  useEffect(() => {
    try {
      document.cookie = "c2c_entry=1; path=/; SameSite=Lax";
    } catch {}
  }, []);
  return null;
}