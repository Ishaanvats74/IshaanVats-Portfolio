import { defineConfig, devices } from "@playwright/test";

const backendPython = process.platform === "win32" ? "..\\venv\\Scripts\\python.exe" : "../venv/bin/python";

export default defineConfig({
  testDir: "./e2e",
  timeout: 120000,
  expect: { timeout: 15000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: { baseURL: "http://127.0.0.1:13001", trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    { command: `${backendPython} ../run.py --offline --port 18000`, url: "http://127.0.0.1:18000/health", reuseExistingServer: false, timeout: 60000, env: { PUBLIC_RATE_LIMIT: "1000/minute", AI_RATE_LIMIT: "1000/minute", RESIDENT_RATE_LIMIT: "1000/minute", GEMINI_MOCK: "true", MEMORY_BACKEND: "local", CORS_ORIGINS: '["http://127.0.0.1:13001"]' } },
    { command: "node scripts/start-e2e.mjs", url: "http://127.0.0.1:13001/login", reuseExistingServer: false, timeout: 120000 },
  ],
});
