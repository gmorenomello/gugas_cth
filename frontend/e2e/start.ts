import type { Page } from "@playwright/test";

/** From the home screen to an open session on the given PDFs. */
export async function startSession(page: Page, files: string[], open = true) {
  await page.goto("/");
  await page.getByRole("button", { name: "New session" }).click();
  await page.getByLabel("Choose PDFs").setInputFiles(files);
  await page.getByRole("button", { name: "Start session" }).click();
  if (open) await page.getByRole("button", { name: "Open session" }).click();
}
