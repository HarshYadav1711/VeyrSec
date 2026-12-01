import { expect, test } from "@playwright/test";
import { attemptUrl, openEvidence, start } from "./helpers";

// Lab measurement (local, production build, one Chrome, no throttling): NOT field Core Web Vitals. Budgets are loose guards.
async function measure(page: import("@playwright/test").Page, url: string) {
  await page.addInitScript(() => {
    const w = window as unknown as { __m: { lcp: number; cls: number } };
    w.__m = { lcp: 0, cls: 0 };
    new PerformanceObserver((l) => { for (const e of l.getEntries()) w.__m.lcp = e.startTime; }).observe({ type: "largest-contentful-paint", buffered: true });
    new PerformanceObserver((l) => { for (const e of l.getEntries() as unknown as { value: number; hadRecentInput: boolean }[]) if (!e.hadRecentInput) w.__m.cls += e.value; }).observe({ type: "layout-shift", buffered: true });
  });
  let js = 0, css = 0, font = 0, reqs = 0;
  page.on("response", async (r) => {
    const len = Number((await r.allHeaders())["content-length"] ?? 0) || (await r.body().catch(() => Buffer.alloc(0))).length;
    reqs++; const t = r.request().resourceType();
    if (t === "script") js += len; else if (t === "stylesheet") css += len; else if (t === "font") font += len;
  });
  await page.goto(url, { waitUntil: "networkidle" });
  await page.waitForTimeout(800);
  const m = await page.evaluate(() => (window as unknown as { __m: { lcp: number; cls: number } }).__m);
  const nav = await page.evaluate(() => { const n = performance.getEntriesByType("navigation")[0] as PerformanceNavigationTiming; return { ttfb: n.responseStart, dcl: n.domContentLoadedEventEnd }; });
  return { url, js_kb: +(js / 1024).toFixed(0), css_kb: +(css / 1024).toFixed(0), font_kb: +(font / 1024).toFixed(0), requests: reqs, lcp_ms: Math.round(m.lcp), cls: +m.cls.toFixed(3), ttfb_ms: Math.round(nav.ttfb), dcl_ms: Math.round(nav.dcl) };
}

test("lab performance of the production build", async ({ page, browser }) => {
  const out = [await measure(page, "/")];
  const id = await start(page);
  await openEvidence(page, id, ["EV-003"]);
  const ctx = await browser.newContext({ storageState: await page.context().storageState() });
  for (const t of ["vault?e=EV-003", "triage?f=F1", "inbox?m=M2"]) out.push(await measure(await ctx.newPage(), attemptUrl(id, t)));
  console.log("PERF " + JSON.stringify(out));
  for (const r of out) { expect(r.cls, r.url).toBeLessThan(0.1); expect(r.js_kb, r.url).toBeLessThan(600); } // decoded bytes of all chunks loaded
  // autosave frequency: 40 keystrokes typed in 2 s must collapse into very few PUTs
  const puts: string[] = [];
  page.on("request", (q) => { if (q.method() === "PUT") puts.push(q.url()); });
  await page.goto(attemptUrl(id, "vault?e=EV-003"));
  const box = page.getByRole("textbox", { name: /Investigation notes for EV-003/ });
  await box.click();
  await box.pressSequentially("typing a long note into the evidence notes field", { delay: 40 });
  await page.waitForTimeout(1500);
  console.log("PUTS for 48 keystrokes: " + puts.length);
  expect(puts.length).toBeLessThanOrEqual(3);
});
