import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { AskResult, AskStatus, Passage, Round, Verdict } from "./api";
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
  mode: "full text",
  answer: "Sixteen hours.",
  outcome: null,
  verdict: null,
  planted: null,
  feedback: null,
  tries: [],
  correct_answer: null,
  key_points: null,
  citation: [passage, { ...passage, page: 9, paragraph: 2, line_from: 3, line_to: 3 }],
};

const confirmed: Round = {
  ...answered,
  verdict: "correct",
  planted: false,
  outcome: "confirmed",
  feedback: "You were right: this answer is correct.",
};
const caught: Round = {
  ...answered,
  verdict: "wrong",
  planted: true,
  feedback: "Well caught: this answer was planted. Read the highlighted passage and write the correct answer in your own words.",
};
const currentStep = () => document.querySelector('[aria-current="step"]');

type Ask = (question: string, requestId: string, onStatus: (s: AskStatus) => void) => Promise<AskResult>;

function show(ask: Ask, earlier: Round[] = [], judge: (id: number, verdict: Verdict) => Promise<Round> = async () => confirmed) {
  const props = {
    ask: vi.fn(ask),
    judge: vi.fn(judge),
    tryParaphrase: vi.fn(),
    endRound: vi.fn(),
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
  wait.status("searching");
  expect(screen.getByRole("status")).toHaveTextContent("Searching your documents");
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

test("an answer must be judged: choose a verdict, then confirm it", async () => {
  const { user, judge, onRound } = show(async () => ({ round: answered }));
  expect(currentStep()).toHaveTextContent("Ask");
  await type(user, "Q{Control>}{Enter}{/Control}");
  const confirm = await screen.findByRole("button", { name: "Confirm" });
  expect(currentStep()).toHaveTextContent("Judge");
  expect(confirm).toBeDisabled();
  expect(screen.queryByRole("button", { name: "Next question" })).not.toBeInTheDocument();
  expect(screen.getAllByRole("radio").map((radio) => radio.getAttribute("value"))).toEqual([
    "correct",
    "wrong",
    "incomplete",
    "irrelevant",
  ]);
  await user.click(screen.getByRole("radio", { name: /Wrong/ }));
  await user.click(screen.getByRole("radio", { name: /Correct/ })); // changing your mind is free until Confirm
  expect(judge).not.toHaveBeenCalled();
  await user.click(confirm);
  expect(judge).toHaveBeenCalledWith(1, "correct");
  expect(await screen.findByText("You were right: this answer is correct.")).toBeInTheDocument();
  expect(onRound).toHaveBeenLastCalledWith(confirmed);
  expect(currentStep()).toHaveTextContent("Done");
  // the verdict is final once the feedback is shown
  expect(screen.queryByRole("radio")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Next question" }));
  expect(screen.getByRole("textbox", { name: "Your question" })).toHaveValue("");
});

test("keys 1 to 4 choose a verdict and Enter confirms it", async () => {
  const { user, judge } = show(async () => ({ round: answered }), [], async () => caught);
  await type(user, "Q{Control>}{Enter}{/Control}");
  await screen.findByRole("button", { name: "Confirm" });
  await user.keyboard("{Enter}"); // nothing chosen yet
  expect(judge).not.toHaveBeenCalled();
  await user.keyboard("3");
  expect(screen.getByRole("radio", { name: /Incomplete/ })).toBeChecked();
  await user.keyboard("2");
  expect(screen.getByRole("radio", { name: /Wrong/ })).toBeChecked();
  await user.keyboard("{Enter}");
  expect(judge).toHaveBeenCalledWith(1, "wrong");
  expect(await screen.findByText(/Well caught: this answer was planted/)).toBeInTheDocument();
  expect(currentStep()).toHaveTextContent("Read and write");
});

test("a verdict that could not be saved says so and keeps the choice", async () => {
  let calls = 0;
  const { user } = show(async () => ({ round: answered }), [], async () => {
    if (calls++ === 0) throw new Error("network");
    return confirmed;
  });
  await type(user, "Q{Control>}{Enter}{/Control}");
  await user.click(await screen.findByRole("radio", { name: /Correct/ }));
  await user.click(screen.getByRole("button", { name: "Confirm" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/verdict was not saved.*try again/i);
  expect(screen.getByRole("radio", { name: /Correct/ })).toBeChecked();
  await user.click(screen.getByRole("button", { name: "Confirm" }));
  expect(await screen.findByText("You were right: this answer is correct.")).toBeInTheDocument();
});

test.each([
  ["not covered" as const, /Your documents do not cover this/],
  ["unreliable" as const, /could not find this reliably/],
  ["not found" as const, /could not find this in the parts of your documents I searched/],
])("a question that ends as %s says so plainly", async (outcome, message) => {
  const round = { ...answered, answer: null, citation: [], outcome };
  const { user } = show(async () => ({ round }));
  await type(user, "Q{Control>}{Enter}{/Control}");
  expect(await screen.findByText(message)).toBeInTheDocument();
  // nothing to judge
  expect(screen.queryByRole("radio")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Next question" })).toBeInTheDocument();
});

test.each<[AskResult, RegExp]>([
  [{ error: "unreachable" }, /lost its connection to Ollama.*Check that Ollama is running/],
  [{ error: "unusable_reply" }, /unusable reply.*choose a stronger model/],
  [{ error: "model_missing", model: "gemma4" }, /gemma4 is not installed.*Open Settings.*session stays/],
  [{ error: "too_long", needed: 27000, reading_length: 8192 }, /about 27,000 tokens.*reading length is 8,192/],
  [{ error: "cannot_save" }, /could not save to its disk.*Free some disk space/],
])("a failure says what happened and what to do, keeps the question, and offers a retry", async (failure, message) => {
  const results: AskResult[] = [failure, { round: answered }];
  const { user, ask } = show(async () => results.shift()!);
  await type(user, "How long?{Control>}{Enter}{/Control}");
  expect(await screen.findByRole("alert")).toHaveTextContent(message);
  expect(screen.getByRole("textbox", { name: "Your question" })).toHaveValue("How long?");
  await user.click(screen.getByRole("button", { name: "Try again" }));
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
  render(<RoundPanel earlier={[]} ask={wait.ask} judge={vi.fn()} tryParaphrase={vi.fn()} endRound={vi.fn()} cancel={cancel} onShowPassage={vi.fn()} onRound={onRound} />);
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

test("earlier questions are listed with where they stand, and can be reopened", async () => {
  const notCovered: Round = { ...answered, id: 3, question: "Who won?", answer: null, citation: [], outcome: "not covered" };
  const { user, onShowPassage } = show(async () => ({ round: answered }), [answered, { ...confirmed, id: 2 }, notCovered]);
  const [waiting, done, uncovered] = screen.getAllByRole("button", { name: /^\d\./ });
  expect(waiting).toHaveTextContent("to judge");
  expect(done).toHaveTextContent("confirmed");
  expect(uncovered).toHaveTextContent("not covered");
  await user.click(waiting); // an unjudged round reopens at the Judge step
  expect(screen.getByText("Sixteen hours.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Confirm" })).toBeInTheDocument();
  expect(onShowPassage).toHaveBeenCalledWith(passage);
  await user.click(done); // a judged one shows its feedback
  expect(screen.getByText("You were right: this answer is correct.")).toBeInTheDocument();
});

test("a closed session is a read-only replay: no question box, every round with how it ended", async () => {
  const abandoned: Round = { ...answered, id: 4, question: "Left open?", outcome: "abandoned", planted: true, correct_answer: "Sixteen hours.", key_points: [{ text: "A cat sleeps sixteen hours.", label: null }] };
  const props = { ask: vi.fn(), judge: vi.fn(), tryParaphrase: vi.fn(), endRound: vi.fn(), cancel: vi.fn(), onShowPassage: vi.fn(), onRound: vi.fn() };
  render(<RoundPanel readOnly earlier={[confirmed, abandoned]} {...props} />);
  const user = userEvent.setup();
  expect(screen.queryByRole("textbox", { name: "Your question" })).not.toBeInTheDocument();
  expect(screen.getByText(/Choose a question/)).toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: /Left open\?/ }));
  expect(screen.getByText(/not finished when the session was closed.*was planted/)).toBeInTheDocument();
  expect(screen.queryByRole("radio")).not.toBeInTheDocument(); // nothing can be judged any more
  expect(screen.getByText("The correct answer")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Next question" })).not.toBeInTheDocument();
  expect(props.onShowPassage).toHaveBeenCalledWith(passage);
});
