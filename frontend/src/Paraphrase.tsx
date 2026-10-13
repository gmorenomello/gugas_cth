import { Alert, Box, Button, CircularProgress, Stack, TextField, Typography } from "@mui/material";
import { useState } from "react";

import type { KeyPoint, Round } from "./api";
import { type Failure, failureMessage } from "./messages";

const MAX_TRIES = 3;
const MARK: Record<NonNullable<KeyPoint["label"]>, { sign: string; word: string; color: string }> = {
  covered: { sign: "✓", word: "Covered", color: "success.dark" },
  missing: { sign: "✗", word: "Missed", color: "error.dark" },
  contradicted: { sign: "✗", word: "Contradicted", color: "error.dark" },
};

type WriteProps = {
  round: Round;
  onTry: (text: string) => Promise<Failure | null>;
  onEnd: (outcome: "skipped" | "disputed") => Promise<void>;
};

/** The Read and write step: up to three tries, with two ways out. */
export function Write({ round, onTry, onEnd }: WriteProps) {
  const last = round.tries.at(-1);
  const [text, setText] = useState(last?.text ?? "");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<Failure | null>(null);

  /** Runs one request; whatever goes wrong, the typed text stays. */
  async function run(request: () => Promise<Failure | null | void>) {
    if (busy) return;
    setBusy(true);
    setFailure(null);
    try {
      setFailure((await request()) ?? null);
    } catch {
      setFailure({ error: "service" });
    }
    setBusy(false);
  }
  const check = () => text.trim() && run(() => onTry(text.trim()));

  return (
    <Stack spacing={1.5}>
      {last && <Alert severity="warning">{last.feedback}</Alert>}
      <TextField
        label="The answer, in your own words"
        multiline
        minRows={3}
        value={text}
        disabled={busy}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) check();
        }}
        helperText="Any language. Ctrl or Cmd + Enter to check."
      />
      {failure && <Alert severity="error">{failureMessage(failure)} This did not use up a try.</Alert>}
      <Stack direction="row" spacing={2} sx={{ alignItems: "center" }}>
        <Button variant="contained" onClick={check} disabled={busy || !text.trim()}>
          Check my answer
        </Button>
        <Typography variant="body2" color="text.secondary">
          Try {round.tries.length + 1} of {MAX_TRIES}
        </Typography>
      </Stack>
      {busy && (
        <Stack direction="row" spacing={1.5} role="status" sx={{ alignItems: "center" }}>
          <CircularProgress size={18} />
          <Typography>Working…</Typography>
        </Stack>
      )}
      <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap" }}>
        <Button size="small" disabled={busy} onClick={() => run(() => onEnd("skipped"))}>
          Show me the answer
        </Button>
        {last && (
          <Button size="small" disabled={busy} onClick={() => run(() => onEnd("disputed"))}>
            I think my answer was right
          </Button>
        )}
      </Stack>
    </Stack>
  );
}

/** How a paraphrase ended: the last try, the correct answer and each key point. */
export function AnswerRevealed({ round }: { round: Round }) {
  const last = round.tries.at(-1);
  if (round.correct_answer === null) return null;
  return (
    <Stack spacing={1.5}>
      {last && (
        <Box>
          <Typography variant="caption" color="text.secondary">
            What you wrote
          </Typography>
          <Typography>{last.text}</Typography>
        </Box>
      )}
      {round.outcome === "skipped" && <Alert severity="info">You asked to see the answer.</Alert>}
      {round.outcome === "disputed" && (
        <Alert severity="info">
          You disagreed with the feedback. This round is recorded as disputed, with your answer kept.
        </Alert>
      )}
      {last && round.outcome !== "disputed" && (
        <Alert severity={round.outcome === "accepted" ? "success" : "warning"}>{last.feedback}</Alert>
      )}
      <Box>
        <Typography variant="subtitle2" component="h4">
          The correct answer
        </Typography>
        <Typography>{round.correct_answer}</Typography>
      </Box>
      <Box>
        <Typography variant="subtitle2" component="h4" id="key-points-heading">
          Key points
        </Typography>
        <Box component="ul" role="list" aria-labelledby="key-points-heading" sx={{ m: 0, pl: 0, listStyle: "none" }}>
          {(round.key_points ?? []).map(({ text, label }) => (
            <Typography component="li" key={text} variant="body2" sx={{ py: 0.25 }}>
              {label && (
                <Box component="strong" sx={{ color: MARK[label].color, mr: 1 }}>
                  <span aria-hidden="true">{MARK[label].sign} </span>
                  {MARK[label].word}
                </Box>
              )}
              {text}
            </Typography>
          ))}
        </Box>
      </Box>
    </Stack>
  );
}
