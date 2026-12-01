import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { FIX, attemptUrl, playAll, start, submit } from "./helpers";

// Phase 04 visual/responsive sweep: a fully populated attempt (so tables, long text and all states are real), every
// screen at every width, then the same for the submitted summary. 640 = 1280 at 200% zoom, 320 = WCAG reflow width.
const WIDTHS = [1440, 1280, 1024, 768, 390, 375, 640, 320];
const SCREENS: [string, string][] = [["vault", "vault?e=EV-003"], ["triage", "triage?f=F1"], ["inbox", "inbox?m=M2"], ["review", "review"]];
const AXE = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function check(page: import("@playwright/test").Page, name: string, w: number) {
  await page.locator("main h1:visible, main h2:visible").first().waitFor();
  await page.waitForTimeout(400);
  const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(over, `${name} overflows at ${w}`).toBeLessThanOrEqual(0);
  await page.screenshot({ path: `shots/p4-${w}-${name}.png` });
  const res = await new AxeBuilder({ page }).withTags(AXE).analyze();
  expect(res.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target + " " + (n.any[0]?.message ?? "") + " " + n.html.slice(0, 120)).join(" | ")}`), `${name}@${w}`).toEqual([]);
}

test("every screen at every width, populated then submitted: no overflow, axe clean, screenshots", async ({ page }) => {
  test.setTimeout(240_000);
  const id = await start(page);
  await playAll(page, id, FIX.excellent!);
  for (const w of WIDTHS) {
    await page.setViewportSize({ width: w, height: w < 500 ? 844 : 900 });
    await page.goto("/");
    await page.waitForSelector("h1");
    await check(page, "briefing", w);
    for (const [name, url] of SCREENS) { await page.goto(attemptUrl(id, url)); await check(page, name, w); }
  }
  await page.setViewportSize({ width: 1280, height: 900 });
  await submit(page, id);
  await expect(page.getByTestId("total")).toHaveText("100");
  for (const w of WIDTHS) {
    await page.setViewportSize({ width: w, height: w < 500 ? 844 : 900 });
    await page.goto(attemptUrl(id, "summary"));
    await check(page, "summary", w);
    await page.screenshot({ path: `shots/p4-${w}-summary-full.png`, fullPage: true });
  }
});
