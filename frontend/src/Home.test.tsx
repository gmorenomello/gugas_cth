import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { CannotSave, type Api, type Session, type SessionSummary, type Started } from "./api";
import { Home } from "./Home";

const pdf = (name: string) => new File(["%PDF"], name, { type: "application/pdf" });
const old: SessionSummary = {
  id: 7,
  name: "Old notes",
  created_at: "2026-10-12 10:00:00",
  documents: ["old.pdf", "more.pdf"],
  rounds: 3,
  closed: true,
};
const session: Session = {
  id: 3,
  name: "a",
  documents: [{ id: 1, name: "a.pdf", page_count: 2, uncitable_pages: [] }],
  tokens_needed: 1200,
  reading_length: 8192,
  fits: true,
  closed: false,
};

function show(started: Started | Api["startSession"], sessions = [old]) {
  const onOpen = vi.fn();
  const startSession = vi.fn(typeof started === "function" ? started : async () => started);
  render(
    <Home
      listSessions={async () => sessions}
      startSession={startSession}
      getSettings={async () => ({ share_correct: 60 }) as never}
      onOpen={onOpen}
    />,
  );
  return { onOpen, startSession, user: userEvent.setup() };
}

async function choose(user: ReturnType<typeof userEvent.setup>, ...files: File[]) {
  await user.click(screen.getByRole("button", { name: "New session" }));
  await user.upload(screen.getByLabelText("Choose PDFs"), files);
}

test("lists sessions with their documents, date, rounds and state, and opens the one chosen", async () => {
  const { onOpen, user } = show({ session: null, refused: [] });
  const row = await screen.findByRole("button", { name: /Old notes/ });
  expect(row).toHaveTextContent("old.pdf, more.pdf");
  expect(row).toHaveTextContent("2026-10-12");
  expect(row).toHaveTextContent("3 rounds");
  expect(row).toHaveTextContent("Closed");
  await user.click(row);
  expect(onOpen).toHaveBeenCalledWith(7);
});

test("explains the idea when there are no sessions yet", async () => {
  show({ session: null, refused: [] }, []);
  expect(await screen.findByText(/some of the answers are wrong on purpose/i)).toBeInTheDocument();
});

test("a new session is named after its first document, and the name can be changed", async () => {
  const { startSession, user } = show({ session, refused: [] });
  await choose(user, pdf("Biology notes.pdf"), pdf("b.pdf"));
  expect(screen.getByText("Biology notes.pdf")).toBeInTheDocument();
  const name = screen.getByRole("textbox", { name: "Session name" });
  expect(name).toHaveValue("Biology notes");
  await user.clear(name);
  await user.type(name, "Exam prep");
  await user.click(screen.getByRole("button", { name: "Start session" }));
  expect(startSession).toHaveBeenCalledWith(
    [expect.any(File), expect.any(File)],
    { name: "Exam prep", shareCorrect: null },
    expect.any(Function),
  );
});

test("PDFs can be dropped instead of chosen", async () => {
  const { user } = show({ session, refused: [] });
  await user.click(screen.getByRole("button", { name: "New session" }));
  fireEvent.drop(screen.getByText(/Drop your PDFs here/), { dataTransfer: { files: [pdf("dropped.pdf")] } });
  expect(screen.getByRole("textbox", { name: "Session name" })).toHaveValue("dropped");
});

test("the share of correct answers can be set for this one session", async () => {
  const { startSession, user } = show({ session, refused: [] });
  await choose(user, pdf("a.pdf"));
  const share = screen.getByRole("slider", { name: "Share of correct answers" });
  expect(share).toHaveValue("60"); // starts at the setting
  fireEvent.change(share, { target: { value: 80 } });
  await user.click(screen.getByRole("button", { name: "Start session" }));
  expect(startSession.mock.calls[0][1]).toEqual({ name: "a", shareCorrect: 80 });
});

test("shows each document being prepared, then what the session needs, then opens it", async () => {
  let finish!: (started: Started) => void;
  const { onOpen, user } = show(async (_files, _options, onProgress) => {
    onProgress({ document: "a.pdf", status: "ready" });
    onProgress({ document: "scan.pdf", status: "reading" });
    return new Promise<Started>((resolve) => (finish = resolve));
  });
  await choose(user, pdf("a.pdf"), pdf("scan.pdf"));
  await user.click(screen.getByRole("button", { name: "Start session" }));
  const progress = await screen.findByRole("list", { name: "Your documents" });
  expect(within(progress).getByText(/a\.pdf/).closest("li")).toHaveTextContent("Ready");
  expect(within(progress).getByText(/scan\.pdf/).closest("li")).toHaveTextContent("Reading…");

  finish({ session, refused: [{ name: "scan.pdf", reason: "scanned" }] });
  expect(await screen.findByText(/need about 1,200 tokens.*reads the full text/)).toBeInTheDocument();
  expect(screen.getByText(/scan\.pdf has no readable text/)).toBeInTheDocument();
  expect(onOpen).not.toHaveBeenCalled(); // the student reads this first
  await user.click(screen.getByRole("button", { name: "Open session" }));
  expect(onOpen).toHaveBeenCalledWith(3);
});

test("says the session will search when the documents are too long for the reading length", async () => {
  const { user } = show({ session: { ...session, tokens_needed: 27000, fits: false }, refused: [] });
  await choose(user, pdf("a.pdf"));
  await user.click(screen.getByRole("button", { name: "Start session" }));
  expect(
    await screen.findByText(/about 27,000 tokens.*more than the reading length of 8,192.*searches.*Settings/),
  ).toBeInTheDocument();
});

test("when every file is refused, says why for each and lets the student choose again", async () => {
  const refused = [
    { name: "scan.pdf", reason: "scanned" as const },
    { name: "locked.pdf", reason: "password" as const },
    { name: "broken.pdf", reason: "damaged" as const },
  ];
  const { onOpen, user } = show({ session: null, refused });
  await choose(user, pdf("scan.pdf"));
  await user.click(screen.getByRole("button", { name: "Start session" }));
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(/scan\.pdf has no readable text.*Use a PDF with selectable text/);
  expect(alert).toHaveTextContent(/locked\.pdf is password-protected.*Remove the password/);
  expect(alert).toHaveTextContent(/broken\.pdf could not be read/);
  expect(screen.queryByRole("button", { name: "Open session" })).not.toBeInTheDocument();
  expect(screen.getByLabelText("Choose PDFs")).toBeInTheDocument();
  expect(onOpen).not.toHaveBeenCalled();
});

test.each([
  [new Error("x"), /upload did not go through.*try again/i],
  [new CannotSave(), /could not save to its disk/],
])("a failed start is reported and the chosen files are kept", async (error, message) => {
  const { user } = show(() => Promise.reject(error));
  await choose(user, pdf("a.pdf"));
  await user.click(screen.getByRole("button", { name: "Start session" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(message);
  expect(screen.getByRole("textbox", { name: "Session name" })).toHaveValue("a");
});

test("a new session can be cancelled before it starts", async () => {
  const { startSession, user } = show({ session, refused: [] });
  await choose(user, pdf("a.pdf"));
  await user.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("textbox", { name: "Session name" })).not.toBeInTheDocument();
  expect(startSession).not.toHaveBeenCalled();
});
