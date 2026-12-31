import { expect, test, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";

const password = process.env.DEMO_PASSWORD || "VoltDemo!42";
const api = process.env.API_URL || "http://127.0.0.1:8017";
const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });
const dialog = (page: Page) => page.getByRole("dialog");
const select = (page: Page, name: string) =>
  dialog(page).getByRole("combobox", { name, exact: true });

type State = {
  stations: { id: number; online: boolean }[];
  incidents: {
    id: number;
    station_id: number;
    status: string;
    samples: unknown[];
    diagnosis: { routes: { name: string }[] };
  }[];
};

async function showLogin(page: Page) {
  await page.goto("/", { waitUntil: "domcontentloaded" });
  await expect(page).toHaveTitle(/VoltGuardian AI/);
  await expect(page.locator("form")).toHaveAttribute("method", "post");
  await expect(button(page, "Sign in")).toBeEnabled();
}

async function login(page: Page, username: string) {
  await showLogin(page);
  if (process.env.CAPTURE_UI && username === "admin") {
    await page.screenshot({ path: "../.cache/login.png" });
  }
  await page.getByLabel("Username", { exact: true }).fill(username);
  await page.getByLabel("Password", { exact: true }).fill(password);
  const auth = page.waitForResponse(
    (r) => r.url().endsWith("/login") && r.request().method() === "POST",
  );
  await button(page, "Sign in").click();
  const { token } = await (await auth).json();
  await expect(button(page, "Incidents")).toBeVisible();
  return async (): Promise<State> => {
    const response = await page.request.get(api + "/state", {
      headers: { Authorization: "Bearer " + token },
    });
    expect(response.ok()).toBeTruthy();
    return response.json();
  };
}

async function submit(page: Page, label: string, path: string) {
  const result = page.waitForResponse(
    (r) => r.url().endsWith(path) && r.request().method() === "POST",
  );
  await button(page, label).click();
  const response = await result;
  expect(response.ok(), label + " HTTP " + response.status()).toBeTruthy();
}

async function openIncident(page: Page, id: number) {
  await button(page, "Incidents").click();
  await button(page, "Open incident " + id).click();
  await expect(dialog(page)).toBeVisible();
}

test("partner reports a fault, admin dispatches, technician proves recovery and admin closes", async ({
  page,
  browser,
}) => {
  const state = await login(page, "partner");
  const station = (await state()).stations.find((s) => s.online);
  if (!station)
    throw new Error("An online simulated station is required for this test");
  const admin = await browser.newPage();
  try {
    const adminState = await login(admin, "admin");
    if (process.env.CAPTURE_UI) {
      await admin
        .getByRole("button", { name: /Open incident/ })
        .first()
        .waitFor();
      await admin.screenshot({
        path: "../.cache/overview.png",
        fullPage: true,
      });
    }
    await button(admin, "Incidents").click();
    await button(page, "Simulate fault").click();
    await select(page, "Station").selectOption(String(station.id));
    await select(page, "Fault").selectOption("overheating");
    await expect(admin.locator("header")).toContainText("Live");
    await submit(page, "Report fault", "/report");
    const incident = (await state()).incidents.find(
      (i) => i.station_id === station.id && i.status === "reported",
    );
    if (!incident) throw new Error("New report missing");
    const path = "/incidents/" + incident.id + "/";
    await submit(page, "Confirm checks", path + "check");
    await expect(button(page, "Assign technician")).toHaveCount(0);
    // Dispatch console was opened before the report. No manual refresh.
    await button(admin, "Open incident " + incident.id).click();
    await select(admin, "Technician").selectOption("tech1");
    await submit(admin, "Assign technician", path + "assign");
    const tech = await browser.newPage();
    try {
      await login(tech, "tech1");
      await openIncident(tech, incident.id);
      await submit(tech, "Start repair", path + "start");
      await expect(button(tech, "Record repair")).toBeDisabled();
      await tech
        .getByLabel("Repair evidence", { exact: true })
        .fill("Thermal sensor replaced and cooling verified under load");
      await submit(tech, "Record repair", path + "repair");
      const readings = ["healthy", "overheating", "healthy", "healthy"];
      for (let index = 0; index < readings.length; index++) {
        await select(tech, "Sample").selectOption(readings[index]);
        await submit(tech, "Capture sample", path + "sample");
        const current = (await adminState()).incidents.find(
          (i) => i.id === incident.id,
        );
        expect(current?.status).toBe(index === 3 ? "verified" : "repaired");
        await expect(dialog(tech)).toContainText(index + 1 + " samples");
      }
      await expect(button(tech, "Close incident")).toHaveCount(0);
    } finally {
      await tech.close();
    }
    await submit(admin, "Close incident", path + "close");
    await expect(
      dialog(admin).getByText("Closed", { exact: true }).first(),
    ).toBeVisible();
    expect(
      (await state()).stations.find((s) => s.id === station.id)?.online,
    ).toBe(true);
    await button(admin, "Close panel").click();
    await button(admin, "Analytics").click();
    const download = admin.waitForEvent("download");
    await button(admin, "Download report").click();
    const report = JSON.parse(
      await readFile(await (await download).path(), "utf8"),
    );
    expect(report.simulated).toBe(true);
    expect(report.incidents).toContainEqual(
      expect.objectContaining({
        id: incident.id,
        status: "closed",
        technician: "tech1",
        downtime_minutes: expect.any(Number),
      }),
    );
    await button(admin, "Sign out").click();
    await admin.reload();
    await expect(button(admin, "Sign in")).toBeVisible();
  } finally {
    await admin.close();
  }
});

test("driver can inspect live alternatives on mobile without dispatch controls", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const state = await login(page, "driver");
  await expect(button(page, "Simulate fault")).toHaveCount(0);
  const incident = (await state()).incidents.find(
    (i) => i.status !== "closed" && i.diagnosis.routes.length,
  );
  if (!incident)
    throw new Error("Requires one seeded active incident with alternatives");
  await openIncident(page, incident.id);
  await expect(
    dialog(page).getByText("Nearby alternatives", { exact: true }),
  ).toBeVisible();
  await expect(
    dialog(page).getByText(incident.diagnosis.routes[0].name).first(),
  ).toBeVisible();
  await expect(button(page, "Assign technician")).toHaveCount(0);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});

test("failed authentication stays on the login screen", async ({ page }) => {
  await showLogin(page);
  await page.getByLabel("Username", { exact: true }).fill("admin");
  await page.getByLabel("Password", { exact: true }).fill("invalid");
  await button(page, "Sign in").click();
  await expect(page.locator("form").getByRole("alert")).toContainText(
    "Invalid credentials",
  );
  await expect(button(page, "Incidents")).toHaveCount(0);
  await page.reload();
  await expect(button(page, "Sign in")).toBeVisible();
});
