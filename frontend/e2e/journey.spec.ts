import { expect, test } from "@playwright/test";
import { FIX, SHOTS, attemptUrl, openEvidence, playAll, start, submit } from "./helpers";

test("excellent journey: brief, evidence, notes, triage, inbox, refresh, review, submit, results", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1, name: "Operation Glass Ledger" })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/1440-briefing.png`, fullPage: true });
  const id = await start(page);

  // Evidence + notes persist across a reload
  await openEvidence(page, id, ["EV-001"]);
  await page.getByRole("textbox", { name: /Investigation notes for EV-001/ }).first().fill("Three failures then success from a new ASN.");
  await expect(page.locator("main").getByText(/^Saved \d\d:/).first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/1440-vault.png` });
  await page.reload();
  await expect(page.getByRole("textbox", { name: /Investigation notes for EV-001/ }).first()).toHaveValue(/Three failures/);

  const sub = FIX.excellent!;
  await playAll(page, id, sub);
  await page.goto(attemptUrl(id, "triage?f=CASE"));
  await expect(page.getByRole("heading", { name: "Overall case decision" })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/1440-triage.png` });
  await page.goto(attemptUrl(id, "inbox?m=M1"));
  await expect(page.getByRole("heading", { name: /Glass Ledger: status/ })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/1440-inbox.png` });

  // refresh and resume: triage decisions still there
  await page.goto(attemptUrl(id, "triage?f=F1"));
  await page.reload();
  await expect(page.getByRole("radio", { name: "Suspected" })).toBeChecked();
  await page.goto("/");
  await expect(page.getByRole("link", { name: /Resume assessment/ })).toBeVisible();

  await page.goto(attemptUrl(id, "review"));
  await expect(page.getByRole("button", { name: "Submit assessment" })).toBeEnabled();
  await page.screenshot({ path: `${SHOTS}/1440-review.png`, fullPage: true });
  await submit(page, id);
  await expect(page.getByTestId("total")).toHaveText("100");
  await page.screenshot({ path: `${SHOTS}/1440-summary.png`, fullPage: true });

  // read-only after submit; duplicate submit impossible from UI and rejected by API
  await page.goto(attemptUrl(id, "triage?f=F1"));
  await expect(page.getByRole("radio", { name: "Suspected" })).toBeDisabled();
  const dup = await page.request.post(`/api/attempts/${id}/submit`, { data: { confirm_incomplete: false } });
  expect(dup.status()).toBe(200);
  expect((await dup.json()).total).toBe(100);
  const put = await page.request.put(`/api/attempts/${id}/notes/EV-001`, { data: { text: "x", base_revision: 1 } });
  expect(put.status()).toBe(409);
});
