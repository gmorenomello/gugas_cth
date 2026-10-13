import { Alert, Box, Button, CircularProgress, Divider, List, ListItemButton, Stack, TextField, Typography } from "@mui/material";
import { useEffect, useRef, useState } from "react";

import type { AskFailure, AskResult, AskStatus, Passage, Round } from "./api";

type Props = {
  ask: (question: string, requestId: string, onStatus: (status: AskStatus) => void) => Promise<AskResult>;
  cancel: (requestId: string) => Promise<unknown>;
  earlier: Round[];
  onShowPassage: (passage: Passage) => void;
  onRound: (round: Round) => void;
};

type Phase =
  | { kind: "asking" }
  | { kind: "working"; requestId: string; status: AskStatus | null }
  | { kind: "showing"; round: Round };
type Failure = AskFailure | { error: "service" };

const SLOW_AFTER_MS = 20_000;
const STATUS: Record<AskStatus, string> = {
  finding: "Finding the passage…",
  checking: "Checking that the passage supports the answer…",
};
const count = (n: number) => n.toLocaleString("en-US");

export function citationLabel(p: Passage) {
  const lines = p.line_from === p.line_to ? `line ${p.line_from}` : `lines ${p.line_from}–${p.line_to}`;
  return `${p.document_name}, p. ${p.page}, para ${p.paragraph}, ${lines}`;
}

// What happened, why, and what to do next (spec section 13).
function failureMessage(failure: Failure) {
  switch (failure.error) {
    case "unreachable":
      return "CT_Harness lost its connection to Ollama. Check that Ollama is running, then try again.";
    case "unusable_reply":
      return "The model gave an unusable reply. Try again, or choose a stronger model.";
    case "model_missing":
      return `The model ${failure.model} is not installed in Ollama. Install it with “ollama pull ${failure.model}”, then try again.`;
    case "too_long":
      return `These documents need about ${count(failure.needed)} tokens, but the reading length is ${count(failure.reading_length)}. Raise the reading length or use shorter documents. Searching long documents is not built yet.`;
    case "service":
      return "CT_Harness cannot reach its own service. Restart CT_Harness, then try again.";
  }
}

export function RoundPanel({ ask, cancel, earlier, onShowPassage, onRound }: Props) {
  const [question, setQuestion] = useState("");
  const [phase, setPhase] = useState<Phase>({ kind: "asking" });
  const [failure, setFailure] = useState<Failure | null>(null);
  const [slow, setSlow] = useState(false);
  const active = useRef<string | null>(null); // the request whose answer we still want

  const working = phase.kind === "working";
  useEffect(() => {
    if (!working) return;
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, [working]);

  function showRound(round: Round) {
    setPhase({ kind: "showing", round });
    if (round.citation.length > 0) onShowPassage(round.citation[0]);
  }

  async function submit() {
    const asked = question.trim();
    if (!asked || working) return;
    const requestId = crypto.randomUUID();
    active.current = requestId;
    setFailure(null);
    setSlow(false);
    setPhase({ kind: "working", requestId, status: null });
    let result: AskResult | Failure;
    try {
      result = await ask(asked, requestId, (status) => {
        if (active.current === requestId) setPhase({ kind: "working", requestId, status });
      });
    } catch {
      result = { error: "service" };
    }
    if (active.current !== requestId) return; // cancelled meanwhile
    active.current = null;
    if ("round" in result) {
      setQuestion("");
      onRound(result.round);
      showRound(result.round);
    } else {
      setPhase({ kind: "asking" });
      if ("error" in result) setFailure(result);
    }
  }

  function cancelWorking() {
    if (phase.kind !== "working") return;
    active.current = null;
    cancel(phase.requestId);
    setPhase({ kind: "asking" });
  }

  return (
    <Stack spacing={2}>
      {phase.kind === "showing" ? (
        <ShownRound round={phase.round} onShowPassage={onShowPassage} onNext={() => setPhase({ kind: "asking" })} />
      ) : (
        <>
          <TextField
            label="Your question"
            multiline
            minRows={2}
            value={question}
            disabled={working}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) submit();
            }}
            helperText="Ctrl or Cmd + Enter to ask"
          />
          {failure && <Alert severity="error">{failureMessage(failure)}</Alert>}
          <Stack direction="row" spacing={2} sx={{ alignItems: "center" }}>
            <Button variant="contained" onClick={submit} disabled={working || !question.trim()}>
              Ask
            </Button>
            {working && slow && <Button onClick={cancelWorking}>Cancel</Button>}
          </Stack>
          {working && (
            <Stack direction="row" spacing={1.5} role="status" sx={{ alignItems: "center" }}>
              <CircularProgress size={18} />
              <Typography>
                {phase.status ? STATUS[phase.status] : "Reading your question…"}
                {slow && " This can take a minute on a local model."}
              </Typography>
            </Stack>
          )}
        </>
      )}

      {earlier.length > 0 && (
        <Box>
          <Divider sx={{ mb: 1 }} />
          <Typography variant="subtitle2" component="h3">
            Earlier questions
          </Typography>
          <List dense disablePadding>
            {earlier.map((round, index) => (
              <li key={round.id}>
                <ListItemButton onClick={() => showRound(round)} disabled={working}>
                  {index + 1}. {round.question}
                </ListItemButton>
              </li>
            ))}
          </List>
        </Box>
      )}
    </Stack>
  );
}

function ShownRound(props: { round: Round; onShowPassage: (p: Passage) => void; onNext: () => void }) {
  const { round } = props;
  return (
    <Stack spacing={1.5}>
      <Typography variant="subtitle1" component="h3" sx={{ fontWeight: 600 }}>
        {round.question}
      </Typography>
      {round.outcome === "not covered" && (
        <Alert severity="info">Your documents do not cover this. Try another question.</Alert>
      )}
      {round.outcome === "unreliable" && (
        <Alert severity="warning">
          I could not find this reliably in your documents. Try asking it another way.
        </Alert>
      )}
      {round.answer && <Typography>{round.answer}</Typography>}
      {round.citation.length > 0 && (
        <Stack sx={{ alignItems: "flex-start" }}>
          <Typography variant="caption" color="text.secondary">
            Where this is in your documents
          </Typography>
          {round.citation.map((passage) => (
            <Button
              key={`${passage.document_id}-${passage.page}-${passage.line_from}`}
              size="small"
              onClick={() => props.onShowPassage(passage)}
              sx={{ textTransform: "none", textAlign: "left" }}
            >
              {citationLabel(passage)}
            </Button>
          ))}
        </Stack>
      )}
      <Box>
        <Button variant="contained" onClick={props.onNext}>
          Next question
        </Button>
      </Box>
    </Stack>
  );
}
