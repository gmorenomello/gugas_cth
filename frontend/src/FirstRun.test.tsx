import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { Connection } from "./api";
import { FirstRun } from "./FirstRun";

const connection: Connection = {
  reachable: true,
  version: "0.40.2",
  supported: true,
  minimum_version: "0.40.2",
  model: "gemma4:latest",
  model_installed: false,
};
const currentStep = () => document.querySelector('[aria-current="step"]');

function show(answer: Connection, shown: Connection | null = answer) {
  const props = {
    check: vi.fn(async () => answer),
    chooseModel: vi.fn(async () => undefined),
    getModels: async () => ({ installed: [{ name: "tiny:2b", small: true }], shipped: [] }),
    downloadModel: vi.fn(async () => true),
  };
  render(<FirstRun connection={shown} {...props} />);
  return props;
}

test("step one: says what to do when Ollama cannot be reached", async () => {
  show({ ...connection, reachable: false, version: null, supported: false }, null);
  expect(currentStep()).toHaveTextContent("Connect to Ollama");
  expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach Ollama.*Start Ollama/);
  expect(screen.getByText(/On Linux, Ollama must also accept connections from Docker/)).toBeInTheDocument();
});

test("an Ollama that is too old blocks with both versions and no way around", async () => {
  const old = { ...connection, version: "0.12.7", supported: false };
  show(old, old);
  expect(await screen.findByRole("alert")).toHaveTextContent(/Ollama 0\.12\.7 is too old.*needs Ollama 0\.40\.2/);
  expect(screen.queryByRole("combobox", { name: "Model" })).not.toBeInTheDocument();
});

test("step two: with no usable model, choosing one saves it and checks again", async () => {
  const { chooseModel, check } = show(connection);
  expect(currentStep()).toHaveTextContent("Choose a model");
  expect(screen.getByText(/gemma4:latest is not installed/)).toBeInTheDocument();
  await userEvent.selectOptions(await screen.findByRole("combobox", { name: "Model" }), "tiny:2b");
  expect(chooseModel).toHaveBeenCalledWith("tiny:2b");
  expect(check).toHaveBeenCalled();
});
