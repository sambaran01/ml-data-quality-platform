import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium } from "playwright";

const username = process.env.DATAGATE_USERNAME;
const password = process.env.DATAGATE_PASSWORD;
const apiBase = process.env.DATAGATE_API_URL ?? "http://localhost:8000";
const frontendBase = process.env.DATAGATE_FRONTEND_URL ?? "http://localhost:5173";
if (!username || !password) throw new Error("Set DATAGATE_USERNAME and DATAGATE_PASSWORD first");

const login = await fetch(`${apiBase}/auth/login`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ username, password }),
});
if (!login.ok) throw new Error(`API login failed: ${login.status}`);
const { access_token: token } = await login.json();
const headers = { Authorization: `Bearer ${token}` };
const [datasetsResponse, runsResponse, incidentsResponse] = await Promise.all([
  fetch(`${apiBase}/datasets`, { headers }),
  fetch(`${apiBase}/quality-runs?limit=500`, { headers }),
  fetch(`${apiBase}/incidents`, { headers }),
]);
const [datasets, runs, incidents] = await Promise.all([
  datasetsResponse.json(), runsResponse.json(), incidentsResponse.json(),
]);
const demo = datasets.filter((item) => item.name.startsWith("customer-data-demo-")).at(-1);
if (!demo) throw new Error("No seeded customer data demo dataset found");
const demoRuns = runs.filter((run) => demo.versions.some((version) => version.id === run.dataset_version_id));
const blockedRun = demoRuns.find((run) => run.decision === "BLOCK");
const incident = incidents.find((item) => item.dataset_id === demo.id);
if (!blockedRun || !incident) throw new Error("Seeded blocked run or incident not found");

const imageDir = resolve("../docs/images");
await mkdir(imageDir, { recursive: true });
const browser = await chromium.launch({ headless: true });
const pages = [
  ["overview", "/"],
  ["dataset-detail", `/datasets/${demo.id}?run=${blockedRun.id}&column=income`],
  ["incidents", "/incidents"],
  ["incident-detail", `/incidents/${incident.id}`],
  ["contracts", "/contracts"],
];

try {
  for (const width of [1440, 390]) {
    const context = await browser.newContext({ viewport: { width, height: 1050 }, reducedMotion: "reduce" });
    const page = await context.newPage();
    await page.goto(`${frontendBase}/login`, { waitUntil: "networkidle" });
    await page.screenshot({ path: resolve(imageDir, `login-${width}.png`), fullPage: true });
    await page.getByLabel("USERNAME").fill(username);
    await page.getByLabel("PASSWORD").fill(password);
    await page.getByRole("button", { name: /sign in/i }).click();
    await page.waitForURL(`${frontendBase}/`);
    for (const [name, path] of pages) {
      await page.goto(`${frontendBase}${path}`, { waitUntil: "networkidle" });
      await page.evaluate(() => document.fonts.ready);
      const dimensions = await page.evaluate(() => ({
        viewport: document.documentElement.clientWidth,
        document: document.documentElement.scrollWidth,
      }));
      if (dimensions.document > dimensions.viewport + 2) {
        throw new Error(`${name} overflows at ${width}px: ${dimensions.document}px document width`);
      }
      await page.screenshot({ path: resolve(imageDir, `${name}-${width}.png`), fullPage: true });
    }
    await context.close();
  }
} finally {
  await browser.close();
}

console.log(`Captured ${pages.length + 1} views at 1440px and 390px in ${imageDir}`);
