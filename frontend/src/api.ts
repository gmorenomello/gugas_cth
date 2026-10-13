export type Box = { left: number; top: number; width: number; height: number };
export type Line = { paragraph: number; line: number; text: string; box: Box };
export type Document = { id: number; name: string; page_count: number; uncitable_pages: number[] };
export type RefusalReason = "scanned" | "password" | "damaged";
export type Refused = { name: string; reason: RefusalReason };
export type Session = { id: number; name: string; documents: Document[] };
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
