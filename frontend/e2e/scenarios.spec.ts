import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { FIX, attemptUrl, decide, openEvidence, playAll, saved, start, submit } from "./helpers";

test("partial outcome scores 53 with feedback; independent session; incomplete submit needs confirmation (24)", async ({ page, browser }) => {
  const id = await start(page);
  await playAll(page, id, FIX.partial!);
  await submit(page, id);
  await expect(page.getByTestId("total")).toHaveText("53");
  await expect(page.getByRole("heading", { name: "Gaps" })).toBeVisible();
  await expect(page.getByText("Partial credit").first()).toBeVisible();

  const ctx = await browser.newContext(); // independent cookie jar = independent session
  const p2 = await ctx.newPage();
  const id2 = await start(p2);
  expect(id2).not.toBe(id);
  expect((await p2.request.get(`/api/attempts/${id}`)).status()).toBe(404); // another candidate's attempt is invisible
  await openEvidence(p2, id2, ["EV-001", "EV-003", "EV-002", "EV-004"]);
  await decide(p2, id2, "F1", FIX.excellent!.decisions.F1!);
  await decide(p2, id2, "F2", FIX.excellent!.decisions.F2!);
  await p2.goto(attemptUrl(id2, "review"));
  await expect(p2.getByRole("button", { name: /Submit with \d+ unanswered/ })).toBeVisible();
  await p2.getByRole("button", { name: /Submit with/ }).click();
  await expect(p2.getByText("Unanswered items score zero:")).toBeVisible();
  await p2.getByRole("button", { name: "Submit now" }).click();
  await p2.waitForURL(/summary/);
  await expect(p2.getByTestId("total")).toHaveText("24");
  await ctx.close();
});

test("failed autosave keeps the draft, blocks submit, and Save now succeeds after recovery", async ({ page }) => {
  const id = await start(page);
  await openEvidence(page, id, ["EV-001"]);
  const box = page.getByRole("textbox", { name: /Investigation notes for EV-001/ });
  await page.route("**/api/attempts/*/notes/*", (r) => r.abort("connectionrefused"));
  await box.fill("kept through a failure");
  await expect(page.locator("main").getByText(/Not saved: the server could not be reached/)).toBeVisible();
  await expect(box).toHaveValue("kept through a failure");
  await page.getByRole("navigation", { name: "Workspaces" }).getByRole("link", { name: /Review/ }).click();
  await expect(page.getByRole("heading", { name: "Work that is not confirmed saved" })).toBeVisible();
  await expect(page.getByRole("button", { name: /^Submit/ })).toBeDisabled();
  await page.unroute("**/api/attempts/*/notes/*");
  await page.getByRole("button", { name: "Save now" }).click();
  await expect(page.getByRole("heading", { name: "Work that is not confirmed saved" })).toBeHidden();
  expect((await (await page.request.get(`/api/attempts/${id}`)).json()).notes["EV-001"].text).toBe("kept through a failure");
});

test("revision conflict: server version is never overwritten silently", async ({ page }) => {
  const id = await start(page);
  await openEvidence(page, id, ["EV-001"]);
  const box = page.getByRole("textbox", { name: /Investigation notes for EV-001/ });
  await box.fill("first version");
  await saved(page);
  const other = await page.request.put(`/api/attempts/${id}/notes/EV-001`, { data: { text: "written elsewhere", base_revision: 1 } });
  expect(other.status()).toBe(200);
  await box.fill("my competing edit");
  await expect(page.getByRole("alert").filter({ hasText: "changed in another tab" })).toBeVisible();
  await page.getByRole("button", { name: "Use server version" }).click();
  await expect(box).toHaveValue("written elsewhere");
  await box.fill("mine on top");
  await saved(page);
  expect((await (await page.request.get(`/api/attempts/${id}`)).json()).notes["EV-001"].text).toBe("mine on top");
});

test("expired session and unreachable backend show honest states", async ({ page, context }) => {
  const id = await start(page);
  await context.clearCookies();
  await page.goto(attemptUrl(id, "vault"));
  await expect(page.getByRole("heading", { name: "Session not found" })).toBeVisible();
  await page.route("**/api/**", (r) => r.abort("connectionrefused"));
  await page.goto(attemptUrl(id, "vault"));
  await expect(page.getByRole("heading", { name: "Cannot reach the assessment service" })).toBeVisible();
});

test("keyboard-only: focus a radio, press Space, saved; focus ring is visible", async ({ page }) => {
  const id = await start(page);
  await page.goto(attemptUrl(id, "triage?f=F3"));
  await expect(page.getByRole("heading", { name: /Bulk Tier-R reads/ })).toBeVisible();
  await page.getByRole("radio", { name: "Benign" }).focus();
  const ring = await page.getByRole("radio", { name: "Benign" }).evaluate((e) => getComputedStyle(e.nextElementSibling!).outlineWidth);
  expect(parseFloat(ring)).toBeGreaterThanOrEqual(2);
  await page.keyboard.press("Space");
  await saved(page);
  await expect(page.getByRole("radio", { name: "Benign" })).toBeChecked();
});

test("reduced motion removes transition durations", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const d = await page.evaluate(() => getComputedStyle(document.querySelector("a[href='#main']")!).transitionDuration);
  expect(parseFloat(d)).toBeLessThan(0.01);
});

for (const w of [1280, 1024, 768, 390]) {
  test(`responsive ${w}: workspaces usable, no horizontal overflow, axe clean`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: w < 500 ? 844 : 800 });
    const id = await start(page);
    await openEvidence(page, id, ["EV-001", "EV-003"]);
    const targets: [string, string][] = [["vault", "vault?e=EV-003"], ["triage", "triage?f=CASE"], ["inbox", "inbox?m=M2"], ["review", "review"]];
    for (const [name, url] of targets) {
      await page.goto(attemptUrl(id, url));
      await page.locator("main h1:visible, main h2:visible").first().waitFor();
      await page.waitForTimeout(500);
      const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(over, `${name} overflows at ${w}`).toBeLessThanOrEqual(0);
      await page.screenshot({ path: `shots/${w}-${name}.png` });
      const res = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
      expect(res.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" ")}`), `${name}@${w}`).toEqual([]);
    }
    await page.goto("/");
    await page.waitForSelector("h1");
    await page.waitForTimeout(500);
    const res = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(res.violations.map((v) => v.id)).toEqual([]);
    await page.screenshot({ path: `shots/${w}-briefing.png`, fullPage: true });
  });
}
