import { expect, test } from "@playwright/test";

test("reports live API and PostgreSQL readiness in Arabic", async ({ page }) => {
  await page.goto("/#/health");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByRole("status")).toContainText("بيئة التطوير جاهزة");

  const healthResponse = page.waitForResponse(
    (response) => response.url().endsWith("/api/v1/health"),
  );
  await page.getByRole("button", { name: "إعادة التحقق" }).click();
  const response = await healthResponse;
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual({ status: "ready", database: "up" });
  await expect(page.getByRole("status")).toContainText("بيئة التطوير جاهزة");
});
