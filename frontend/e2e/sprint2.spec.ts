import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Student goal, sprint 2: I ask a question and get an answer with its passage highlighted in
// my document. The test copy of the app has a scripted model that always cites line 2.
test("ask a question and see the answer with its passage highlighted", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Choose PDFs").setInputFiles(["e2e/fixtures/notes.pdf"]);
  await expect(page.getByText("Reading full text")).toBeVisible();

  await page.getByRole("textbox", { name: "Your question" }).fill("What happens on line two?");
  await page.getByRole("button", { name: "Ask" }).click();

  await expect(page.getByText("It continues on the second line.")).toBeVisible();
  await expect(page.getByRole("button", { name: "notes.pdf, p. 1, para 1, line 2" })).toBeVisible();
  await expect(page.getByTestId("highlight")).toHaveCount(1);
  await expect(page.getByRole("button", { name: "Line 2", exact: true })).toHaveAttribute("aria-pressed", "true");
  await page.screenshot({ path: "test-results/sprint2-answer.png", fullPage: true });
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  // moving away and following the citation brings the passage back
  await page.getByRole("button", { name: "Next page" }).click();
  await expect(page.getByTestId("highlight")).toHaveCount(0);
  await page.getByRole("button", { name: "notes.pdf, p. 1, para 1, line 2" }).click();
  await expect(page.getByTestId("highlight")).toHaveCount(1);

  await page.getByRole("button", { name: "Next question" }).click();
  await expect(page.getByRole("textbox", { name: "Your question" })).toHaveValue("");

  await page.reload();
  await page.getByRole("button", { name: /What happens on line two\?/ }).click();
  await expect(page.getByText("It continues on the second line.")).toBeVisible();
});
