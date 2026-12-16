"use client";
import { useEffect, useState } from "react";
import { Button, Card } from "@/components/ui";

const STEPS = [
  "Overview: how long your cash lasts, expected sales, and what to do today.",
  "Insights: best sellers, slow products, and where your money is stuck.",
  "Stock: see what to order, how much, and when. Download the order list.",
  "Cash flow: move the sliders and watch your cash change live.",
];

export function Tour() {
  const [i, setI] = useState(-1);
  useEffect(() => {
    try {
      if (!localStorage.getItem("c2c_tour")) setI(0);
    } catch {}
  }, []);
  if (i < 0) return null;
  const done = () => {
    try {
      localStorage.setItem("c2c_tour", "1");
    } catch {}
    setI(-1);
  };
  return (
    <Card className="fixed bottom-4 left-4 right-4 z-40 p-4 shadow-xl sm:left-auto sm:w-80">
      <div className="text-xs text-muted-foreground">Quick tour {i + 1}/{STEPS.length}</div>
      <p className="mt-1 text-sm">{STEPS[i]}</p>
      <div className="mt-3 flex justify-end gap-2">
        <Button size="sm" variant="ghost" onClick={done}>Skip</Button>
        <Button size="sm" onClick={() => (i + 1 < STEPS.length ? setI(i + 1) : done())}>
          {i + 1 < STEPS.length ? "Next" : "Done"}
        </Button>
      </div>
    </Card>
  );
}