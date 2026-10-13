import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";

import type { Document, Line } from "./api";
import { DocumentViewer } from "./DocumentViewer";

const documents: Document[] = [
  { id: 1, name: "notes.pdf", page_count: 3, uncitable_pages: [] },
  { id: 2, name: "slides.pdf", page_count: 1, uncitable_pages: [] },
];
const box = { left: 0.1, top: 0.1, width: 0.5, height: 0.02 };
const line = (n: number, text: string): Line => ({ paragraph: 1, line: n, text, box });

// Stands in for the PDF.js page, which needs a real canvas.
const Page = (props: { url: string; page: number; zoom: number; children: ReactNode }) => (
  <div data-testid="page" data-url={props.url} data-page={props.page} data-zoom={props.zoom}>
    {props.children}
  </div>
);

function show() {
  const loadLines = vi.fn(async (documentId: number, page: number) => [
    line(1, `doc ${documentId} page ${page} first`),
    line(2, `doc ${documentId} page ${page} second`),
  ]);
  render(
    <DocumentViewer documents={documents} loadLines={loadLines} fileUrl={(id) => `/file/${id}`} Page={Page} />,
  );
  return { loadLines, user: userEvent.setup() };
}

test("opens the first document on page 1 and says how many pages there are", async () => {
  show();
  expect(await screen.findByText("of 3")).toBeInTheDocument();
  expect(screen.getByRole("spinbutton", { name: "Page" })).toHaveValue(1);
  expect(screen.getByTestId("page")).toHaveAttribute("data-url", "/file/1");
  expect(screen.getByRole("button", { name: "Previous page" })).toBeDisabled();
});

test("moves between pages and stops at the last one", async () => {
  const { user } = show();
  await user.click(screen.getByRole("button", { name: "Next page" }));
  await user.click(screen.getByRole("button", { name: "Next page" }));
  expect(screen.getByRole("spinbutton", { name: "Page" })).toHaveValue(3);
  expect(screen.getByRole("button", { name: "Next page" })).toBeDisabled();
  expect(await screen.findByRole("button", { name: "Line 1" })).toBeInTheDocument();
  expect(screen.getByTestId("page")).toHaveAttribute("data-page", "3");
});

test("jumps to a typed page and ignores pages that do not exist", async () => {
  const { user } = show();
  const input = screen.getByRole("spinbutton", { name: "Page" });
  await user.clear(input);
  await user.type(input, "2{Enter}");
  expect(screen.getByTestId("page")).toHaveAttribute("data-page", "2");
  await user.clear(input);
  await user.type(input, "9{Enter}");
  expect(screen.getByTestId("page")).toHaveAttribute("data-page", "2");
  expect(input).toHaveValue(2);
});

test("switching document starts on its first page", async () => {
  const { user, loadLines } = show();
  await user.click(screen.getByRole("button", { name: "Next page" }));
  await user.click(screen.getByRole("tab", { name: "slides.pdf" }));
  expect(await screen.findByText("of 1")).toBeInTheDocument();
  expect(screen.getByTestId("page")).toHaveAttribute("data-url", "/file/2");
  expect(loadLines).toHaveBeenLastCalledWith(2, 1);
});

test("every line shows its number, and choosing one highlights that line only", async () => {
  const { user } = show();
  const first = await screen.findByRole("button", { name: "Line 1" });
  const second = screen.getByRole("button", { name: "Line 2" });
  expect(within(first).getByText("1")).toBeInTheDocument();
  await user.click(second);
  expect(second).toHaveAttribute("aria-pressed", "true");
  expect(first).toHaveAttribute("aria-pressed", "false");
  expect(screen.getAllByTestId("highlight")).toHaveLength(1);
});

test("zooms in and out within limits", async () => {
  const { user } = show();
  expect(screen.getByText("100%")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Zoom in" }));
  expect(screen.getByText("125%")).toBeInTheDocument();
  expect(screen.getByTestId("page")).toHaveAttribute("data-zoom", "1.25");
  const zoomOut = screen.getByRole("button", { name: "Zoom out" });
  for (let clicks = 0; clicks < 10 && !zoomOut.hasAttribute("disabled"); clicks++) await user.click(zoomOut);
  expect(screen.getByText("50%")).toBeInTheDocument();
  expect(zoomOut).toBeDisabled();
});
