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
export type Outcome = "confirmed" | "not covered" | "unreliable";
export type Verdict = "correct" | "wrong" | "incomplete" | "irrelevant";
export type Round = {
  id: number;
  question: string;
  answer: string | null;
  outcome: Outcome | null;
  // The three below stay null until the student has judged the answer.
  verdict: Verdict | null;
  planted: boolean | null;
  feedback: string | null;
  citation: Passage[];
};
export type AskStatus = "finding" | "checking" | "preparing";
export type AskFailure =
  | { error: "unreachable" | "unusable_reply" }
  | { error: "model_missing"; model: string }
  | { error: "too_long"; needed: number; reading_length: number };
export type AskResult = { round: Round } | AskFailure | { cancelled: true };
export type SessionSummary = { id: number; name: string; created_at: string };
export type Started = { session: Session | null; refused: Refused[] };

async function json<T>(response: Response): Promise<T> {
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

export const api = {
  listSessions: () => fetch("/api/sessions").then(json<SessionSummary[]>),
  getSession: (id: number) => fetch(`/api/sessions/${id}`).then(json<Session>),
  getLines: (documentId: number, page: number) =>
    fetch(`/api/documents/${documentId}/lines?page=${page}`).then(json<Line[]>),
  fileUrl: (documentId: number) => `/api/documents/${documentId}/file`,
  listRounds: (sessionId: number) => fetch(`/api/sessions/${sessionId}/rounds`).then(json<Round[]>),
  judge: (roundId: number, verdict: Verdict) =>
    fetch(`/api/rounds/${roundId}/verdict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ verdict }),
    }).then(json<Round>),
  cancelQuestion: (requestId: string) =>
    fetch(`/api/questions/${requestId}/cancel`, { method: "POST" }),
  /** Asks a question. Progress arrives through onStatus; the promise resolves with how it ended. */
  async ask(
    sessionId: number,
    question: string,
    requestId: string,
    onStatus: (status: AskStatus) => void,
  ): Promise<AskResult> {
    const response = await fetch(`/api/sessions/${sessionId}/questions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, request_id: requestId }),
    });
    if (!response.ok || !response.body) throw new Error(`HTTP ${response.status}`);
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let unread = "";
    let result: AskResult | undefined;
    for (;;) {
      const { value, done } = await reader.read();
      unread += value ?? "";
      const lines = unread.split("\n");
      unread = lines.pop() ?? "";
      for (const line of lines.filter(Boolean)) {
        const event = JSON.parse(line);
        if ("status" in event) onStatus(event.status);
        else result = event;
      }
      if (done) break;
    }
    if (!result) throw new Error("the answer stream ended early");
    return result;
  },
  async startSession(files: File[]): Promise<Started> {
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    const response = await fetch("/api/sessions", { method: "POST", body: form });
    if (response.status === 422) return { session: null, refused: (await response.json()).refused };
    const { refused, ...session } = await json<Session & { refused: Refused[] }>(response);
    return { session, refused };
  },
};
export type Api = typeof api;
