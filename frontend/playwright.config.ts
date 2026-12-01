import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

// Real stack: FastAPI (fresh SQLite file) + production Next build, same-origin /api through the Next rewrite.
const API = 8000, WEB = 3100;
const root = path.resolve(__dirname, "..");
const db = path.join(root, "backend", "data", "e2e.db");

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  workers: 1,
  fullyParallel: false,
  reporter: [["list"]],
  use: { baseURL: `http://127.0.0.1:${WEB}`, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], channel: process.env.PW_CHANNEL } }], // PW_CHANNEL=chrome reuses an installed Chrome instead of downloading Playwright's Chromium
  webServer: [
    {
      command: `"${path.join(root, "backend", ".venv", "Scripts", "python.exe")}" -m uvicorn app.main:app --port ${API} --host 127.0.0.1`,
      cwd: path.join(root, "backend"),
      env: { VEYRSEC_DATABASE_URL: `sqlite:///${db.split(path.sep).join("/")}`, VEYRSEC_ATTEMPTS_PER_IP_PER_HOUR: "100000", VEYRSEC_ALLOWED_ORIGINS: `["http://127.0.0.1:${WEB}"]` },
      url: `http://127.0.0.1:${API}/api/health/ready`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `npx next start -p ${WEB} -H 127.0.0.1`,
      env: { API_INTERNAL_URL: `http://127.0.0.1:${API}` },
      url: `http://127.0.0.1:${WEB}`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
});
