export type Box = { left: number; top: number; width: number; height: number };
export type Line = { paragraph: number; line: number; text: string; box: Box };
export type Document = { id: number; name: string; page_count: number; uncitable_pages: number[] };
export type RefusalReason = "scanned" | "password" | "damaged";
export type Refused = { name: string; reason: RefusalReason };
export type Session = {
  id: number;
  name: string;
  documents: Document[];
  tokens_needed: number;
  reading_length: number;
  fits: boolean;
  closed: boolean;
};
export type Passage = {
  document_id: number;
  document_name: string;
  page: number;
  paragraph: number;
  line_from: number;
  line_to: number;
  text: string;
};
export type Outcome =
  | "confirmed"
  | "accepted"
  | "answer shown"
  | "skipped"
  | "disputed"
  | "not covered"
  | "not found"
  | "unreliable"
  | "abandoned";
export type Mode = "full text" | "search";
export type Try = { text: string; feedback: string };
export type KeyPoint = { text: string; label: "covered" | "missing" | "contradicted" | null };
export type Verdict = "correct" | "wrong" | "incomplete" | "irrelevant";
export type Round = {
  id: number;
  question: string;
  mode: Mode;
  answer: string | null;
  outcome: Outcome | null;
  // The three below stay null until the student has judged the answer.
  verdict: Verdict | null;
  planted: boolean | null;
  feedback: string | null;
  tries: Try[];
  // These two arrive only when the paraphrase is over.
  correct_answer: string | null;
  key_points: KeyPoint[] | null;
  citation: Passage[];
};
export type AskStatus = "searching" | "finding" | "checking" | "preparing";
export type AskFailure =
  | { error: "unreachable" | "unusable_reply" | "cannot_save" }
  | { error: "model_missing"; model: string }
  | { error: "too_long"; needed: number; reading_length: number };
export type AskResult = { round: Round } | AskFailure | { cancelled: true };
export type SessionSummary = {
  id: number;
  name: string;
  created_at: string;
  documents: string[];
  rounds: number;
  closed: boolean;
};
export type Started = { session: Session | null; refused: Refused[] };
/** One document's state while a new session is prepared. */
export type Preparing = { document: string; status: "reading" | "ready" | "refused"; reason?: RefusalReason };
export type NewSession = { name: string; shareCorrect: number | null };
export type Connection = {
  reachable: boolean;
  version: string | null;
  supported: boolean;
  minimum_version: string;
  model: string;
  model_installed: boolean;
};
export type Settings = {
  model: string;
  reading_length: number;
  share_correct: number;
  own_words_threshold: number;
  answer_prompt: string;
  report_prompt: string;
  address: string;
  api_key: string;
  // the rest describes the settings and is not sent back
  answer_prompt_default: string;
  answer_prompt_fixed: string;
  report_prompt_default: string;
  report_prompt_fixed: string;
  prompt_limit: number;
  off_machine: boolean;
};
export type SettingsChanges = Partial<
  Pick<Settings, "model" | "reading_length" | "share_correct" | "own_words_threshold" | "answer_prompt" | "report_prompt" | "address" | "api_key">
>;
export type InstalledModel = { name: string; size?: number; context_length?: number; small: boolean };
export type ShippedModel = { name: string; label: string; size: string; note: string };
export type Models = { installed: InstalledModel[]; shipped: ShippedModel[] };
export type Download = { status: string; percent: number | null };
type CaughtMissed = { caught: number; missed: number };
/** A round that went badly, with the passages worth reading again. */
export type ReadingItem = { round_id: number; question: string; reasons: string[]; passages: Passage[] };
export type DisputedRound = { round_id: number; question: string; passages: Passage[]; text: string };
export type Report = {
  // computed by code from the session's record; the same every time
  numbers: {
    judging: {
      planted_caught: number;
      planted_missed: number;
      correct_confirmed: number;
      correct_doubted: number;
      errors: CaughtMissed;
      omissions: CaughtMissed;
      kind_matched: number;
    };
    writing: Record<"first_try" | "second_try" | "third_try" | "answer_shown" | "skipped" | "disputed", number>;
    session: Record<
      "rounds" | "completed" | "judged" | "planted" | "correct" | "not_covered" | "not_found" | "unreliable" | "abandoned",
      number
    >;
  };
  reading: ReadingItem[];
  disputed: DisputedRound[];
  enough: boolean; // enough judged rounds for strengths and weaknesses to be written
  min_rounds: number;
  // written by the model; reading has one note per reading item
  prose: { strengths: string[]; weaknesses: string[]; reading: string[] } | null;
  written_at: string | null;
};

/** Thrown when the service could not write to its disk (HTTP 507). */
export class CannotSave extends Error {}

