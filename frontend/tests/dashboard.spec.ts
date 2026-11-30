import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
const profiles = JSON.parse(readFileSync("tests/fixtures/profiles.json", "utf8")) as { profiles: { id: string }[] };
const dates = JSON.parse(readFileSync("tests/fixtures/dates.json", "utf8")) as Record<string, string>;

test("actual API, profiles, dates, missing data and responsive dashboard", async ({ page }, info) => {
  const external: string[] = [];
  page.on("request", request => { if (!new URL(request.url()).hostname.match(/^(127\.0\.0\.1|localhost)$/)) external.push(request.url()); });
  await page.goto("/");
  await expect(page.getByTestId("vital-card")).toBeVisible();
  await expect(page.getByTestId("synthetic-label")).toBeVisible();
  await expect(page.getByLabel("Дата профілю")).toHaveValue("2026-09-28");
  for (const profile of profiles.profiles) {
    await page.getByLabel("Синтетичний профіль", { exact: true }).selectOption(profile.id);
    await expect(page.getByTestId("vital-card")).toBeVisible();
    await expect(page.getByLabel("Синтетичний профіль", { exact: true })).toHaveValue(profile.id);
  }
  await page.reload();
  await expect(page.getByLabel("Синтетичний профіль", { exact: true })).toHaveValue(profiles.profiles[2].id);
  await page.getByLabel("Синтетичний профіль", { exact: true }).selectOption(profiles.profiles[0].id);
  for (const day of [dates.available, dates.unavailable, dates.reduced, dates["missing-stages"], dates["missing-hrv"]]) {
    await page.getByLabel("Дата профілю").fill(day);
    await expect(page.getByTestId("vital-card")).toBeVisible();
    const response = await page.request.get(`/api/v1/profiles/${profiles.profiles[0].id}/dashboard?date=${day}`);
    expect(response.ok()).toBeTruthy();
    const data = await response.json();
    const vital = data.scores.records.find((record: { calculation_id: string }) => record.calculation_id === data.scores.selected.vital);
    await expect(page.getByTestId("vital-value")).toHaveText(vital?.status === "available" ? new Intl.NumberFormat("uk-UA", { maximumFractionDigits: 0 }).format(vital.value) : "—");
    if (day === dates.reduced) await expect(page.getByText("Скорочений набір:", { exact: false })).toBeVisible();
    await expect(page.getByTestId("energy-sphere")).toBeVisible();
  }
  await page.getByLabel("Дата профілю").fill(dates.available);
  await expect(page.getByTestId("vital-card")).toBeVisible();
  await page.getByRole("button", { name: "28 днів" }).click();
  await expect(page.getByTestId("vital-card")).toBeVisible();
  await expect(page.locator(".recharts-surface")).toHaveCount(1);
  await page.locator(".trend").last().locator("summary").click();
  await expect(page.locator(".trend").last().locator("table")).toContainText("2026-08-13");
  await page.locator(".trend").last().locator("summary").click();
  const point = page.locator(".trend").last().locator(".recharts-line-dot").last();
  await point.hover({ force: true });
  await expect(page.locator(".recharts-tooltip-wrapper").last()).toBeVisible();
  await page.getByTestId("recovery-card").locator(".recovery-details > summary").click();
  await page.getByTestId("recovery-card").locator(".component-row summary").first().click();
  await expect(page.getByTestId("recovery-card").locator(".component-explanation").first()).toBeVisible();
  await page.getByTestId("recovery-card").locator(".component-row summary").first().click();
  await page.getByTestId("recovery-card").locator(".recovery-details > summary").click();
  await page.getByLabel("Налаштування", { exact: true }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.evaluate(() => { (document.activeElement as HTMLElement)?.blur(); window.scrollTo({ top: 0, behavior: "instant" }); });
  await page.waitForTimeout(250);
  await page.screenshot({ path: `${process.env.VITALIS_SCREENSHOT_DIR ?? "../documentation/task0064-redesign"}/${info.project.name}.png`, fullPage: true });
  for (const width of [375, 430, 768]) {
    await page.setViewportSize({ width, height: 932 });
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  expect(external).toEqual([]);
});

test("network error and retry", async ({ page }) => {
  await page.route("**/api/v1/profiles", route => route.abort());
  await page.goto("/");
  await expect(page.locator("section[role=alert]")).toBeVisible();
  await page.unroute("**/api/v1/profiles");
  await page.getByRole("button", { name: "Спробувати ще раз" }).click();
  await expect(page.getByTestId("vital-card")).toBeVisible();
});
