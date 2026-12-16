// One place for all owner-friendly wording. Change text here, not in pages.

export const STATUS_LABEL: Record<string, string> = {
  critical: "Urgent",
  reorder: "Order soon",
  overstock: "Too much stock",
  ok: "Healthy",
};

export const STATUS_HELP: Record<string, string> = {
  critical: "Will run out before the next delivery arrives",
  reorder: "Stock is getting low, place an order this week",
  overstock: "More than 3 months of stock, money is stuck",
  ok: "Stock is fine for now",
};

export const CONFIDENCE_LABEL: Record<string, string> = {
  high: "High",
  medium: "Medium",
  low: "Low",
};

