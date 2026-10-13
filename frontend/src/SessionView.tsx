import { Alert, Box, Button, Chip, Stack, Typography } from "@mui/material";
import { useEffect, useState } from "react";

import { api, type Passage, type Refused, type Round, type Session } from "./api";
import { DocumentViewer, type View } from "./DocumentViewer";
import { refusalMessage, uncitableMessage } from "./messages";
import { PdfPage } from "./PdfPage";
import { RoundPanel } from "./RoundPanel";

type Props = { sessionId: number; refused: Refused[]; onLeave: () => void };

export function SessionView({ sessionId, refused, onLeave }: Props) {
  const [session, setSession] = useState<Session | "missing" | null>(null);
  const [rounds, setRounds] = useState<Round[]>([]);
  const [view, setView] = useState<View>({ documentIndex: 0, page: 1, highlight: null });

  useEffect(() => {
    api.getSession(sessionId).then(setSession, () => setSession("missing"));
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
  const tokens = (n: number) => n.toLocaleString("en-US");
  const warnings = [
    ...refused.map(refusalMessage),
    ...session.documents
      .filter((document) => document.uncitable_pages.length > 0)
      .map((document) => uncitableMessage(document.name, document.uncitable_pages)),
  ];
  return (
    <Stack spacing={2}>
      <Stack direction="row" spacing={2} sx={{ alignItems: "center" }}>
        <Button onClick={onLeave}>‹ All sessions</Button>
        <Typography variant="h5" component="h2">
          {session.name}
        </Typography>
      </Stack>
      {warnings.length > 0 && (
        <Alert severity="warning">
          {warnings.map((warning) => (
            <div key={warning}>{warning}</div>
          ))}
        </Alert>
      )}
      <Alert severity="info" icon={false}>
        Some answers are deliberately wrong. Check each one against the highlighted passage before
        you judge it.
      </Alert>
      {session.fits ? (
        <Box>
          <Chip size="small" label="Reading full text" />
        </Box>
      ) : (
        <Alert severity="warning">
          These documents need about {tokens(session.tokens_needed)} tokens, but the reading length
          is {tokens(session.reading_length)}. You can read them here, but questions will not work
          until the reading length is raised. Searching long documents is not built yet.
        </Alert>
      )}
      <Box sx={{ display: "grid", gap: 3, gridTemplateColumns: { xs: "1fr", md: "minmax(0, 1fr) 380px" } }}>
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
    </Stack>
  );
}
