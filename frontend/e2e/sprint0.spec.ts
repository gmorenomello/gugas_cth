import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Student goal, sprint 0: I open CT_Harness and it tells me whether it can reach Ollama.
// With Ollama connected and a model installed the app goes straight to the home screen;
// the live status is in Settings.
test("the app opens, and Settings reports the state of the Ollama connection", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "CT_Harness" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Your sessions" })).toBeVisible();
  await page.getByRole("button", { name: "Settings" }).click();
  await expect(page.getByText("Connected to Ollama 0.40.2.")).toBeVisible();
});

test("the first screen has no automatically detectable accessibility problems", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "New session" }).waitFor();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});
