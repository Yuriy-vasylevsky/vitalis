import { defineConfig } from "@playwright/test";
const frontendPort = Number(process.env.VITALIS_TEST_PORT ?? 3000);
if (!Number.isInteger(frontendPort) || frontendPort < 1024 || frontendPort > 65535) throw new Error("Invalid local test port");
export default defineConfig({
  testDir: "./tests", workers: 1, use: { baseURL: `http://127.0.0.1:${frontendPort}`, channel: "msedge", headless: true },
  projects: [{ name: "desktop", use: { viewport: { width: 1440, height: 1000 } } }, { name: "iphone", use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } }],
  webServer: [
    { command: "C:\\Projects\\VITALIS\\backend\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port 8000", url: "http://127.0.0.1:8000/health", reuseExistingServer: process.env.VITALIS_REUSE_API === "1", timeout: 60000, env: { VITALIS_ANALYTICS_DB: "C:/Projects/VITALIS/local-data/development/analytics.sqlite" } },
    { command: `npm.cmd run dev -- --port ${frontendPort}`, url: `http://127.0.0.1:${frontendPort}`, reuseExistingServer: false, timeout: 120000, env: { NEXT_TELEMETRY_DISABLED: "1", VITALIS_TEST_BUILD: "1" } },
  ],
});
