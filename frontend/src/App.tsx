import { AppBar, Container, CssBaseline, Stack, Toolbar, Typography } from "@mui/material";
import { useEffect, useState } from "react";

import { api, type Refused } from "./api";
import { ConnectionStatus } from "./ConnectionStatus";
import { Home } from "./Home";
import { SessionView } from "./SessionView";

// The address bar holds which session is open, so a reload or a bookmark returns to it.
const sessionInAddress = () => Number(/^#\/sessions\/(\d+)$/.exec(window.location.hash)?.[1]) || null;

export function App() {
  const [sessionId, setSessionId] = useState(sessionInAddress);
  const [refused, setRefused] = useState<Refused[]>([]);

  useEffect(() => {
    const follow = () => setSessionId(sessionInAddress());
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  function open(id: number | null, refusedFiles: Refused[] = []) {
    setRefused(refusedFiles);
    window.location.hash = id ? `#/sessions/${id}` : "#/";
  }

  return (
    <>
      <CssBaseline />
      <AppBar position="static">
        <Toolbar>
          <Typography variant="h6" component="h1">
            CT_Harness
          </Typography>
        </Toolbar>
      </AppBar>
      <Container component="main" maxWidth="xl" sx={{ my: 3 }}>
        <Stack spacing={3}>
          <ConnectionStatus />
          {sessionId ? (
            <SessionView key={sessionId} sessionId={sessionId} refused={refused} onLeave={() => open(null)} />
          ) : (
            <Home listSessions={api.listSessions} startSession={api.startSession} onOpen={open} />
          )}
        </Stack>
      </Container>
    </>
  );
}
