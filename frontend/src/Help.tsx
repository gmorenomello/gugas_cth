import { Stack, Typography } from "@mui/material";
import { useState } from "react";

import type { Api } from "./api";
import { Fold } from "./ui";

const Part = ({ title, children }: { title: string; children: React.ReactNode }) => (
  <section>
    <Typography variant="h6" component="h3" gutterBottom>
      {title}
    </Typography>
    <Typography component="div" variant="body2" sx={{ "& ul, & ol": { pl: 3, my: 0 }, "& li": { mb: 0.5 } }}>
      {children}
    </Typography>
  </section>
);

/** The three things a student must know before the first question. Also the top of Help. */
export const INTRODUCTION = [
  "Every answer points to the passage it comes from, and that passage is highlighted in your document. The passage is always the right one.",
  "Some answers are wrong on purpose. Compare each answer with its passage, then say whether it is correct, wrong, incomplete or irrelevant.",
  "Unless a correct answer was judged correct, you then write the right answer in your own words, in up to three tries.",
];

export function Help({ getLog }: Pick<Api, "getLog">) {
  const [log, setLog] = useState<string | null>(null);
  return (
    <Stack spacing={3}>
      <Part title="How a round works">
        <ol>
          {INTRODUCTION.map((point) => (
            <li key={point}>{point}</li>
          ))}
        </ol>
      </Part>
      <Part title="The four verdicts">
        <ul>
          <li><strong>Correct:</strong> the answer says what the passage says.</li>
          <li><strong>Wrong:</strong> the answer states something the passage contradicts.</li>
          <li><strong>Incomplete:</strong> the answer leaves out something the question needs.</li>
          <li><strong>Irrelevant:</strong> the answer does not address your question.</li>
        </ul>
        A confirmed verdict is final, because the feedback tells you whether the answer was planted.
      </Part>
      <Part title="How a round can end">
        <ul>
          <li><strong>confirmed:</strong> the answer was correct and you said so.</li>
          <li><strong>accepted:</strong> the answer you wrote was accepted.</li>
          <li><strong>answer shown:</strong> three tries were used and the answer was shown.</li>
          <li><strong>skipped:</strong> you asked to see the answer.</li>
          <li><strong>disputed:</strong> you disagreed with the feedback on what you wrote; your text is kept.</li>
          <li><strong>not covered:</strong> your documents do not answer the question.</li>
          <li><strong>not found:</strong> the parts searched did not answer it; the rest of your documents may.</li>
          <li><strong>unreliable:</strong> no answer could be tied reliably to a passage.</li>
          <li><strong>abandoned:</strong> the session was closed before the round was finished.</li>
        </ul>
      </Part>
      <Part title="Long documents">
        When your documents fit the reading length, the model reads all of them for every question. When they do
        not, the session searches them instead: for each question it reads only the paragraphs that match best, and
        the label beside the session name says "Searching". A question can then end as not found even though the
        answer is somewhere in your documents. Raising the reading length in Settings makes the model read more at
        once, and it needs more memory.
      </Part>
      <Part title="When a session is closed">
        Closing is final. The session then shows a report: how you judged the answers, how the writing went, and
        the passages worth reading again. From five judged answers on it also names strengths and weaknesses, which
        the model writes; the numbers are counted by the app. Export saves the session as a file that says which
        answers were planted.
      </Part>
      <Part title="Keyboard">
        Ctrl or Cmd with Enter asks a question or checks what you wrote. Keys 1 to 4 choose a verdict and Enter
        confirms it.
      </Part>
      <Part title="What leaves this computer">
        Nothing, unless you changed the Ollama address in Settings. Your documents, questions and answers are stored
        on this computer and sent only to Ollama, which runs here by default. If Settings shows an address on another
        computer, your documents and questions are sent there. Downloading a model fetches it from ollama.com.
      </Part>
      <Fold
        summary="Show log"
        onOpen={() => getLog().then(setLog, () => setLog("The log could not be read. Restart CT_Harness, then try again."))}
      >
        <Typography variant="body2" color="text.secondary" gutterBottom>
          Technical details of failures, kept on this computer. Useful when asking someone for help.
        </Typography>
        <Typography
          component="pre"
          variant="body2"
          tabIndex={0}
          aria-label="Log"
          sx={{ whiteSpace: "pre-wrap", fontFamily: "monospace", maxHeight: 240, overflow: "auto", m: 0 }}
        >
          {log === null ? "Reading the log…" : log || "Nothing has gone wrong so far."}
        </Typography>
      </Fold>
    </Stack>
  );
}
