import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { Started } from "./api";
import { Home } from "./Home";

const pdf = (name: string) => new File(["%PDF"], name, { type: "application/pdf" });

function show(started: Started, sessions = [{ id: 7, name: "Old notes", created_at: "2026-10-12 10:00:00" }]) {
  const onOpen = vi.fn();
  const startSession = vi.fn(async () => started);
  render(<Home listSessions={async () => sessions} startSession={startSession} onOpen={onOpen} />);
  return { onOpen, startSession, user: userEvent.setup() };
}

test("lists earlier sessions and opens the one chosen", async () => {
  const { onOpen, user } = show({ session: null, refused: [] });
  await user.click(await screen.findByRole("button", { name: /Old notes/ }));
  expect(onOpen).toHaveBeenCalledWith(7);
});

test("explains itself when there are no sessions yet", async () => {
  show({ session: null, refused: [] }, []);
  expect(await screen.findByText(/Upload the PDFs you are studying/)).toBeInTheDocument();
});

test("uploading PDFs opens the new session", async () => {
  const session = { id: 3, name: "a", documents: [], tokens_needed: 1200, reading_length: 8192, fits: true };
  const { onOpen, startSession, user } = show({ session, refused: [] });
  await user.upload(screen.getByLabelText("Choose PDFs"), [pdf("a.pdf"), pdf("b.pdf")]);
  expect(startSession).toHaveBeenCalledWith([expect.any(File), expect.any(File)]);
  expect(onOpen).toHaveBeenCalledWith(3, []);
});

test("when every file is refused, stays here and says why for each file", async () => {
  const refused = [
    { name: "scan.pdf", reason: "scanned" as const },
    { name: "locked.pdf", reason: "password" as const },
    { name: "broken.pdf", reason: "damaged" as const },
  ];
  const { onOpen, user } = show({ session: null, refused });
  await user.upload(screen.getByLabelText("Choose PDFs"), [pdf("scan.pdf")]);
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(/scan\.pdf has no readable text.*Use a PDF with selectable text/);
  expect(alert).toHaveTextContent(/locked\.pdf is password-protected.*Remove the password/);
  expect(alert).toHaveTextContent(/broken\.pdf could not be read/);
  expect(onOpen).not.toHaveBeenCalled();
});

test("a failed upload is reported and can be retried", async () => {
  const onOpen = vi.fn();
  render(<Home listSessions={async () => []} startSession={() => Promise.reject(new Error("x"))} onOpen={onOpen} />);
  await userEvent.upload(screen.getByLabelText("Choose PDFs"), [pdf("a.pdf")]);
  expect(await screen.findByRole("alert")).toHaveTextContent(/upload did not go through.*try again/i);
});
