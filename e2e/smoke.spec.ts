import { expect, test } from "@playwright/test";

test("landing page loads", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Never run out of");
  await expect(page.getByRole("button", { name: "Try live demo" }).first()).toBeVisible();
});

test("demo guest reaches the dashboard with a to-do list", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Try live demo" }).first().click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByText("What to do today", { exact: true })).toBeVisible({ timeout: 45_000 });
  await expect(page.getByText("Cash will last", { exact: true })).toBeVisible();
  await expect(page.getByText("sample cash of Rs 10L")).toBeVisible();
});

test("cash flow page tells the demo user the cash is a sample", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Try live demo" }).first().click();
  await expect(page.getByText("What to do today", { exact: true })).toBeVisible({ timeout: 45_000 });
  await page.goto("/dashboard/cashflow");
  await expect(page.getByText("Demo uses sample cash of Rs 10,00,000")).toBeVisible({ timeout: 30_000 });
});

test("dashboard redirects visitors who are not logged in", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page).not.toHaveURL(/\/dashboard/);
});

test("login page has no broken forgot-password link", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByLabel("Email")).toBeVisible();
  await expect(page.getByText("Forgot password?")).toHaveCount(0);
});