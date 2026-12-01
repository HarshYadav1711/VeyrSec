import { defineConfig, devices } from "@playwright/test";

// Live verification: the same journey/scenario/hardening specs against the deployed URL (no local servers).
// Usage: PW_CHANNEL=chrome LIVE_URL=https://veyrsec.onrender.com npx playwright test -c playwright.live.config.ts
export default defineConfig({
  testDir: "./e2e",
  testMatch: ["journey.spec.ts", "scenarios.spec.ts", "hardening.spec.ts"],
  timeout: 180_000,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: process.env.LIVE_URL ?? "https://veyrsec.onrender.com", trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], channel: process.env.PW_CHANNEL } }],
});
