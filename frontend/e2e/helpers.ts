import { expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

type Sub = { decisions: Record<string, Record<string, unknown>>; responses: Record<string, Record<string, string>> };
const fx = JSON.parse(fs.readFileSync(path.resolve(__dirname, "../../scenarios/glass-ledger/fixtures/expected.json"), "utf8"));
export const FIX: Record<string, Sub & { expected: { total: number } }> = fx.submissions;
export const SHOTS = path.resolve(__dirname, "../shots");

const LEGEND: Record<string, RegExp> = {
  evidence: /Evidence supporting this finding/, risk_evidence: /Evidence for the severity rating/, policy_evidence: /Evidence for the policy finding/,
};

export async function start(page: Page) {
  await page.goto("/");
  await page.getByRole("button", { name: "Start assessment" }).click();
  await page.waitForURL(/\/attempt\/.+\/vault/);
  return page.url().match(/attempt\/([^/]+)/)![1]!;
}
export const attemptUrl = (id: string, tail: string) => `/attempt/${id}/${tail}`;

export async function openEvidence(page: Page, id: string, codes: string[]) {
  for (const c of codes) {
    await page.goto(attemptUrl(id, `vault?e=${c}`));
    await expect(page.getByRole("heading", { level: 2 }).first()).toBeVisible();
    await expect(page.getByTestId("evidence-body")).toBeVisible();
  }
}
const label = (page: Page, value: string) => page.locator("label", { has: page.locator(`input[value="${value}"]`) });
export const saved = (page: Page) => expect(page.locator("main").getByText(/^Saved \d\d:/).first()).toBeVisible();

export async function decide(page: Page, id: string, code: string, payload: Record<string, unknown>) {
  await page.goto(attemptUrl(id, `triage?f=${code}`));
  for (const [name, v] of Object.entries(payload)) {
    if (name === "rationale") continue;
    if (name in LEGEND) {
      const g = page.getByRole("group", { name: LEGEND[name]! });
      for (const ev of v as string[]) await g.getByRole("checkbox", { name: new RegExp(ev) }).check();
    } else if (Array.isArray(v)) for (const x of v) await label(page, x).click();
    else await label(page, v as string).click();
  }
  await saved(page);
}
export async function answer(page: Page, id: string, code: string, choices: Record<string, string>, ready = true) {
  await page.goto(attemptUrl(id, `inbox?m=${code}`));
  for (const v of Object.values(choices)) await label(page, v).click();
  await page.getByRole("textbox", { name: /Reply to/ }).fill(fx.reply + " Written for the reviewer.");
  if (ready) await page.getByRole("button", { name: "Mark reply ready" }).click();
  await expect(page.locator("main").getByText(/^Saved \d\d:/).first()).toBeVisible();
}
export async function playAll(page: Page, id: string, sub: Sub) {
  const ev = [...new Set(Object.values(sub.decisions).flatMap((d) => ["evidence", "risk_evidence", "policy_evidence"].flatMap((f) => (d[f] as string[]) ?? [])))];
  await openEvidence(page, id, ev);
  for (const [c, p] of Object.entries(sub.decisions)) await decide(page, id, c, p);
  for (const [c, ch] of Object.entries(sub.responses)) await answer(page, id, c, ch);
}
export async function submit(page: Page, id: string, confirmText = /Submit now/) {
  await page.goto(attemptUrl(id, "review"));
  await page.getByRole("button", { name: /^Submit/ }).click();
  await page.getByRole("button", { name: confirmText }).click();
  await page.waitForURL(/summary/);
}
