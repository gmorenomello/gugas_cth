import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { ConnectionStatus, type Connection } from "./ConnectionStatus";

const connection = (over: Partial<Connection>): Connection => ({
  reachable: true,
  version: "0.40.2",
  supported: true,
  minimum_version: "0.40.2",
  model: "gemma4:latest",
  model_installed: true,
  ...over,
});

test("says it is connected and shows the Ollama version", async () => {
  render(<ConnectionStatus load={async () => connection({})} />);
  expect(await screen.findByText(/Connected to Ollama 0\.40\.2/)).toBeInTheDocument();
});

test("when Ollama is unreachable, says what to do and retries on request", async () => {
  const answers = [connection({ reachable: false, version: null, supported: false }), connection({})];
  render(<ConnectionStatus load={async () => answers.shift()!} />);
  expect(await screen.findByText(/cannot reach Ollama/)).toBeInTheDocument();
  expect(screen.getByText(/Start Ollama on this computer/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText(/Connected to Ollama/)).toBeInTheDocument();
});

test("an Ollama that is too old is blocked, naming both versions", async () => {
  render(<ConnectionStatus load={async () => connection({ version: "0.12.7", supported: false })} />);
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("0.12.7");
  expect(alert).toHaveTextContent("0.40.2");
  expect(alert).toHaveTextContent(/Update Ollama/);
});

test("a failed request is treated as unreachable, not as a crash", async () => {
  render(<ConnectionStatus load={async () => Promise.reject(new Error("network"))} />);
  expect(await screen.findByText(/cannot reach/)).toBeInTheDocument();
});
