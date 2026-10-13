import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { Passage, Report as ReportData } from "./api";
import { Report } from "./Report";

const passage: Passage = {
  document_id: 1,
  document_name: "notes.pdf",
  page: 2,
  paragraph: 1,
  line_from: 3,
  line_to: 4,
  text: "A cat sleeps sixteen hours.",
};
const short: ReportData = {
  numbers: {
    judging: {
      planted_caught: 1,
      planted_missed: 2,
      correct_confirmed: 3,
      correct_doubted: 4,
      errors: { caught: 1, missed: 2 },
      omissions: { caught: 0, missed: 0 },
      kind_matched: 1,
    },
    writing: { first_try: 5, second_try: 6, third_try: 7, answer_shown: 8, skipped: 9, disputed: 1 },
    session: { rounds: 12, completed: 10, judged: 4, planted: 3, correct: 7, not_covered: 1, not_found: 0, unreliable: 1, abandoned: 0 },
  },
  reading: [{ round_id: 3, question: "How long do cats sleep?", reasons: ["missed a planted answer"], passages: [passage] }],
  disputed: [{ round_id: 5, question: "Do dogs sleep?", passages: [passage], text: "Less than cats." }],
  enough: false,
  min_rounds: 5,
  prose: null,
  written_at: null,
};
const prose = { strengths: ["You catch changed numbers."], weaknesses: ["You doubt correct answers."], reading: ["Look at the hours."] };
const full: ReportData = { ...short, enough: true, prose, written_at: "2026-10-14T10:00:00+00:00" };

function show(report: ReportData, writeReport = vi.fn(async () => full as ReportData | { error: "unreachable" })) {
  const onShowPassage = vi.fn();
  render(
    <Report
      sessionId={7}
      getReport={async () => report}
      writeReport={writeReport}
      reportUrl={(id) => `/api/sessions/${id}/report.md`}
      onShowPassage={onShowPassage}
    />,
  );
  return { writeReport, onShowPassage, user: userEvent.setup() };
}

test("shows how the answers were judged as a two-by-two table", async () => {
  show(short);
  const table = await screen.findByRole("table", { name: "How you judged the answers" });
  const planted = within(table).getByRole("row", { name: /Planted answers/ });
  expect(within(planted).getAllByRole("cell").map((cell) => cell.textContent)).toEqual(["1", "2"]);
  const correct = within(table).getByRole("row", { name: /Correct answers/ });
  expect(within(correct).getAllByRole("cell").map((cell) => cell.textContent)).toEqual(["3", "4"]);
});

test("shows how the writing went and the facts of the session", async () => {
  show(short);
  expect(await screen.findByText("Accepted on the second try: 6")).toBeInTheDocument();
  expect(screen.getByText("Answer shown after three tries: 8")).toBeInTheDocument();
  expect(screen.getByText("12 rounds, 10 completed")).toBeInTheDocument();
  expect(screen.getByText("Questions your documents did not cover: 1")).toBeInTheDocument();
});

test("a short session says there is too little to conclude from and asks the model nothing", async () => {
  const { writeReport } = show(short);
  expect(await screen.findByText(/You judged 4 answers, which is too few to draw conclusions from/)).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Strengths" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Write again" })).not.toBeInTheDocument();
  expect(writeReport).not.toHaveBeenCalled();
});

test("writes the strengths and weaknesses by itself the first time", async () => {
  let finish!: (report: ReportData) => void;
  const { writeReport } = show({ ...short, enough: true }, vi.fn(() => new Promise<ReportData>((resolve) => (finish = resolve))));
  expect(await screen.findByText(/Writing your strengths and weaknesses/)).toHaveAttribute("role", "status");
  finish(full);
  expect(await screen.findByText("You catch changed numbers.")).toBeInTheDocument();
  expect(screen.getByText("You doubt correct answers.")).toBeInTheDocument();
  expect(writeReport).toHaveBeenCalledTimes(1);
});

test("a report already written is shown without asking the model again", async () => {
  const { writeReport } = show(full);
  expect(await screen.findByText("You catch changed numbers.")).toBeInTheDocument();
  expect(writeReport).not.toHaveBeenCalled();
});

test("a reading item says why and what to look for, and opens its passage", async () => {
  const { onShowPassage, user } = show(full);
  const reading = await screen.findByRole("region", { name: "Recommended reading" });
  expect(within(reading).getByText(/missed a planted answer/)).toBeInTheDocument();
  expect(within(reading).getByText(/Look at the hours\./)).toBeInTheDocument();
  await user.click(within(reading).getByRole("button", { name: /notes\.pdf, p\. 2/ }));
  expect(onShowPassage).toHaveBeenCalledWith(passage);
});

test("disputed rounds are listed with what the student wrote", async () => {
  show(short);
  const disputed = await screen.findByRole("region", { name: "Disputed rounds" });
  expect(within(disputed).getByText(/Do dogs sleep\?/)).toBeInTheDocument();
  expect(within(disputed).getByText(/Less than cats\./)).toBeInTheDocument();
});

test("a failed writing keeps the numbers, says what to do and can be tried again", async () => {
  const writeReport = vi.fn<() => Promise<ReportData | { error: "unreachable" }>>(async () => ({ error: "unreachable" }));
  const { user } = show({ ...short, enough: true }, writeReport);
  expect(await screen.findByRole("alert")).toHaveTextContent(/lost its connection to Ollama/);
  expect(screen.getByRole("table", { name: "How you judged the answers" })).toBeInTheDocument();
  writeReport.mockResolvedValueOnce(full);
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("You catch changed numbers.")).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

test("the report can be written again, downloaded and printed", async () => {
  const again = { ...full, prose: { ...prose, strengths: ["You are careful."] } };
  const { user } = show(full, vi.fn(async () => again));
  window.print = vi.fn();
  await user.click(await screen.findByRole("button", { name: "Write again" }));
  expect(await screen.findByText("You are careful.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Download as Markdown" })).toHaveAttribute("href", "/api/sessions/7/report.md");
  await user.click(screen.getByRole("button", { name: "Print" }));
  expect(window.print).toHaveBeenCalled();
});

test("says so when the report cannot be read", async () => {
  render(<Report sessionId={7} getReport={() => Promise.reject(new Error())} writeReport={vi.fn()} reportUrl={() => ""} onShowPassage={vi.fn()} />);
  expect(await screen.findByRole("alert")).toHaveTextContent(/could not be read/);
});
