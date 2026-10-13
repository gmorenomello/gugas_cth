import { Box, Button, Chip, List, ListItemButton, ListItemText, Stack, Typography } from "@mui/material";
import { useEffect, useState } from "react";

import type { Api, SessionSummary } from "./api";
import { NewSession } from "./NewSession";

type Props = Pick<Api, "listSessions" | "startSession" | "getSettings"> & {
  onOpen: (sessionId: number) => void;
};

const rounds = (n: number) => (n === 1 ? "1 round" : `${n} rounds`);

export function Home({ listSessions, startSession, getSettings, onOpen }: Props) {
  const [sessions, setSessions] = useState<SessionSummary[] | null>(null);
  const [starting, setStarting] = useState(false);
  const [defaultShare, setDefaultShare] = useState(60);

  useEffect(() => {
    listSessions().then(setSessions, () => setSessions([]));
    getSettings().then(
      (settings) => setDefaultShare(settings.share_correct),
      () => {},
    );
  }, [listSessions, getSettings]);

  return (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h5" component="h2" gutterBottom>
          New session
        </Typography>
        {starting ? (
          <NewSession
            startSession={startSession}
            defaultShare={defaultShare}
            onOpen={onOpen}
            onCancel={() => setStarting(false)}
          />
        ) : (
          <Button variant="contained" onClick={() => setStarting(true)}>
            New session
          </Button>
        )}
      </Box>

      <Box>
        <Typography variant="h5" component="h2" gutterBottom>
          Your sessions
        </Typography>
        {sessions?.length === 0 && (
          <Typography color="text.secondary">
            Upload the PDFs you are studying and ask questions about them. Every answer points to the passage it
            comes from, but some of the answers are wrong on purpose: your task is to check each one against the
            passage, and then to write the right answer in your own words.
          </Typography>
        )}
        {sessions && sessions.length > 0 && (
          <List disablePadding>
            {sessions.map((session) => (
              <li key={session.id}>
                <ListItemButton onClick={() => onOpen(session.id)}>
                  <ListItemText
                    primary={session.name}
                    secondary={`${session.documents.join(", ")} · ${session.created_at.slice(0, 10)} · ${rounds(session.rounds)}`}
                  />
                  <Chip size="small" label={session.closed ? "Closed" : "Open"} variant={session.closed ? "outlined" : "filled"} />
                </ListItemButton>
              </li>
            ))}
          </List>
        )}
      </Box>
    </Stack>
  );
}
