import { readFileSync } from "node:fs";

import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Student goal, sprint 6: when I close a session I can see how I did and what to re-read, and
// take my session with me as a file.
test("close a session, read the report, open a passage from it and take the files", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "New session" }).click();
  await page.getByLabel("Choose PDFs").setInputFiles(["e2e/fixtures/notes.pdf"]);
  // the test copy plants every answer; this session asks for none, so the numbers are known
  await page.getByText("Advanced").click();
  await page.getByRole("slider", { name: "Share of correct answers" }).fill("100");
  await page.getByRole("button", { name: "Start session" }).click();
  await page.getByRole("button", { name: "Open session" }).click();

  // five rounds: the first correct answer is doubted and skipped, the other four are confirmed
  const question = page.getByRole("textbox", { name: "Your question" });
  for (const [number, verdict] of ["Wrong", "Correct", "Correct", "Correct", "Correct"].entries()) {
    await question.fill(`Question ${number + 1}?`);
    await question.press("Control+Enter");
    await page.getByRole("radio", { name: new RegExp(verdict) }).check();
    await page.getByRole("button", { name: "Confirm", exact: true }).click();
    if (verdict === "Wrong") await page.getByRole("button", { name: "Show me the answer" }).click();
    await page.getByRole("button", { name: "Next question" }).click();
  }
  await page.getByRole("button", { name: "Close session" }).click();
  await page.getByRole("dialog", { name: "Close this session?" }).getByRole("button", { name: "Close session" }).click();

  // the numbers are there at once; the prose arrives when the (scripted) model has written it
  const report = page.getByRole("region", { name: "Report" });
  const table = report.getByRole("table", { name: "How you judged the answers" });
  await expect(table.getByRole("row", { name: /Correct answers/ }).getByRole("cell")).toHaveText(["4", "1"]);
  await expect(table.getByRole("row", { name: /Planted answers/ }).getByRole("cell")).toHaveText(["0", "0"]);
  await expect(report.getByText("Asked to see the answer: 1")).toBeVisible();
  await expect(report.getByText("5 rounds, 5 completed")).toBeVisible();
  await expect(report.getByText("You confirm correct answers with confidence.")).toBeVisible();
  await expect(report.getByText("You doubted an answer that the passage supports.")).toBeVisible();

  // the report survives a reload without being written again
  await page.screenshot({ path: "test-results/sprint6-report.png", fullPage: true });
  await page.reload();
  await expect(report.getByText("You confirm correct answers with confidence.")).toBeVisible();

  // recommended reading opens the passage in the viewer
  const reading = report.getByRole("region", { name: "Recommended reading" });
  await expect(reading).toContainText("Question 1?");
  await expect(reading).toContainText("asked to see the answer");
  await expect(reading).toContainText("Compare the answer with the line it cites.");
  await expect(page.getByTestId("highlight")).toHaveCount(0);
  await reading.getByRole("button", { name: /notes\.pdf, p\. 1/ }).click();
  await expect(page.getByTestId("highlight")).toHaveCount(1);
  await page.waitForTimeout(500); // the smooth scroll to the viewer
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

  // the session as a Hugging Face chat file
  const exporting = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export" }).click();
  const exported = await exporting;
  expect(exported.suggestedFilename()).toMatch(/^session-\d+\.jsonl$/);
  const session = JSON.parse(readFileSync(await exported.path(), "utf8"));
  expect(session.messages.map((message: { role: string }) => message.role)).toEqual(
    Array.from({ length: session.messages.length }, (_, index) => (index % 2 ? "assistant" : "user")),
  );
  expect(session.rounds).toHaveLength(5);
  expect(session.rounds[0]).toMatchObject({ planted: false, verdict: "wrong", outcome: "skipped" });
  expect(session.messages[0].content).toBe("Question 1?");

  // the report as Markdown
  const downloading = page.waitForEvent("download");
  await report.getByRole("link", { name: "Download as Markdown" }).click();
  const markdown = await downloading;
  expect(markdown.suggestedFilename()).toMatch(/^report-\d+\.md$/);
  const text = readFileSync(await markdown.path(), "utf8");
  expect(text).toContain("| Correct answers | 4 | 1 |");
  expect(text).toContain("## Recommended reading");

  // on paper, only the report
  await page.emulateMedia({ media: "print" });
  await expect(report.getByRole("table")).toBeVisible();
  await expect(page.getByRole("button", { name: "All sessions" })).toBeHidden();
  await expect(report.getByRole("button", { name: "Print" })).toBeHidden();
});

test("an open session has no report and no export", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "New session" }).click();
  await page.getByLabel("Choose PDFs").setInputFiles(["e2e/fixtures/notes.pdf"]);
  await page.getByRole("button", { name: "Start session" }).click();
  await page.getByRole("button", { name: "Open session" }).click();
  await expect(page.getByRole("button", { name: "Close session" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Report" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Export" })).toHaveCount(0);
});
