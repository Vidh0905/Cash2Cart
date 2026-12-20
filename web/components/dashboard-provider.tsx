"use client";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError, qs } from "@/lib/api";
import type { Dashboard, Params } from "@/lib/types";

export const DEFAULTS: Params = {
  horizon: 90,
  opening_cash: 1000000,
  delay: 7,
  ordering_cost: 500,
  holding_rate: 0.2,
  service: 0.95,
  sales_mult: 1,
  supplier_delay: 0,
  supplier_terms: 0,
  gst_rate: 0,
  loan_emi: 0,
  promo_discount: 0,
  promo_start: 0,
  promo_days: 7,
  gst_inclusive: false,
};

type Ctx = {
  data: Dashboard | null;
  loading: boolean;
  error: string | null;
  needsData: boolean;
  email: string;
  isGuest: boolean;
  cashSet: boolean;
  params: Params;
  setParams: (p: Partial<Params>) => void;
  reset: () => void;
  refresh: () => void;
  version: number;
};

const C = createContext<Ctx>(null as any);
export const useDash = () => useContext(C);

// Same params par dobara request nahi jayegi (60 sec tak). refresh() par cache clear ho jata hai.
const CACHE_TTL = 60_000;
const CACHE_MAX = 12;
const cache = new Map<string, { data: Dashboard; at: number }>();
let cacheOwner = "";

export function DashboardProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [params, setP] = useState<Params>(DEFAULTS);
  const [hydrated, setHydrated] = useState(false);
  const [data, setData] = useState<Dashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [needsData, setNeeds] = useState(false);
  const [email, setEmail] = useState("");
  const [tick, setTick] = useState(0);
  const [cashSet, setCashSet] = useState(false);
  const seq = useRef(0);
  const firstFetch = useRef(true);
  const tickSeen = useRef(0);
  const ctrl = useRef<AbortController | null>(null);

  useEffect(() => {
    try {
      const s = localStorage.getItem("c2c_params");
      if (s) setP({ ...DEFAULTS, ...JSON.parse(s) });
      // the default Rs 10L is a placeholder: only trust cash the owner typed in themselves
      if (localStorage.getItem("c2c_cash_set") === "1") setCashSet(true);
    } catch {}
    setHydrated(true);
    api<{ email: string }>("/me")
      .then((r) => {
        // user badla ho to pichle user ka cache kabhi na dikhe
        if (cacheOwner !== r.email) {
          cache.clear();
          cacheOwner = r.email;
        }
        setEmail(r.email);
      })
      .catch(() => router.replace("/login"));
  }, [router]);

  const setParams = useCallback((p: Partial<Params>) => {
    if ("opening_cash" in p) {
      setCashSet(true);
      try {
        localStorage.setItem("c2c_cash_set", "1");
      } catch {}
    }
    setP((prev) => {
      const n = { ...prev, ...p };
      try {
        localStorage.setItem("c2c_params", JSON.stringify(n));
      } catch {}
      return n;
    });
  }, []);

  const reset = useCallback(() => {
    setP(DEFAULTS);
    setCashSet(false);
    try {
      localStorage.removeItem("c2c_params");
      localStorage.removeItem("c2c_cash_set");
    } catch {}
  }, []);

  useEffect(() => {
    if (!hydrated) return; // saved params aane ke baad hi pehli request
    const id = ++seq.current;
    ctrl.current?.abort();

    if (tickSeen.current !== tick) {
      tickSeen.current = tick;
      cache.clear(); // data change hua (upload / add / edit / delete)
    }

    const key = qs(params);
    const hit = cacheOwner ? cache.get(key) : undefined;
    if (hit && Date.now() - hit.at < CACHE_TTL) {
      setData(hit.data);
      setError(null);
      setNeeds(false);
      setLoading(false);
      return;
    }

    setLoading(true);
    const ac = new AbortController();
    ctrl.current = ac;
    // pehli baar turant, sliders hilane par 250ms debounce
    const wait = firstFetch.current ? 0 : 250;
    firstFetch.current = false;

    const t = setTimeout(async () => {
      try {
        const d = await api<Dashboard>(`/dashboard?${key}`, { signal: ac.signal });
        if (id !== seq.current) return;
        if (cacheOwner) {
          if (cache.size >= CACHE_MAX) cache.delete(cache.keys().next().value as string);
          cache.set(key, { data: d, at: Date.now() });
        }
        setData(d);
        setError(null);
        setNeeds(false);
      } catch (e: any) {
        if (e?.name === "AbortError" || id !== seq.current) return;
        if (e instanceof ApiError && e.status === 401) router.replace("/login");
        else if (e instanceof ApiError && e.status === 409) {
          setNeeds(true);
          setData(null);
        } else setError(e.message);
      } finally {
        if (id === seq.current) setLoading(false);
      }
    }, wait);

    return () => {
      clearTimeout(t);
      ac.abort();
    };
  }, [params, tick, hydrated, router]);

  const refresh = useCallback(() => setTick((t) => t + 1), []);

  return (
    <C.Provider
      value={{
        data, loading, error, needsData, email,
        isGuest: email.endsWith("@demo.local"),
        cashSet,
        params, setParams, reset, refresh, version: tick,
      }}
    >
      {children}
    </C.Provider>
  );
}