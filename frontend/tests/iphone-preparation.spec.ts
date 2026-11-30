import { expect, test } from "@playwright/test";

test("viewport, touch targets, rotation, scrolling and modal preparation", async ({ page }, info) => {
  await page.goto("/");
  await expect(page.getByTestId("vital-card")).toBeVisible();
  await expect(page.locator('meta[name="viewport"]')).toHaveAttribute("content", /viewport-fit=cover/);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.getByLabel("Дата профілю").evaluate(element => getComputedStyle(element).fontSize)).toBe("16px");
  const navigation = page.getByRole("navigation", { name: "Мобільна навігація" });
  await expect(navigation).toBeVisible();
  for (const [width, height] of [[390, 844], [844, 390], [430, 932], [375, 812]]) {
    await page.setViewportSize({ width, height });
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await expect.poll(async () => { const bounds = await navigation.boundingBox(); return bounds!.y + bounds!.height; }).toBeLessThanOrEqual(height + 1);
  }
  await page.getByLabel("Дата профілю").fill("2026-08-13");
  await expect(page.getByTestId("vital-card")).toBeVisible();
  await page.getByText("Про оцінку та дані", { exact: true }).scrollIntoViewIfNeeded();
  await expect(page.getByText("Про оцінку та дані", { exact: true })).toBeVisible();
  const settings = page.getByLabel("Налаштування", { exact: true });
  if (info.project.name === "iphone") await settings.tap(); else await settings.click();
  await expect(page.getByRole("dialog")).toBeVisible();
  expect(await page.locator("body").evaluate(element => getComputedStyle(element).overflow)).toBe("hidden");
  await page.getByRole("button", { name: "Закрити", exact: true }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("loading has no old scores and database files are not served", async ({ page }) => {
  let release!: () => void;
  const pause = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/api/v1/profiles/*/dashboard?*", async route => { await pause; await route.continue(); });
  await page.goto("/");
  await expect(page.locator("section[role=status]")).toBeVisible();
  await expect(page.getByTestId("vital-value")).toHaveCount(0);
  release();
  await expect(page.getByTestId("vital-card")).toBeVisible();
  for (const path of ["/analytics.sqlite", "/local-data/development/analytics.sqlite", "/.env", "/backend/.env"]) {
    const response = await page.request.get(path);
    expect(response.status()).toBe(404);
    expect((await response.body()).subarray(0, 16).toString()).not.toContain("SQLite format 3");
  }
});