async function json<T>(response: Response): Promise<T> {
  if (response.status === 507) throw new CannotSave();
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

const sendJson = (method: string, body: unknown) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

/** Reads a reply that is one JSON object per line, handing each to onEvent as it arrives. */
async function eachLine(response: Response, onEvent: (event: Record<string, unknown>) => void) {
  if (!response.ok || !response.body) throw new Error(`HTTP ${response.status}`);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let unread = "";
  for (;;) {
    const { value, done } = await reader.read();
    unread += value ?? "";
    const lines = unread.split("\n");
    unread = lines.pop() ?? "";
    lines.filter(Boolean).forEach((line) => onEvent(JSON.parse(line)));
    if (done) break;
  }
}

export const api = {
  listSessions: () => fetch("/api/sessions").then(json<SessionSummary[]>),
  getSession: (id: number) => fetch(`/api/sessions/${id}`).then(json<Session>),
  getLines: (documentId: number, page: number) =>
    fetch(`/api/documents/${documentId}/lines?page=${page}`).then(json<Line[]>),
  fileUrl: (documentId: number) => `/api/documents/${documentId}/file`,
  listRounds: (sessionId: number) => fetch(`/api/sessions/${sessionId}/rounds`).then(json<Round[]>),
  judge: (roundId: number, verdict: Verdict) =>
    fetch(`/api/rounds/${roundId}/verdict`, sendJson("POST", { verdict })).then(json<Round>),
  /** One try at the paraphrase. A failed model call comes back as a failure and uses up no try. */
  async tryParaphrase(roundId: number, text: string): Promise<Round | AskFailure> {
    const response = await fetch(`/api/rounds/${roundId}/tries`, sendJson("POST", { text }));
    if (response.status === 502 || response.status === 507) return (await response.json()).detail;
    return json<Round>(response);
  },
  endRound: (roundId: number, outcome: "skipped" | "disputed") =>
    fetch(`/api/rounds/${roundId}/outcome`, sendJson("POST", { outcome })).then(json<Round>),
  cancelQuestion: (requestId: string) =>
    fetch(`/api/questions/${requestId}/cancel`, { method: "POST" }),
  /** Asks a question. Progress arrives through onStatus; the promise resolves with how it ended. */
  async ask(
    sessionId: number,
    question: string,
    requestId: string,
    onStatus: (status: AskStatus) => void,
  ): Promise<AskResult> {
    const response = await fetch(
      `/api/sessions/${sessionId}/questions`,
      sendJson("POST", { question, request_id: requestId }),
    );
    let result: AskResult | undefined;
    await eachLine(response, (event) => {
      if ("status" in event) onStatus(event.status as AskStatus);
      else result = event as AskResult;
    });
    if (!result) throw new Error("the answer stream ended early");
    return result;
  },
  /** Starts a session. Each document's progress arrives through onProgress. */
  async startSession(
    files: File[],
    { name, shareCorrect }: NewSession,
    onProgress: (preparing: Preparing) => void,
  ): Promise<Started> {
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    form.append("name", name);
    if (shareCorrect !== null) form.append("share_correct", String(shareCorrect));
    let result: Started | undefined;
    await eachLine(await fetch("/api/sessions", { method: "POST", body: form }), (event) => {
      if ("document" in event) onProgress(event as Preparing);
      else if (event.error === "cannot_save") throw new CannotSave();
      else result = event as Started;
    });
    if (!result) throw new Error("the upload ended early");
    return result;
  },
  closeSession: (id: number) => fetch(`/api/sessions/${id}/close`, { method: "POST" }).then(json<Session>),
  async deleteSession(id: number) {
    const response = await fetch(`/api/sessions/${id}`, { method: "DELETE" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
  },
  /** The session as a Hugging Face chat file. Only a closed session has one. */
  exportUrl: (id: number) => `/api/sessions/${id}/export`,
  reportUrl: (id: number) => `/api/sessions/${id}/report.md`,
  getReport: (id: number) => fetch(`/api/sessions/${id}/report`).then(json<Report>),
  /** Has the model write the report's prose, again if it exists. A failed call comes back as a failure. */
  async writeReport(id: number): Promise<Report | AskFailure> {
    const response = await fetch(`/api/sessions/${id}/report`, { method: "POST" });
    if (response.status === 502 || response.status === 507) return (await response.json()).detail;
    return json<Report>(response);
  },
  getConnection: () => fetch("/api/connection").then(json<Connection>),
  getSettings: () => fetch("/api/settings").then(json<Settings>),
  saveSettings: (changes: SettingsChanges) => fetch("/api/settings", sendJson("PUT", changes)).then(json<Settings>),
  resetSettings: () => fetch("/api/settings/reset", { method: "POST" }).then(json<Settings>),
  getModels: () => fetch("/api/models").then(json<Models>),
  /** Downloads a model into Ollama. Resolves true when it is installed, false when it failed. */
  async downloadModel(name: string, onProgress: (download: Download) => void): Promise<boolean> {
    let installed = false;
    await eachLine(await fetch("/api/models/pull", sendJson("POST", { name })), (event) => {
      if ("status" in event) onProgress(event as Download);
      installed = event.done === true;
    });
    return installed;
  },
  async getLog() {
    const response = await fetch("/api/log");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.text();
  },
};
export type Api = typeof api;
