import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { Api, Models as ModelList, Settings as Values } from "./api";
import { Models } from "./Models";
import { Settings } from "./Settings";

const values: Values = {
  model: "gemma4:latest",
  reading_length: 8192,
  share_correct: 60,
  own_words_threshold: 50,
  answer_prompt: "Answer in one or two sentences.",
  address: "http://localhost:11434",
  api_key: "",
  answer_prompt_default: "Answer in one or two sentences.",
  answer_prompt_fixed: "You answer using ONLY the document.",
  report_prompt: "Be direct and encouraging.",
  report_prompt_default: "Be direct and encouraging.",
  report_prompt_fixed: "You write the end-of-session report.",
  prompt_limit: 2000,
  off_machine: false,
};
const models: ModelList = {
  installed: [
    { name: "gemma4:latest", context_length: 131072, small: false },
    { name: "tiny:2b", context_length: 8192, small: true },
  ],
  shipped: [
    { name: "gemma4:latest", label: "Gemma 4 (8B)", size: "about 9.6 GB", note: "Tested." },
    { name: "big:30b", label: "Big (30B)", size: "about 19 GB", note: "Slower." },
  ],
};

function show(over: Partial<Values> = {}) {
  const api = {
    getSettings: vi.fn(async () => ({ ...values, ...over })),
    saveSettings: vi.fn(async (changes) => ({ ...values, ...over, ...changes })),
    resetSettings: vi.fn(async () => values),
    getModels: vi.fn(async () => models),
    downloadModel: vi.fn(async () => true),
    getConnection: async () => ({
      reachable: true,
      version: "0.40.2",
      supported: true,
      minimum_version: "0.40.2",
      model: "gemma4:latest",
      model_installed: true,
    }),
  };
  const onClose = vi.fn();
  render(<Settings api={api} onClose={onClose} />);
  return { api, onClose, user: userEvent.setup() };
}

test("has the four sections, with the live connection status", async () => {
  show();
  for (const name of ["Connection", "Models", "Study", "Prompts"]) {
    expect(await screen.findByRole("heading", { name })).toBeInTheDocument();
  }
  expect(await screen.findByText("Connected to Ollama 0.40.2.")).toBeInTheDocument();
});

test("saves only what was changed, and says which changes wait for a new session", async () => {
  const { api, user } = show();
  const share = await screen.findByRole("slider", { name: "Share of correct answers" });
  expect(screen.getByText("Share of correct answers: 60%")).toBeInTheDocument();
  expect(screen.getAllByText(/new sessions/i).length).toBeGreaterThan(0);
  fireEvent.change(share, { target: { value: 80 } });
  await user.selectOptions(await screen.findByRole("combobox", { name: "Model" }), "tiny:2b");
  await user.click(screen.getByRole("button", { name: "Save" }));
  expect(api.saveSettings).toHaveBeenCalledWith({ share_correct: 80, model: "tiny:2b" });
  expect(await screen.findByText("Saved.")).toBeInTheDocument();
});

test("warns about a small model and shows how much the chosen model can read", async () => {
  const { user } = show();
  await user.selectOptions(await screen.findByRole("combobox", { name: "Model" }), "tiny:2b");
  expect(screen.getByText(/smaller than the models CT_Harness was tested with/)).toBeInTheDocument();
  expect(screen.getByRole("spinbutton", { name: "Reading length" })).toHaveAccessibleDescription(
    /tiny:2b can read up to 8,192 tokens/,
  );
});

test("the prompt shows what the system always adds, has a limit, and can be restored", async () => {
  const { api, user } = show({ answer_prompt: "Like a pirate." });
  const prompt = await screen.findByRole("textbox", { name: "How answers are written" });
  expect(prompt).toHaveValue("Like a pirate.");
  expect(prompt).toHaveAttribute("maxlength", "2000");
  expect(screen.getByText("You answer using ONLY the document.")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Restore default: How answers are written" }));
  expect(prompt).toHaveValue("Answer in one or two sentences.");
  await user.click(screen.getByRole("button", { name: "Save" }));
  expect(api.saveSettings).toHaveBeenCalledWith({ answer_prompt: "Answer in one or two sentences." });
});

test("says that documents leave this computer when the address is elsewhere", async () => {
  show({ address: "http://lab.example:11434", off_machine: true });
  expect(await screen.findByText(/documents and questions are sent to lab\.example/)).toBeInTheDocument();
});

test("a setting that cannot be saved is reported and the changes are kept", async () => {
  const { api, user } = show();
  api.saveSettings.mockRejectedValueOnce(new Error("HTTP 422"));
  const address = await screen.findByRole("textbox", { name: "Ollama address" });
  await user.clear(address);
  await user.type(address, "nonsense");
  await user.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByText(/not saved.*Check the values/)).toBeInTheDocument();
  expect(address).toHaveValue("nonsense");
});

