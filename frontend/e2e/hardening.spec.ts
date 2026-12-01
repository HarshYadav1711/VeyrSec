import { expect, test, type Dialog } from "@playwright/test";
import { attemptUrl, openEvidence, start } from "./helpers";

test("strict CSP: nonce on framework scripts, no violations or console errors on any page, security headers present", async ({ page }) => {
  const problems: string[] = []; // a first-time visitor's GET /attempts/current is a deliberate 401 (no session yet), so that line is not a defect
  page.on("console", (m) => { if (m.type() === "error" && !/status of 401/.test(m.text())) problems.push(`console: ${m.text()}`); });
  // Firefox/WebKit report "Error in input stream" when a hard navigation aborts an in-flight RSC/fetch body (requestfailed NS_BINDING_ABORTED), and Playwright WebKit rejects aborted `_rsc=` prefetches the same way; neither is an application error (all journeys pass).
  page.on("pageerror", (e) => { if (!/^Error in input stream$|_rsc=.*due to access control checks/.test(e.message)) problems.push(`pageerror: ${e.message}`); });
  await page.addInitScript(() => document.addEventListener("securitypolicyviolation", (e) => ((window as unknown as { __v: string[] }).__v ??= []).push(`${e.violatedDirective} ${e.blockedURI}`)));

  const home = await page.goto("/");
  const csp = home!.headers()["content-security-policy"]!;
  expect(csp).toMatch(/script-src 'self' 'nonce-[\w+/=]+' 'strict-dynamic'/);
  expect(csp).not.toMatch(/script-src[^;]*unsafe-(inline|eval)/);
  expect(csp).toContain("frame-ancestors 'none'");
  expect(home!.headers()["permissions-policy"]).toContain("camera=()");
  expect(home!.headers()["x-frame-options"]).toBe("DENY");
  const nonce = /'nonce-([^']+)'/.exec(csp)![1]!;
  expect(await page.locator("script[src]").evaluateAll((s, n) => s.every((x) => (x as HTMLScriptElement).nonce === n), nonce)).toBe(true);

  const id = await start(page);
  await openEvidence(page, id, ["EV-001"]);
  for (const tail of ["triage", "inbox", "review"]) {
    await page.goto(attemptUrl(id, tail));
    await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
  }
  expect(await page.evaluate(() => (window as unknown as { __v?: string[] }).__v ?? [])).toEqual([]);
  expect(problems).toEqual([]);

  const api = await page.request.get("/api/health");
  expect(api.headers()["x-request-id"]).toMatch(/^[a-f0-9]{32}$/);
  expect(api.headers()["content-security-policy"]).toContain("default-src 'none'");
});

test("unsent draft: beforeunload warns, and leaving immediately still delivers the text (pagehide keepalive)", async ({ page }) => {
  const id = await start(page);
  await openEvidence(page, id, ["EV-001"]);
  const box = page.getByRole("textbox", { name: /Investigation notes for EV-001/ });
  const dialogs: Dialog[] = [];
  page.on("dialog", (d) => { dialogs.push(d); void d.accept(); }); // accept = leave the page
  await box.click();
  await box.fill("typed right before leaving"); // inside the 800 ms debounce: not sent yet
  await page.goto("/");
  expect(dialogs.map((d) => d.type())).toContain("beforeunload");
  await expect.poll(async () => (await (await page.request.get(`/api/attempts/${id}`)).json()).notes["EV-001"]?.text, { timeout: 5000 }).toBe("typed right before leaving");
});
