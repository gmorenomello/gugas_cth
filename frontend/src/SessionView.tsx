import { Alert, Button, Stack, Typography } from "@mui/material";
import { useEffect, useState } from "react";

import { api, type Refused, type Session } from "./api";
import { DocumentViewer } from "./DocumentViewer";
import { refusalMessage, uncitableMessage } from "./messages";
import { PdfPage } from "./PdfPage";

type Props = { sessionId: number; refused: Refused[]; onLeave: () => void };

export function SessionView({ sessionId, refused, onLeave }: Props) {
  const [session, setSession] = useState<Session | "missing" | null>(null);

  useEffect(() => {
    api.getSession(sessionId).then(setSession, () => setSession("missing"));
  }, [sessionId]);

  if (session === null) return <Typography role="status">Opening your session…</Typography>;
  if (session === "missing") {
    return (
      <Alert severity="error" action={<Button onClick={onLeave}>All sessions</Button>}>
        This session could not be opened. It may have been deleted. Go back and choose another.
      </Alert>
    );
  }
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
      <DocumentViewer
        documents={session.documents}
        loadLines={api.getLines}
        fileUrl={api.fileUrl}
        Page={PdfPage}
      />
    </Stack>
  );
}
