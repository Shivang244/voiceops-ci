import { expect, test } from "@playwright/test";

test("end-to-end flow: run suite -> inspect failure -> compare against baseline", async ({
  page,
}) => {
  // 1. Overview dashboard loads real metrics from backend
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: /Voice Agent Evaluation Overview/i })
  ).toBeVisible();
  await expect(page.getByText(/Latest Pass Rate/i)).toBeVisible();
  await expect(page.getByText(/Active Regressions/i)).toBeVisible();

  // 2. Navigate to Test Suites and trigger a deterministic mock candidate run
  await page.getByRole("link", { name: /Test Suites/i }).click();
  await expect(
    page.getByRole("heading", { name: /Test Suites & Runner/i })
  ).toBeVisible();
  await page.locator("#agent-profile").selectOption("candidate_v1_1");
  await page.locator("#run-label").fill("Playwright E2E Candidate v1.1");
  await page.getByTestId("run-suite-button").click();

  // 3. Lands on Run Detail page with real failure inspection
  await expect(page).toHaveURL(/\/runs\/run-/);
  await expect(
    page.getByRole("heading", { name: /Playwright E2E Candidate v1.1/i })
  ).toBeVisible();
  await expect(page.getByText(/Failure Root Cause:/i)).toBeVisible();
  await expect(page.getByText(/Transcript Timeline/i)).toBeVisible();
  await expect(page.getByRole("button", { name: /Export JSON/i })).toBeVisible();

  // Click another failing scenario (Wrong Tool Call) to verify interactive switching
  await page.getByRole("button", { name: /Correct Refund Eligibility Tool Call/i }).click();
  await expect(page.getByText(/Failure Root Cause:\s*Wrong Tool Call/i)).toBeVisible();

  // 4. Compare against baseline
  await page.getByRole("link", { name: /Compare vs baseline/i }).click();
  await expect(page).toHaveURL(/\/compare\?baseline=/);
  await expect(page.getByRole("heading", { name: /Compare Runs/i })).toBeVisible();
  await expect(page.getByText(/Scenario-by-Scenario Diff/i)).toBeVisible();
  await expect(page.getByText(/Regression/i).first()).toBeVisible();
});
