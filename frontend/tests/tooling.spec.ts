import { expect, test } from "@playwright/test";
test("Next renders and Tailwind compiles in installed Edge", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("synthetic-label")).toBeVisible();
  const label = page.getByTestId("synthetic-label");
  expect(await label.evaluate(el => getComputedStyle(el).fontSize)).toBe("12px");
});
