import { Alert, Box, Button, List, ListItemButton, ListItemText, Stack, Typography } from "@mui/material";
import { useEffect, useState } from "react";

import type { Api, Refused, SessionSummary } from "./api";
import { refusalMessage } from "./messages";

type Props = Pick<Api, "listSessions" | "startSession"> & {
  onOpen: (sessionId: number, refused?: Refused[]) => void;
};

type Problem = { kind: "refused"; refused: Refused[] } | { kind: "failed" } | null;

export function Home({ listSessions, startSession, onOpen }: Props) {
  const [sessions, setSessions] = useState<SessionSummary[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem>(null);

  useEffect(() => {
    listSessions().then(setSessions, () => setSessions([]));
  }, [listSessions]);

  async function upload(files: File[]) {
    if (files.length === 0) return;
    setBusy(true);
    setProblem(null);
    try {
      const { session, refused } = await startSession(files);
      if (session) onOpen(session.id, refused);
      else setProblem({ kind: "refused", refused });
    } catch {
      setProblem({ kind: "failed" });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h5" component="h2" gutterBottom>
          New session
        </Typography>
        <Button variant="contained" component="label" role={undefined} loading={busy}>
          Choose PDFs
          <input
            type="file"
            accept="application/pdf"
            multiple
            style={{ position: "absolute", width: 1, height: 1, opacity: 0 }}
            onChange={(event) => {
              upload(Array.from(event.target.files ?? []));
              event.target.value = "";
            }}
          />
        </Button>
        {busy && (
          <Typography role="status" sx={{ mt: 1 }}>
            Reading your documents…
          </Typography>
        )}
      </Box>

      {problem && (
        <Alert severity="error">
          {problem.kind === "failed"
            ? "The upload did not go through. Check that CT_Harness is still running, then try again."
            : problem.refused.map((refused) => <div key={refused.name}>{refusalMessage(refused)}</div>)}
        </Alert>
      )}

      <Box>
        <Typography variant="h5" component="h2" gutterBottom>
          Your sessions
        </Typography>
        {sessions?.length === 0 && (
          <Typography color="text.secondary">
            Upload the PDFs you are studying to start your first session. You will be able to read
            them here and ask questions about them.
          </Typography>
        )}
        {sessions && sessions.length > 0 && (
          <List disablePadding>
            {sessions.map((session) => (
              <li key={session.id}>
                <ListItemButton onClick={() => onOpen(session.id)}>
                  <ListItemText primary={session.name} secondary={session.created_at.slice(0, 10)} />
                </ListItemButton>
              </li>
            ))}
          </List>
        )}
      </Box>
    </Stack>
  );
}
