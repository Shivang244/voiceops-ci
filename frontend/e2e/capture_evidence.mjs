import path from "node:path";
import { chromium } from "@playwright/test";

const BASE_URL = process.env.PLAYWRIGHT_BASE_URL || "http://127.0.0.1:3000";
const RUN_ID = process.env.EVIDENCE_RUN_ID;
const BASELINE_ID = process.env.EVIDENCE_BASELINE_ID;
const OUT_DIR = path.resolve(process.cwd(), "..", "docs", "evidence");

async function main() {
  if (!RUN_ID) {
    throw new Error("EVIDENCE_RUN_ID env var is required.");
  }

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 960 },
    colorScheme: "dark",
    deviceScaleFactor: 2,
  });
  const page = await context.newPage();

  // Force dark mode explicitly for crisp portfolio screenshots
  await page.addInitScript(() => {
    try {
      localStorage.setItem("color-scheme", "dark");
    } catch {}
  });

  // 1. Dashboard Overview
  await page.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
  await page.getByRole("heading", { name: /Voice Agent Evaluation Overview/i }).waitFor();
  await page.waitForTimeout(800);
  await page.screenshot({
    path: path.join(OUT_DIR, "dashboard.png"),
    fullPage: true,
  });

  // 2. Run Detail (focusing on a compelling failure with transcript & tool call)
  await page.goto(
    `${BASE_URL}/runs/${RUN_ID}?scenario=grounded-order-status`,
    { waitUntil: "networkidle" }
  );
  await page.getByText(/Failure Root Cause:/i).waitFor();
  await page.waitForTimeout(500);
  await page.screenshot({
    path: path.join(OUT_DIR, "run-detail.png"),
    fullPage: true,
  });

  // 3. Baseline vs Candidate Comparison
  const compareUrl = BASELINE_ID
    ? `${BASE_URL}/compare?baseline=${BASELINE_ID}&candidate=${RUN_ID}`
    : `${BASE_URL}/compare`;
  await page.goto(compareUrl, { waitUntil: "networkidle" });
  await page.getByText(/Scenario-by-Scenario Diff/i).waitFor();
  await page.waitForTimeout(600);
  await page.screenshot({
    path: path.join(OUT_DIR, "comparison.png"),
    fullPage: true,
  });

  await browser.close();
  console.log("Captured evidence screenshots to", OUT_DIR);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
