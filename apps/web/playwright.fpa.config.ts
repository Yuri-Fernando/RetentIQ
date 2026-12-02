import { defineConfig } from "@playwright/test";

/**
 * E2E do módulo FP&A. Exige web (`next start`) e API já rodando — os servidores são
 * iniciados fora do Playwright (ver docs/fpa/RUNBOOK.md §5). Gera screenshots reais em
 * docs/fpa/evidence/screenshots/.
 *   FPA_WEB_URL=http://localhost:3100 E2E_FPA_PASSWORD=... npx playwright test -c playwright.fpa.config.ts
 */
export default defineConfig({
  testDir: "../../tests/e2e/fpa",
  timeout: 180_000,
  expect: { timeout: 60_000 },
  workers: 1,
  fullyParallel: false,
  reporter: [["list"], ["json", { outputFile: "../../docs/fpa/evidence/e2e_results.json" }]],
  use: {
    baseURL: process.env.FPA_WEB_URL ?? "http://localhost:3100",
    viewport: { width: 1440, height: 1000 },
    trace: "retain-on-failure",
    // opcional: reaproveitar um Chromium já instalado em vez de `playwright install`
    ...(process.env.PW_CHROMIUM_PATH ? { launchOptions: { executablePath: process.env.PW_CHROMIUM_PATH } } : {}),
  },
});
