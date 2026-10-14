import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { AskFailure, Round } from "./api";
import { RoundPanel } from "./RoundPanel";

// A planted answer the student caught: the round now waits for the paraphrase.
const writing: Round = {
  id: 7,
  question: "How long do cats sleep?",
  mode: "full text",
  answer: "Six hours.",
  outcome: null,
  verdict: "wrong",
  planted: true,
  feedback: "Well caught: this answer was planted.",
  tries: [],
  correct_answer: null,
  key_points: null,
  citation: [],
};
const rejected: Round = {
  ...writing,
  tries: [{ text: "They sleep.", feedback: "Your answer is incomplete. Read the highlighted passage again." }],
};
const revealed = { correct_answer: "Sixteen hours.", key_points: [{ text: "A cat sleeps sixteen hours.", label: null }] };

type Options = {
  round?: Round;
  tryParaphrase?: (id: number, text: string) => Promise<Round | AskFailure>;
  endRound?: (id: number, outcome: "skipped" | "disputed") => Promise<Round>;
};

async function open({ round = writing, tryParaphrase = async () => rejected, endRound = async () => round }: Options = {}) {
  const props = {
    ask: vi.fn(),
    judge: vi.fn(),
    cancel: vi.fn(),
    onShowPassage: vi.fn(),
    onRound: vi.fn(),
    tryParaphrase: vi.fn(tryParaphrase),
    endRound: vi.fn(endRound),
  };
  const user = userEvent.setup();
  render(<RoundPanel earlier={[round]} {...props} />);
  await user.click(screen.getByRole("button", { name: /^1\./ }));
  return { ...props, user };
}
const box = () => screen.getByRole("textbox", { name: "The answer, in your own words" });
const check = () => screen.getByRole("button", { name: "Check my answer" });

test("a rejected try shows its feedback, keeps the text and counts", async () => {
  const { user, tryParaphrase, onRound } = await open();
  expect(document.querySelector('[aria-current="step"]')).toHaveTextContent("Read and write");
  expect(screen.getByText("Try 1 of 3")).toBeInTheDocument();
  expect(check()).toBeDisabled();
  expect(screen.queryByRole("button", { name: "I think my answer was right" })).not.toBeInTheDocument();
  await user.type(box(), "They sleep.");
  await user.click(check());
  expect(tryParaphrase).toHaveBeenCalledWith(7, "They sleep.");
  expect(await screen.findByText(/Your answer is incomplete/)).toBeInTheDocument();
  expect(screen.getByText("Try 2 of 3")).toBeInTheDocument();
  expect(box()).toHaveValue("They sleep.");
  expect(onRound).toHaveBeenLastCalledWith(rejected);
  expect(screen.getByRole("button", { name: "I think my answer was right" })).toBeInTheDocument();
});

test("Ctrl+Enter checks the answer, and a reopened round starts from the last try", async () => {
  const { user, tryParaphrase } = await open({ round: rejected });
  expect(box()).toHaveValue("They sleep.");
  await user.type(box(), " A lot.{Control>}{Enter}{/Control}");
  expect(tryParaphrase).toHaveBeenCalledWith(7, "They sleep. A lot.");
});

test("an accepted paraphrase ends the round with the correct answer and its key points", async () => {
  const accepted: Round = {
    ...writing,
    outcome: "accepted",
    tries: [{ text: "Two thirds of the day.", feedback: "Accepted: that is correct, and in your own words." }],
    correct_answer: "Sixteen hours.",
    key_points: [{ text: "A cat sleeps sixteen hours.", label: "covered" }],
  };
  const { user } = await open({ tryParaphrase: async () => accepted });
  await user.type(box(), "Two thirds of the day.");
  await user.click(check());
  expect(await screen.findByText(/Accepted: that is correct/)).toBeInTheDocument();
  expect(document.querySelector('[aria-current="step"]')).toHaveTextContent("Done");
  expect(screen.getByText("Sixteen hours.")).toBeInTheDocument();
  expect(within(screen.getByRole("list", { name: "Key points" })).getByRole("listitem")).toHaveTextContent(
    /Covered.*A cat sleeps sixteen hours\./,
  );
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Next question" })).toBeInTheDocument();
});

test("after the third failed try the answer is shown with what was missed", async () => {
  const shown: Round = {
    ...rejected,
    outcome: "answer shown",
    correct_answer: "Sixteen hours.",
    key_points: [{ text: "A cat sleeps sixteen hours.", label: "missing" }],
  };
  await open({ round: shown });
  expect(screen.getByRole("list", { name: "Key points" })).toHaveTextContent(/Missed.*A cat sleeps sixteen hours\./);
});

test("“Show me the answer” skips the round", async () => {
  const skipped: Round = { ...writing, outcome: "skipped", ...revealed };
  const { user, endRound, onRound } = await open({ endRound: async () => skipped });
  await user.click(screen.getByRole("button", { name: "Show me the answer" }));
  expect(endRound).toHaveBeenCalledWith(7, "skipped");
  expect(await screen.findByText("Sixteen hours.")).toBeInTheDocument();
  expect(screen.getByText(/You asked to see the answer/)).toBeInTheDocument();
  expect(onRound).toHaveBeenLastCalledWith(skipped);
});

test("“I think my answer was right” disputes the rejection", async () => {
  const disputed: Round = { ...rejected, outcome: "disputed", ...revealed };
  const { user, endRound } = await open({ round: rejected, endRound: async () => disputed });
  await user.click(screen.getByRole("button", { name: "I think my answer was right" }));
  expect(endRound).toHaveBeenCalledWith(7, "disputed");
  expect(await screen.findByText(/recorded as disputed/)).toBeInTheDocument();
  expect(screen.getByText(/They sleep\./)).toBeInTheDocument(); // the student's text stays visible
});

test("a failure while checking keeps the text and does not use up a try", async () => {
  const results: (Round | AskFailure)[] = [{ error: "unreachable" }, rejected];
  const { user } = await open({ tryParaphrase: async () => results.shift()! });
  await user.type(box(), "They sleep.");
  await user.click(check());
  expect(await screen.findByRole("alert")).toHaveTextContent(/lost its connection to Ollama/);
  expect(box()).toHaveValue("They sleep.");
  expect(screen.getByText("Try 1 of 3")).toBeInTheDocument();
  await user.click(check());
  expect(await screen.findByText("Try 2 of 3")).toBeInTheDocument();
});

test("a request that never reaches the app is reported too", async () => {
  const { user } = await open({ tryParaphrase: () => Promise.reject(new Error("network")) });
  await user.type(box(), "They sleep.");
  await user.click(check());
  expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach its own service/);
});
