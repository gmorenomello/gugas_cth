import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Student goal, sprint 3: I judge each answer, and the app tells me whether I was right,
// including when the answer was planted to test me. The test copy of the app plants every answer.
test("judge a planted answer, fooled once and then catching it", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Choose PDFs").setInputFiles(["e2e/fixtures/notes.pdf"]);
  await expect(page.getByText("Some answers are deliberately wrong.")).toBeVisible();

  const question = page.getByRole("textbox", { name: "Your question" });
  await question.fill("What happens on line two?");
  await question.press("Control+Enter");
  await expect(page.getByText("It continues on the third line.")).toBeVisible();
  await expect(page.getByTestId("highlight")).toHaveCount(1); // the passage is there before the verdict
  await expect(page.getByRole("button", { name: "Confirm" })).toBeDisabled();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  // by keyboard: 1 is "Correct", Enter confirms
  await page.keyboard.press("1");
  await expect(page.getByRole("radio", { name: /Correct/ })).toBeChecked();
  await page.keyboard.press("Enter");
  await expect(page.getByText(/This answer was planted: it was made wrong on purpose/)).toBeVisible();
  await expect(page.getByRole("radio")).toHaveCount(0);
  await page.screenshot({ path: "test-results/sprint3-feedback.png", fullPage: true });
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  await page.getByRole("button", { name: "Show me the answer" }).click();
  await page.getByRole("button", { name: "Next question" }).click();
  await question.fill("And again?");
  await page.getByRole("button", { name: "Ask" }).click();
  await page.getByRole("radio", { name: /Wrong/ }).check();
  await page.getByRole("button", { name: "Confirm" }).click();
  await expect(page.getByText(/Well caught/)).toBeVisible();

  // the verdict survives a reload and cannot be given again
  await page.reload();
  await page.getByRole("button", { name: /And again\?/ }).click();
  await expect(page.getByText(/Well caught/)).toBeVisible();
  await expect(page.getByRole("radio")).toHaveCount(0);
});
