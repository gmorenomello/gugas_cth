import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Student goal, sprint 4: I write the answer in my own words and get feedback that helps me fix
// it, without ever being stuck. The scripted model rejects the first try and accepts the second.
test("write the answer in my own words: rejected once, then accepted", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Choose PDFs").setInputFiles(["e2e/fixtures/notes.pdf"]);
  const question = page.getByRole("textbox", { name: "Your question" });
  await question.fill("Where does the text go?");
  await question.press("Control+Enter");
  await page.getByRole("radio", { name: /Wrong/ }).check();
  await page.getByRole("button", { name: "Confirm" }).click();

  const mine = page.getByRole("textbox", { name: "The answer, in your own words" });
  await expect(page.getByText("Try 1 of 3")).toBeVisible();
  await expect(page.getByTestId("highlight")).toHaveCount(1); // the passage stays in view
  await mine.fill("It goes somewhere.");
  await page.getByRole("button", { name: "Check my answer" }).click();
  await expect(page.getByText(/Your answer is incomplete/)).toBeVisible();
  await expect(page.getByText("Try 2 of 3")).toBeVisible();
  await expect(mine).toHaveValue("It goes somewhere.");
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  await mine.fill("The writing carries on one row further down.");
  await mine.press("Control+Enter");
  await expect(page.getByText(/Accepted: that is correct/)).toBeVisible();
  await expect(page.getByText("It continues on the second line.")).toBeVisible(); // the correct answer
  await expect(page.getByRole("list", { name: "Key points" })).toContainText("Covered");
  await page.screenshot({ path: "test-results/sprint4-accepted.png", fullPage: true });
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  await page.reload();
  await expect(page.getByRole("button", { name: /Where does the text go\?/ })).toContainText("accepted");
});
