import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

import { startSession } from "./start";

const fixture = (name: string) => `e2e/fixtures/${name}`;

// Student goal, sprint 1: I upload my PDFs and can read them in the app, with line numbers,
// and move between pages.
test("upload PDFs, read them with line numbers, and move between pages", async ({ page }) => {
  await startSession(page, [fixture("notes.pdf"), fixture("scan.pdf")], false);
  await expect(page.getByText(/scan\.pdf has no readable text/)).toBeVisible();
  await page.getByRole("button", { name: "Open session" }).click();

  await expect(page.getByRole("heading", { name: "notes" })).toBeVisible();
  await expect(page.getByText("of 2")).toBeVisible();

  const second = page.getByRole("button", { name: "Line 2", exact: true });
  await second.click();
  await expect(second).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByTestId("highlight")).toHaveCount(1);
  await page.screenshot({ path: "test-results/sprint1-page1.png", fullPage: true });

  await page.getByRole("button", { name: "Next page" }).click();
  await expect(page.getByRole("spinbutton", { name: "Page" })).toHaveValue("2");
  await expect(page.getByRole("button", { name: "Line 8", exact: true })).toBeVisible();
  await expect(page.getByTestId("highlight")).toHaveCount(0);
  await page.getByRole("button", { name: "Line 5", exact: true }).click();
  await page.screenshot({ path: "test-results/sprint1-page2.png", fullPage: true });

  // let the buttons finish fading from disabled to enabled, or axe measures a mid-fade colour
  await page.waitForTimeout(500);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  await page.reload();
  await expect(page.getByRole("heading", { name: "notes" })).toBeVisible();
  await page.getByRole("button", { name: "All sessions" }).click();
  await expect(page.getByRole("button", { name: /notes/ }).first()).toBeVisible();
});
