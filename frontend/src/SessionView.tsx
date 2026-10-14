import { Alert, Box, Button, Chip, Stack, Typography } from "@mui/material";
import { useEffect, useRef, useState } from "react";

import { api, type Passage, type Round, type Session } from "./api";
import { DocumentViewer, type View } from "./DocumentViewer";
import { INTRODUCTION } from "./Help";
import { searchMessage, uncitableMessage } from "./messages";
import { PdfPage } from "./PdfPage";
import { Report } from "./Report";
import { RoundPanel } from "./RoundPanel";
import { Confirm } from "./ui";

type Props = { sessionId: number; revision: number; onLeave: () => void };

// The introduction is shown once per browser. Losing the mark only shows it again.
const INTRODUCED = "ct-harness-introduced";
const introduced = () => {
  try {
    return localStorage.getItem(INTRODUCED) !== null;
  } catch {
    return true;
  }
};

export function SessionView({ sessionId, revision, onLeave }: Props) {
  const [session, setSession] = useState<Session | "missing" | null>(null);
  const [rounds, setRounds] = useState<Round[]>([]);
  const [view, setView] = useState<View>({ documentIndex: 0, page: 1, highlight: null });
  const [asking, setAsking] = useState<"close" | "delete" | null>(null);
  const [failed, setFailed] = useState(false);
  const [introduce, setIntroduce] = useState(() => !introduced());
  const viewer = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // read again when settings were saved: the reading length decides whether the documents fit
    api.getSession(sessionId).then(setSession, () => setSession("missing"));
  }, [sessionId, revision]);
  useEffect(() => {
    api.listRounds(sessionId).then(setRounds, () => setRounds([]));
  }, [sessionId]);

  if (session === null) return <Typography role="status">Opening your session…</Typography>;
  if (session === "missing") {
    return (
      <Alert severity="error" action={<Button onClick={onLeave}>All sessions</Button>}>
        This session could not be opened. It may have been deleted. Go back and choose another.
      </Alert>
    );
  }
  const documents = session.documents;
  const showPassage = (passage: Passage) =>
    setView({
      documentIndex: Math.max(
        0,
        documents.findIndex((document) => document.id === passage.document_id),
      ),
      page: passage.page,
      highlight: { from: passage.line_from, to: passage.line_to },
    });
  const warnings = session.documents
    .filter((document) => document.uncitable_pages.length > 0)
    .map((document) => uncitableMessage(document.name, document.uncitable_pages));
  const unfinished = rounds.filter((round) => round.outcome === null).length;
  const last = rounds.at(-1);
  const switched = last !== undefined && last.mode !== (session.fits ? "full text" : "search");

  async function confirmed() {
    const action = asking;
    setAsking(null);
    setFailed(false);
    try {
      if (action === "delete") {
        await api.deleteSession(sessionId);
        return onLeave();
      }
      setSession(await api.closeSession(sessionId));
      setRounds(await api.listRounds(sessionId));
    } catch {
      setFailed(true);
    }
  }
  function dismissIntroduction() {
    setIntroduce(false);
    try {
      localStorage.setItem(INTRODUCED, "yes");
    } catch {
      // private browsing: it will simply be shown again
    }
  }

  return (
    <Stack spacing={2}>
      <Stack direction="row" spacing={2} sx={{ alignItems: "center", flexWrap: "wrap" }} useFlexGap>
        <Button onClick={onLeave}>‹ All sessions</Button>
        <Typography variant="h5" component="h2">
          {session.name}
        </Typography>
        {session.closed ? (
          <Chip size="small" variant="outlined" label="Closed" />
        ) : (
          <Chip size="small" label={session.fits ? "Reading full text" : "Searching"} />
        )}
        <Typography variant="body2" color="text.secondary" sx={{ flex: 1 }}>
          {rounds.length === 1 ? "1 round" : `${rounds.length} rounds`}
        </Typography>
        {session.closed ? (
          <Button component="a" href={api.exportUrl(sessionId)} download title="This session as a Hugging Face chat file">
            Export
          </Button>
        ) : (
          <Button onClick={() => setAsking("close")}>Close session</Button>
        )}
        <Button color="error" onClick={() => setAsking("delete")}>
          Delete
        </Button>
      </Stack>
      {failed && (
        <Alert severity="error">
          That did not work, because CT_Harness could not reach its own service or its disk. Nothing was changed.
          Try again.
        </Alert>
      )}
      {warnings.length > 0 && (
        <Alert severity="warning">
          {warnings.map((warning) => (
            <div key={warning}>{warning}</div>
          ))}
        </Alert>
      )}
      {session.closed ? (
        <>
          <Alert severity="info" icon={false}>
            This session is closed. You can read every round and its passage, but not add to it. Export saves it as
            a file, including which answers were planted.
          </Alert>
          <Report
            sessionId={sessionId}
            getReport={api.getReport}
            writeReport={api.writeReport}
            reportUrl={api.reportUrl}
            onShowPassage={(passage) => {
              showPassage(passage);
              viewer.current?.scrollIntoView({ behavior: "smooth" });
            }}
          />
        </>
      ) : (
        <>
          {introduce && (
            <Alert severity="info" icon={false} action={<Button color="inherit" onClick={dismissIntroduction}>Got it</Button>}>
              <Typography variant="subtitle2" component="h3">
                How this works
              </Typography>
              <Box component="ol" sx={{ m: 0, pl: 3 }}>
                {INTRODUCTION.map((point) => (
                  <li key={point}>{point}</li>
                ))}
              </Box>
            </Alert>
          )}
          <Alert severity="info" icon={false}>
            Some answers are deliberately wrong. Check each one against the highlighted passage before you judge it.
          </Alert>
          {switched && (
            <Alert severity="warning">
              {session.fits
                ? "Since your last question this session reads the full text again, because the model or the reading length changed."
                : "Since your last question this session searches your documents instead of reading them in full, because the model or the reading length changed."}
            </Alert>
          )}
          {!session.fits && <Alert severity="info">{searchMessage(session.tokens_needed, session.reading_length)}</Alert>}
        </>
      )}
      <Box ref={viewer} sx={{ display: "grid", gap: 3, gridTemplateColumns: { xs: "1fr", md: "minmax(0, 1fr) 380px" } }}>
        <DocumentViewer
          documents={documents}
          view={view}
          onView={setView}
          loadLines={api.getLines}
          fileUrl={api.fileUrl}
          Page={PdfPage}
        />
        <Box component="section" aria-label="Questions" sx={{ position: { md: "sticky" }, top: 16, alignSelf: "start" }}>
          <RoundPanel
            // a session closed while it is on screen starts its replay afresh
            key={String(session.closed)}
            readOnly={session.closed}
            ask={(question, requestId, onStatus) => api.ask(sessionId, question, requestId, onStatus)}
            judge={api.judge}
            tryParaphrase={api.tryParaphrase}
            endRound={api.endRound}
            cancel={api.cancelQuestion}
            earlier={rounds}
            onShowPassage={showPassage}
            onRound={(round) => setRounds((all) => [...all.filter((other) => other.id !== round.id), round])}
          />
        </Box>
      </Box>
      <Confirm
        open={asking === "close"}
        title="Close this session?"
        action="Close session"
        onConfirm={confirmed}
        onCancel={() => setAsking(null)}
      >
        Closing is final. You will still be able to read the session, but not ask more questions in it.
        {unfinished > 0 &&
          ` ${unfinished === 1 ? "One round is" : `${unfinished} rounds are`} not finished and will be recorded as abandoned.`}
      </Confirm>
      <Confirm
        open={asking === "delete"}
        title="Delete this session?"
        action="Delete"
        onConfirm={confirmed}
        onCancel={() => setAsking(null)}
      >
        This removes {session.name}, its {rounds.length === 1 ? "one round" : `${rounds.length} rounds`} and its
        documents from CT_Harness. It cannot be undone. Your original PDF files are not touched.
      </Confirm>
    </Stack>
  );
}
