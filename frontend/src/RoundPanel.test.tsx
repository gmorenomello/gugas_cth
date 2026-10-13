import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { AskResult, AskStatus, Passage, Round } from "./api";
import { RoundPanel } from "./RoundPanel";

const passage: Passage = {
  document_id: 1,
  document_name: "notes.pdf",
  page: 4,
  paragraph: 7,
  line_from: 57,
  line_to: 58,
  text: "A cat sleeps sixteen hours.",
};
const answered: Round = {
  id: 1,
  question: "How long do cats sleep?",
  answer: "Sixteen hours.",
  outcome: null,
  citation: [passage, { ...passage, page: 9, paragraph: 2, line_from: 3, line_to: 3 }],
};

type Ask = (question: string, requestId: string, onStatus: (s: AskStatus) => void) => Promise<AskResult>;

function show(ask: Ask, earlier: Round[] = []) {
  const props = {
    ask: vi.fn(ask),
    cancel: vi.fn(async () => undefined),
    onShowPassage: vi.fn(),
    onRound: vi.fn(),
  };
  render(<RoundPanel earlier={earlier} {...props} />);
  return { ...props, user: userEvent.setup() };
}

const type = (user: ReturnType<typeof userEvent.setup>, text: string) =>
  user.type(screen.getByRole("textbox", { name: "Your question" }), text);

/** An ask that waits until the test lets it finish. */
function pending() {
  let finish!: (result: AskResult) => void;
  let status!: (s: AskStatus) => void;
  const ask: Ask = (_question, _id, onStatus) => {
    status = onStatus;
    return new Promise((resolve) => (finish = resolve));
  };
  return { ask, finish: (r: AskResult) => act(() => finish(r)), status: (s: AskStatus) => act(() => status(s)) };
}

test("asking shows each step, then the answer with its citation, and shows the first passage", async () => {
  const wait = pending();
  const { user, onShowPassage, onRound } = show(wait.ask);
  expect(screen.getByRole("button", { name: "Ask" })).toBeDisabled();
  await type(user, "How long do cats sleep?");
  await user.click(screen.getByRole("button", { name: "Ask" }));
  wait.status("finding");
  expect(screen.getByRole("status")).toHaveTextContent("Finding the passage");
  wait.status("checking");
  expect(screen.getByRole("status")).toHaveTextContent("Checking that the passage supports the answer");
  await wait.finish({ round: answered });
  expect(screen.getByText("Sixteen hours.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "notes.pdf, p. 4, para 7, lines 57–58" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "notes.pdf, p. 9, para 2, line 3" })).toBeInTheDocument();
  expect(onShowPassage).toHaveBeenCalledWith(passage);
  expect(onRound).toHaveBeenCalledWith(answered);
});

test("Ctrl+Enter asks the question", async () => {
  const { user, ask } = show(async () => ({ round: answered }));
  await type(user, "Why?{Control>}{Enter}{/Control}");
  expect(ask).toHaveBeenCalledWith("Why?", expect.any(String), expect.any(Function));
});

test("choosing a citation shows that passage", async () => {
  const { user, onShowPassage } = show(async () => ({ round: answered }));
  await type(user, "Q{Control>}{Enter}{/Control}");
  await user.click(await screen.findByRole("button", { name: /p\. 9/ }));
  expect(onShowPassage).toHaveBeenLastCalledWith(answered.citation[1]);
});

test("after an answer, the next question starts from an empty box", async () => {
  const { user } = show(async () => ({ round: answered }));
  await type(user, "Q{Control>}{Enter}{/Control}");
  await user.click(await screen.findByRole("button", { name: "Next question" }));
  expect(screen.getByRole("textbox", { name: "Your question" })).toHaveValue("");
});

test.each([
  ["not covered" as const, /Your documents do not cover this/],
  ["unreliable" as const, /could not find this reliably/],
])("a question that ends as %s says so plainly", async (outcome, message) => {
  const round = { ...answered, answer: null, citation: [], outcome };
  const { user } = show(async () => ({ round }));
  await type(user, "Q{Control>}{Enter}{/Control}");
  expect(await screen.findByText(message)).toBeInTheDocument();
});

test.each<[AskResult, RegExp]>([
  [{ error: "unreachable" }, /lost its connection to Ollama.*Check that Ollama is running/],
  [{ error: "unusable_reply" }, /unusable reply.*choose a stronger model/],
  [{ error: "model_missing", model: "gemma4" }, /gemma4 is not installed.*ollama pull gemma4/],
  [{ error: "too_long", needed: 27000, reading_length: 8192 }, /about 27,000 tokens.*reading length is 8,192/],
])("a failure says what happened and what to do, and keeps the question", async (failure, message) => {
  const results: AskResult[] = [failure, { round: answered }];
  const { user, ask } = show(async () => results.shift()!);
  await type(user, "How long?{Control>}{Enter}{/Control}");
  expect(await screen.findByRole("alert")).toHaveTextContent(message);
  expect(screen.getByRole("textbox", { name: "Your question" })).toHaveValue("How long?");
  await user.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText("Sixteen hours.")).toBeInTheDocument();
  expect(ask).toHaveBeenCalledTimes(2);
});

test("a request that never reaches the app is reported too", async () => {
  const { user } = show(() => Promise.reject(new Error("network")));
  await type(user, "Q{Control>}{Enter}{/Control}");
  expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach its own service/);
});

test("after 20 seconds it says this can take a while and offers Cancel, which keeps the question", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const wait = pending();
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
  const cancel = vi.fn(async () => undefined);
  const onRound = vi.fn();
  render(<RoundPanel earlier={[]} ask={wait.ask} cancel={cancel} onShowPassage={vi.fn()} onRound={onRound} />);
  await type(user, "Slow one{Control>}{Enter}{/Control}");
  expect(screen.queryByRole("button", { name: "Cancel" })).not.toBeInTheDocument();
  act(() => vi.advanceTimersByTime(20_000));
  expect(screen.getByRole("status")).toHaveTextContent("This can take a minute on a local model");
  await user.click(screen.getByRole("button", { name: "Cancel" }));
  expect(cancel).toHaveBeenCalledWith(expect.any(String));
  expect(screen.getByRole("textbox", { name: "Your question" })).toHaveValue("Slow one");
  await wait.finish({ round: answered }); // the late answer is ignored
  expect(onRound).not.toHaveBeenCalled();
  expect(screen.queryByText("Sixteen hours.")).not.toBeInTheDocument();
  vi.useRealTimers();
});

test("earlier questions are listed and can be reopened", async () => {
  const { user, onShowPassage } = show(async () => ({ round: answered }), [answered]);
  await user.click(screen.getByRole("button", { name: /How long do cats sleep\?/ }));
  expect(screen.getByText("Sixteen hours.")).toBeInTheDocument();
  expect(onShowPassage).toHaveBeenCalledWith(passage);
});
