import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function noProblems(page: Page) {
  // let buttons finish fading from disabled to enabled, or axe measures a mid-fade colour
  await page.waitForTimeout(500);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
}

// Student goal, sprint 5: I can start, leave, resume and close sessions, choose my model and
// adjust how the app behaves.
test("start a named session with its own share, leave, resume, close, replay and delete it", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "New session" }).click();
  await page.getByLabel("Choose PDFs").setInputFiles(["e2e/fixtures/notes.pdf"]);
  await page.getByRole("textbox", { name: "Session name" }).fill("Sprint five");
  // the test copy plants every answer; this one session asks for none
  await page.getByText("Advanced").click();
  await page.getByRole("slider", { name: "Share of correct answers" }).fill("100");
  await noProblems(page);
  await page.getByRole("button", { name: "Start session" }).click();
  await expect(page.getByText(/reads the full text for every question/)).toBeVisible();
  await page.getByRole("button", { name: "Open session" }).click();

  // the introduction appears once and stays away
  await expect(page.getByText("How this works")).toBeVisible();
  await page.getByRole("button", { name: "Got it" }).click();
  await expect(page.getByText("How this works")).toHaveCount(0);

  const question = page.getByRole("textbox", { name: "Your question" });
  await question.fill("Where does it go?");
  await question.press("Control+Enter");
  await expect(page.getByText("It continues on the second line.")).toBeVisible(); // not planted

  // leave mid-round, see it listed as open, and resume
  await page.getByRole("button", { name: "All sessions" }).click();
  const listed = page.getByRole("button", { name: /Sprint five/ });
  await expect(listed).toContainText("notes.pdf");
  await expect(listed).toContainText("1 round");
  await expect(listed).toContainText("Open");
  await noProblems(page);
  await listed.click();
  await expect(page.getByText("How this works")).toHaveCount(0);
  await expect(page.getByRole("button", { name: /Where does it go\?/ })).toContainText("to judge");

  // closing asks first, says what is lost, and is final
  await page.getByRole("button", { name: "Close session" }).click();
  const closing = page.getByRole("dialog", { name: "Close this session?" });
  await expect(closing).toContainText("One round is not finished and will be recorded as abandoned");
  await noProblems(page);
  await closing.getByRole("button", { name: "Cancel" }).click();
  await expect(question).toBeVisible();
  await page.getByRole("button", { name: "Close session" }).click();
  await closing.getByRole("button", { name: "Close session" }).click();

  // the replay: nothing to ask, every round readable with its passage
  await expect(page.getByText(/This session is closed/)).toBeVisible();
  await expect(question).toHaveCount(0);
  await page.getByRole("button", { name: /Where does it go\?/ }).click();
  await expect(page.getByText(/not finished when the session was closed.*was correct/)).toBeVisible();
  await expect(page.getByTestId("highlight")).toHaveCount(1);
  await expect(page.getByRole("radio")).toHaveCount(0);
  await page.screenshot({ path: "test-results/sprint5-replay.png", fullPage: true });
  await noProblems(page);
  await page.reload();
  await expect(page.getByText(/This session is closed/)).toBeVisible();

  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("dialog", { name: "Delete this session?" }).getByRole("button", { name: "Delete" }).click();
  await expect(page.getByRole("heading", { name: "Your sessions" })).toBeVisible();
  await expect(page.getByRole("button", { name: /Sprint five/ })).toHaveCount(0);
});

test("settings and help open over the page, and a changed prompt is kept", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Settings" }).click();
  const settings = page.getByRole("dialog", { name: "Settings" });
  for (const name of ["Connection", "Models", "Study", "Prompts"]) {
    await expect(settings.getByRole("heading", { name })).toBeVisible();
  }
  await expect(settings.getByRole("combobox", { name: "Model" })).toHaveValue("gemma4:latest");
  const prompt = settings.getByRole("textbox", { name: "How answers are written" });
  const original = await prompt.inputValue();
  await prompt.fill("Answer in one short sentence.");
  await settings.getByText("What the system always adds").first().click();
  await expect(settings.getByText(/using ONLY the document/)).toBeVisible();
  await page.screenshot({ path: "test-results/sprint5-settings.png", fullPage: true });
  await noProblems(page);
  await settings.getByRole("button", { name: "Save" }).click();
  await expect(settings.getByText("Saved.")).toBeVisible();
  await settings.getByRole("button", { name: "Close" }).click();

  await page.reload();
  await page.getByRole("button", { name: "Settings" }).click();
  await expect(prompt).toHaveValue("Answer in one short sentence.");
  await settings.getByRole("button", { name: "Restore default: How answers are written" }).click();
  await expect(prompt).toHaveValue(original);
  await settings.getByRole("button", { name: "Save" }).click();
  await expect(settings.getByText("Saved.")).toBeVisible();
  await page.keyboard.press("Escape");

  await page.getByRole("button", { name: "Help" }).click();
  const help = page.getByRole("dialog", { name: "Help" });
  await expect(help.getByRole("heading", { name: "The four verdicts" })).toBeVisible();
  await expect(help.getByRole("heading", { name: "What leaves this computer" })).toBeVisible();
  await help.getByText("Show log").click();
  await expect(help.getByLabel("Log")).not.toHaveText("Reading the log…");
  await noProblems(page);
});
