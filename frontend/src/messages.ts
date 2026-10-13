import type { Refused } from "./api";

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