test("reset asks first, and does not touch sessions", async () => {
  const { api, user } = show({ share_correct: 5 });
  await user.click(await screen.findByRole("button", { name: "Reset all settings" }));
  const dialog = screen.getByRole("dialog", { name: "Reset all settings?" });
  expect(dialog).toHaveTextContent(/sessions are not touched/);
  expect(api.resetSettings).not.toHaveBeenCalled();
  await user.click(within(dialog).getByRole("button", { name: "Reset" }));
  expect(api.resetSettings).toHaveBeenCalled();
  expect(await screen.findByText("Share of correct answers: 60%")).toBeInTheDocument();
});

function showModels(downloadModel: Api["downloadModel"] = vi.fn(async () => true), list = models) {
  const onChoose = vi.fn();
  render(<Models getModels={async () => list} downloadModel={downloadModel} model="gone:1b" onChoose={onChoose} />);
  return { onChoose, downloadModel, user: userEvent.setup() };
}

test("a chosen model that is not installed is marked as such", async () => {
  showModels();
  expect(await screen.findByRole("option", { name: "gone:1b (not installed)" })).toBeInTheDocument();
});

test("offers the suggested models that are not installed, with their size, and chooses one once downloaded", async () => {
  const downloadModel = vi.fn(async (_name: string, onProgress: (d: { status: string; percent: number | null }) => void) => {
    onProgress({ status: "pulling", percent: 40 });
    return true;
  });
  const { onChoose, user } = showModels(downloadModel);
  expect(await screen.findByText(/Big \(30B\).*about 19 GB/)).toBeInTheDocument();
  expect(screen.queryByText(/Gemma 4 \(8B\)/)).not.toBeInTheDocument(); // already installed
  await user.click(screen.getByRole("button", { name: "Download Big (30B)" }));
  expect(downloadModel).toHaveBeenCalledWith("big:30b", expect.any(Function));
  expect(onChoose).toHaveBeenCalledWith("big:30b");
});

test("any model can be downloaded by name, with its progress shown", async () => {
  let finish!: (installed: boolean) => void;
  const downloadModel = vi.fn((_name: string, onProgress: (d: { status: string; percent: number | null }) => void) => {
    onProgress({ status: "pulling", percent: 40 });
    return new Promise<boolean>((resolve) => (finish = resolve));
  });
  const { user } = showModels(downloadModel);
  await user.type(await screen.findByRole("textbox", { name: "Or type a model name" }), "qwen3.5:8b");
  await user.click(screen.getByRole("button", { name: "Download" }));
  expect(await screen.findByRole("progressbar", { name: "Downloading qwen3.5:8b" })).toHaveAttribute(
    "aria-valuenow",
    "40",
  );
  finish(true);
});

test("a failed download says what to check and can be retried", async () => {
  const downloadModel = vi.fn(async () => false);
  const { onChoose, user } = showModels(downloadModel);
  await user.click(await screen.findByRole("button", { name: "Download Big (30B)" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/did not finish.*internet connection.*free disk space/);
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(downloadModel).toHaveBeenCalledTimes(2);
  expect(onChoose).not.toHaveBeenCalled();
});

test("says what to do when no model is installed", async () => {
  showModels(undefined, { installed: [], shipped: models.shipped });
  expect(await screen.findByText(/No model is installed in Ollama yet/)).toBeInTheDocument();
});

test("the report prompt has its own box, says when it applies, and can be restored", async () => {
  const { api, user } = show({ report_prompt: "Write in French." });
  const prompt = await screen.findByRole("textbox", { name: "How the report is written" });
  expect(prompt).toHaveValue("Write in French.");
  expect(screen.getByText(/Used the next time a report is written/)).toBeInTheDocument();
  expect(screen.getByText("You write the end-of-session report.")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Restore default: How the report is written" }));
  expect(prompt).toHaveValue("Be direct and encouraging.");
  await user.click(screen.getByRole("button", { name: "Save" }));
  expect(api.saveSettings).toHaveBeenCalledWith({ report_prompt: "Be direct and encouraging." });
});
