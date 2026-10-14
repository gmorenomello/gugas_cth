import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Divider,
  FormControl,
  FormControlLabel,
  FormHelperText,
  FormLabel,
  List,
  ListItemButton,
  Radio,
  RadioGroup,
  Stack,
  Step,
  StepLabel,
  Stepper,
  TextField,
  Typography,
} from "@mui/material";
import { useEffect, useRef, useState } from "react";

import type { AskResult, AskStatus, Passage, Round, Verdict } from "./api";
import { type Failure, failureMessage } from "./messages";
import { AnswerRevealed, Write } from "./Paraphrase";

type Props = {
  ask: (question: string, requestId: string, onStatus: (status: AskStatus) => void) => Promise<AskResult>;
  judge: (roundId: number, verdict: Verdict) => Promise<Round>;
  tryParaphrase: (roundId: number, text: string) => Promise<Round | Failure>;
  endRound: (roundId: number, outcome: "skipped" | "disputed") => Promise<Round>;
  cancel: (requestId: string) => Promise<unknown>;
  earlier: Round[];
  onShowPassage: (passage: Passage) => void;
  onRound: (round: Round) => void;
  /** A closed session: every round can be read, nothing can be asked or changed. */
  readOnly?: boolean;
};

type Phase =
  | { kind: "asking" }
  | { kind: "working"; requestId: string; status: AskStatus | null }
  | { kind: "showing"; round: Round };

const SLOW_AFTER_MS = 20_000;
const STATUS: Record<AskStatus, string> = {
  searching: "Searching your documents for the parts that match…",
  finding: "Finding the passage…",
  checking: "Checking that the passage supports the answer…",
  preparing: "Preparing the answer…",
};
const STEPS = ["Ask", "Judge", "Read and write", "Done"];
const VERDICTS: { value: Verdict; label: string }[] = [
  { value: "correct", label: "Correct" },
  { value: "wrong", label: "Wrong" },
  { value: "incomplete", label: "Incomplete" },
  { value: "irrelevant", label: "Irrelevant: it does not answer my question" },
];

/** Where a round stands, as an index into STEPS. */
function stepOf(round: Round) {
  if (round.outcome) return 3;
  return round.verdict ? 2 : 1;
}
const standing = (round: Round) => round.outcome ?? (round.verdict ? "to write" : "to judge");

export function citationLabel(p: Passage) {
  const lines = p.line_from === p.line_to ? `line ${p.line_from}` : `lines ${p.line_from}–${p.line_to}`;
  return `${p.document_name}, p. ${p.page}, para ${p.paragraph}, ${lines}`;
}

export function RoundPanel({ ask, judge, tryParaphrase, endRound, cancel, earlier, onShowPassage, onRound, readOnly = false }: Props) {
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

  function update(round: Round) {
    onRound(round);
    setPhase({ kind: "showing", round });
  }

  const step = phase.kind === "showing" ? stepOf(phase.round) : 0;
  return (
    <Stack spacing={2}>
      <Stepper activeStep={step} alternativeLabel>
        {STEPS.map((label, index) => (
          <Step key={label} aria-current={index === step ? "step" : undefined}>
            <StepLabel>{label}</StepLabel>
          </Step>
        ))}
      </Stepper>
      {phase.kind === "showing" ? (
        <ShownRound
          key={phase.round.id}
          round={phase.round}
          onShowPassage={onShowPassage}
          onConfirm={async (verdict) => update(await judge(phase.round.id, verdict))}
          onTry={async (text) => {
            const result = await tryParaphrase(phase.round.id, text);
            if ("error" in result) return result;
            update(result);
            return null;
          }}
          onEnd={async (outcome) => update(await endRound(phase.round.id, outcome))}
          onNext={readOnly ? null : () => setPhase({ kind: "asking" })}
        />
      ) : readOnly ? (
        <Typography>
          {earlier.length > 0
            ? "Choose a question below to see how it went."
            : "No questions were asked in this session."}
        </Typography>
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
          {failure && (
            <Alert
              severity="error"
              action={
                <Button color="inherit" size="small" onClick={submit}>
                  Try again
                </Button>
              }
            >
              {failureMessage(failure)}
            </Alert>
          )}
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
            {readOnly ? "Questions" : "Earlier questions"}
          </Typography>
          <List dense disablePadding>
            {earlier.map((round, index) => (
              <li key={round.id}>
                <ListItemButton onClick={() => showRound(round)} disabled={working}>
                  <Box sx={{ flex: 1 }}>
                    {index + 1}. {round.question}
                  </Box>
                  <Typography variant="caption" color="text.secondary" sx={{ ml: 1, whiteSpace: "nowrap" }}>
                    {standing(round)}
                  </Typography>
                </ListItemButton>
              </li>
            ))}
          </List>
        </Box>
      )}
    </Stack>
  );
}

