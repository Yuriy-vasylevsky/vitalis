import { test, expect } from "@playwright/test";
test("hybrid animation, pause, reduced motion and responsive screenshots", async ({ page }, info) => {
  await page.goto("/");
  await page.getByLabel("Дата профілю").fill("2026-08-13");
  const sphere = page.getByTestId("energy-sphere");
  await expect(sphere).toHaveAttribute("data-appearance", /bright|moderate|low/);
  await page.setViewportSize({ width: 390, height: 500 });
  await page.locator(".signature-footer").scrollIntoViewIfNeeded();
  await expect(sphere).toHaveAttribute("data-paused", "true");
  await sphere.scrollIntoViewIfNeeded();
  await expect(sphere).toHaveAttribute("data-paused", "false");
  const before = await page.locator(".sphere-breath").evaluate(el => getComputedStyle(el).transform);
  await page.waitForTimeout(250);
  expect(await page.locator(".sphere-breath").evaluate(el => getComputedStyle(el).transform)).not.toBe(before);
  await page.emulateMedia({ reducedMotion: "reduce" });
  expect(await page.locator(".sphere-breath").evaluate(el => getComputedStyle(el).animationName)).toBe("none");
  for (const [width, height] of [[390,844],[375,932],[430,932],[1440,1000]]) {
    await page.setViewportSize({ width, height });
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await page.evaluate(() => (document.activeElement as HTMLElement)?.blur());
    await page.screenshot({ path: `../documentation/task0064-redesign/${info.project.name}-${width}.png`, fullPage: true });
    const navigation = await page.getByRole("navigation").boundingBox();
    const footer = await page.locator(".signature-footer").boundingBox();
    expect(footer!.y + footer!.height).toBeLessThan(await page.evaluate(() => document.documentElement.scrollHeight) - 80);
    expect(navigation!.y + navigation!.height).toBeLessThanOrEqual(height + 1);
  }
  await page.getByLabel("Дата профілю").fill("2026-07-01");
  await expect(sphere).toHaveAttribute("data-appearance", "neutral");
  expect(await page.locator(".halo-orbit").first().evaluate(el => getComputedStyle(el).animationName)).toBe("none");
  await expect(page.getByTestId("vital-value")).toHaveText("—");
  await page.screenshot({ path: `../documentation/task0064-redesign/${info.project.name}-unavailable.png`, fullPage: true });
});

test("isolated red palette visual fixture, never a fabricated dashboard score", async ({ page }, info) => {
  await page.goto("/");
  await expect(page.getByTestId("energy-sphere")).toBeVisible();
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.evaluate(() => {
    const sphere = document.querySelector<HTMLElement>(".energy-sphere")!.cloneNode(true) as HTMLElement;
    sphere.dataset.appearance = "low";
    sphere.style.setProperty("--light", "rgb(215,121,113)");
    sphere.style.setProperty("--light-rgb", "215,121,113");
    sphere.style.margin = "0"; sphere.style.transform = "none";
    const label = document.createElement("p"); label.textContent = "VISUAL TEST ONLY — NO HEALTH SCORE";
    label.style.cssText = "font:10px sans-serif;color:#89948c;text-align:center";
    const preview = document.createElement("div");
    preview.style.cssText = "position:fixed;inset:0;z-index:9999;background:#080b09;display:flex;align-items:center;justify-content:center;flex-direction:column";
    preview.append(sphere, label); document.body.append(preview);
  });
  await page.screenshot({ path: `../documentation/task0064-redesign/${info.project.name}-red-palette-fixture.png` });
});
