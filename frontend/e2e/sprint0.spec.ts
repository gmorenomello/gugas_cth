import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Student goal, sprint 0: I open CT_Harness and it tells me whether it can reach Ollama.
test("the app opens and reports the state of the Ollama connection", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "CT_Harness" })).toBeVisible();
  await expect(
    page.getByText(/Connected to Ollama|cannot reach Ollama|is too old/),
  ).toBeVisible();
});

test("the first screen has no automatically detectable accessibility problems", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("alert").waitFor();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});