type ShownProps = {
  round: Round;
  onShowPassage: (p: Passage) => void;
  onConfirm: (verdict: Verdict) => Promise<void>;
  onTry: (text: string) => Promise<Failure | null>;
  onEnd: (outcome: "skipped" | "disputed") => Promise<void>;
  onNext: (() => void) | null;
};

function ShownRound({ round, onShowPassage, onConfirm, onTry, onEnd, onNext }: ShownProps) {
  const toJudge = round.answer !== null && round.verdict === null && round.outcome === null;
  return (
    <Stack spacing={1.5}>
      <Typography variant="subtitle1" component="h3" sx={{ fontWeight: 600 }}>
        {round.question}
      </Typography>
      {round.outcome === "not covered" && (
        <Alert severity="info">Your documents do not cover this. Try another question.</Alert>
      )}
      {round.outcome === "not found" && (
        <Alert severity="info">
          I could not find this in the parts of your documents I searched. Try asking it another way, or raise the
          reading length in Settings so more is read at once.
        </Alert>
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
              onClick={() => onShowPassage(passage)}
              sx={{ textTransform: "none", textAlign: "left" }}
            >
              {citationLabel(passage)}
            </Button>
          ))}
        </Stack>
      )}
      {toJudge ? (
        <Judge onConfirm={onConfirm} />
      ) : (
        <>
          {round.verdict && <Typography variant="body2">Your verdict: {round.verdict}</Typography>}
          {round.feedback && (
            // the same calm colour whatever the verdict: the words carry the message
            <Alert severity="info" icon={false} role="status">
              {round.feedback}
            </Alert>
          )}
          {round.verdict && !round.outcome ? (
            <Write round={round} onTry={onTry} onEnd={onEnd} />
          ) : (
            <>
              {round.outcome === "abandoned" && (
                <Alert severity="info">
                  This round was not finished when the session was closed. The answer above was{" "}
                  {round.planted ? "planted" : "correct"}.
                </Alert>
              )}
              <AnswerRevealed round={round} />
              {onNext && (
                <Box>
                  <Button variant="contained" onClick={onNext}>
                    Next question
                  </Button>
                </Box>
              )}
            </>
          )}
        </>
      )}
    </Stack>
  );
}

const typesText = (target: EventTarget | null) =>
  target instanceof HTMLTextAreaElement ||
  target instanceof HTMLSelectElement ||
  (target instanceof HTMLInputElement && target.type !== "radio");

/** Select, then Confirm: the feedback reveals whether the answer was planted, so no undo. */
function Judge({ onConfirm }: { onConfirm: (verdict: Verdict) => Promise<void> }) {
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);

  async function confirm() {
    if (!verdict || saving) return;
    setSaving(true);
    setFailed(false);
    try {
      await onConfirm(verdict); // on success this step is replaced by the feedback
    } catch {
      setFailed(true);
      setSaving(false);
    }
  }

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.ctrlKey || event.metaKey || event.altKey || typesText(event.target)) return;
      const chosen = VERDICTS[Number(event.key) - 1];
      if (chosen) setVerdict(chosen.value);
      // Enter on a button or link already has a meaning
      const acts = event.target instanceof HTMLButtonElement || event.target instanceof HTMLAnchorElement;
      if (event.key === "Enter" && !acts) confirm();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  return (
    <Stack spacing={1.5}>
      <FormControl disabled={saving}>
        <FormLabel id="verdict-label">Is this answer right? Check it against the passage.</FormLabel>
        <RadioGroup
          aria-labelledby="verdict-label"
          value={verdict ?? ""}
          onChange={(event) => setVerdict(event.target.value as Verdict)}
        >
          {VERDICTS.map(({ value, label }, index) => (
            <FormControlLabel key={value} value={value} control={<Radio />} label={`${index + 1}. ${label}`} />
          ))}
        </RadioGroup>
        <FormHelperText>Keys 1 to 4 choose, Enter confirms. A confirmed verdict is final.</FormHelperText>
      </FormControl>
      {failed && (
        <Alert severity="error">
          Your verdict was not saved, because CT_Harness could not reach its own service. Try again.
        </Alert>
      )}
      <Box>
        <Button variant="contained" onClick={confirm} disabled={!verdict || saving}>
          Confirm
        </Button>
      </Box>
    </Stack>
  );
}
