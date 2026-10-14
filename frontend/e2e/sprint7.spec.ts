import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

// Student goal, sprint 7: I can use documents that are too long for my model, and the app tells
// me honestly when it only searched part of them.
async function setReadingLength(page: Page, value: string) {
  await page.getByRole("button", { name: "Settings" }).click();
  const settings = page.getByRole("dialog", { name: "Settings" });
  await settings.getByText("Advanced").nth(1).click(); // the Models section's
  await settings.getByRole("spinbutton", { name: "Reading length" }).fill(value);
  await settings.getByRole("button", { name: "Save" }).click();
  await expect(settings.getByText("Saved.")).toBeVisible();
  await settings.getByRole("button", { name: "Close" }).click();
}

test("a long document is searched, says so, and says so again when it switches back", async ({ page }) => {
  await page.goto("/");
  await setReadingLength(page, "2048");
  await page.getByRole("button", { name: "New session" }).click();
  await page.getByLabel("Choose PDFs").setInputFiles(["e2e/fixtures/long.pdf"]);
  await page.getByRole("button", { name: "Start session" }).click();
  await expect(page.getByText(/more than the reading length of 2,048.*searches them/)).toBeVisible();
  await page.getByRole("button", { name: "Open session" }).click();
  await expect(page.getByText("Searching", { exact: true })).toBeVisible();

  const question = page.getByRole("textbox", { name: "Your question" });
  await question.fill("Where does the heron nest?");
  await question.press("Control+Enter");
  // the scripted model cites line 2, which the search must have sent for the citation to stand
  await expect(page.getByRole("button", { name: "long.pdf, p. 1, para 1, line 2" })).toBeVisible();
  await page.screenshot({ path: "test-results/sprint7-search.png", fullPage: true });
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  await setReadingLength(page, "8192");
  await expect(page.getByText("Reading full text")).toBeVisible();
  await expect(page.getByText(/Since your last question this session reads the full text again/)).toBeVisible();
});
