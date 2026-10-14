import type { AskFailure, Refused } from "./api";

// What happened, why, and what to do next (spec section 13).
const REFUSALS: Record<Refused["reason"], (name: string) => string> = {
  scanned: (name) =>
    `${name} has no readable text. It looks like a scan, which CT_Harness cannot cite. Use a PDF with selectable text.`,
  password: (name) => `${name} is password-protected. Remove the password and upload it again.`,
  damaged: (name) =>
    `${name} could not be read. The file may be damaged or not a PDF. Export it again and upload the new file.`,
};

export const refusalMessage = ({ name, reason }: Refused) => REFUSALS[reason](name);

export function uncitableMessage(name: string, pages: number[]) {
  const list = pages.length === 1 ? `Page ${pages[0]} has` : `Pages ${pages.join(", ")} have`;
  return `${name}: ${list} no readable text and cannot be cited.`;
}

const count = (n: number) => n.toLocaleString("en-US");

// Search mode (spec section 6), said when a session starts and while it is open.
export const searchMessage = (needed: number, readingLength: number) =>
  `Your documents need about ${count(needed)} tokens, more than the reading length of ${count(readingLength)}. ` +
  "For each question this session searches them and reads only the parts that match best. " +
  "To read the full text every time, raise the reading length in Settings.";

export type Failure = AskFailure | { error: "service" };

// What happened, why, and what to do next (spec section 13).
export function failureMessage(failure: Failure) {
  switch (failure.error) {
    case "unreachable":
      return "CT_Harness lost its connection to Ollama. Check that Ollama is running, then try again.";
    case "unusable_reply":
      return "The model gave an unusable reply. Try again, or choose a stronger model.";
    case "model_missing":
      return `The model ${failure.model} is not installed in Ollama. Open Settings, choose or download another model, then try again. Your session stays as it is.`;
    case "too_long":
      return `These documents need about ${count(failure.needed)} tokens, but the reading length is ${count(failure.reading_length)}. Raise the reading length in Settings, or use shorter documents.`;
    case "cannot_save":
      return "CT_Harness could not save to its disk, so nothing was recorded. Free some disk space, restart CT_Harness, then try again.";
    case "service":
      return "CT_Harness cannot reach its own service. Restart CT_Harness, then try again.";
  }
}
