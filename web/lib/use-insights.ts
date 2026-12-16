"use client";
import { useEffect, useState } from "react";
import { api, qs } from "@/lib/api";
import { useDash } from "@/components/dashboard-provider";
import type { Insights } from "@/lib/types";

export function useInsights() {
  const { params, needsData, version } = useDash();
  const [ins, setIns] = useState<Insights | null>(null);
  const key = qs({ horizon: params.horizon, service: params.service, ordering_cost: params.ordering_cost, holding_rate: params.holding_rate });
  useEffect(() => {
    if (needsData) return;
    let live = true;
    api<Insights>(`/insights?${key}`).then((r) => live && setIns(r)).catch(() => {});
    return () => { live = false; };
  }, [key, needsData, version]);
  return ins;
}
