import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 300_000,
  expect: { timeout: 60_000 },
  workers: 1,
  reporter: "list",
  use: {
    actionTimeout: 90_000,
    baseURL: process.env.WEB_URL || "http://127.0.0.1:3017",
    browserName: "chromium",
    channel: process.env.PW_CHANNEL || undefined,
    viewport: { width: 1440, height: 900 },
    screenshot: "only-on-failure",
  },
});
