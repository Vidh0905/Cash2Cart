export type Params = {
  horizon: number;
  opening_cash: number;
  delay: number;
  ordering_cost: number;
  holding_rate: number;
  service: number;
  sales_mult: number;
  supplier_delay: number;
  supplier_terms: number;
  gst_rate: number;
  loan_emi: number;
  promo_discount: number;
  promo_start: number;
  promo_days: number;
  gst_inclusive: boolean;
};

export type Row = {
  sku: string;
  name?: string | null;
  category?: string | null;
  abc?: "A" | "B" | "C" | null;
  xyz?: "X" | "Y" | "Z" | null;
  order_adjusted?: boolean;
  dead_stock_action?: string | null;
  cash_freed?: number;
  status: "critical" | "reorder" | "overstock" | "ok";
  stock: number;
  daily_demand: number;
  lead_time_days: number;
  safety_stock: number;
  reorder_point: number;
  eoq: number;
  days_cover: number;
  stockout_date: string | null;
  order_qty: number;
  order_cost: number;
};

export type Dashboard = {
  meta: { last_data: string; skus: number; history_days: number };
  summary: Record<string, { revenue: number; profit: number; end_balance: number }>;
  alerts: string[];
  runway_days: number | null;
  actions: { level: "danger" | "warn" | "info"; text: string }[];
  po: { count: number; total: number };
  expense_per_day: number;
  sales: {
    hist_dates: string[];
    hist_revenue: number[];
    dates: string[];
    revenue: number[];
    revenue_low: number[];
    revenue_high: number[];
  };
  cashflow: { dates: string[]; balance: number[]; balance_low: number[]; balance_high: number[] };
  inventory: Row[];
  inventory_counts: Record<string, number>;
  warnings?: string[];
  inventory_missing?: boolean;
  censored_days?: number;
  promo?: { discount_pct: number; start_day: number; days: number; elasticity: number; learned_from_history: boolean; uplift_pct: number } | null;
  festivals_upcoming?: { key: string; label: string; from: string; to: string; lift_pct: number }[];
};

export type WaOrder = { supplier: string | null; items: number; total_cost: number; text: string; link: string };

export type Insights = {
  history_days: number;
  story: string[];
  notes: string[];
  best_sellers: { sku: string; name?: string | null; revenue: number; share_pct: number; margin_pct: number }[];
  low_margin: { sku: string; name?: string | null; margin_pct: number; revenue: number }[];
  growing: { sku: string; name?: string | null; change_pct: number }[];
  falling: { sku: string; name?: string | null; change_pct: number }[];
  slow_stock: { total: number; count: number; items: { sku: string; name?: string | null; stock: number; days_cover: number; money_stuck: number }[] };
  weekdays: { day: string; revenue: number; vs_avg_pct: number }[];
  monthly: { month: string; revenue: number; profit: number }[];
  expenses: { category: string; amount: number; share_pct: number }[];
  hard_to_predict: { sku: string; name?: string | null; reason: string }[];
};