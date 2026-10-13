import {
  AppBar,
  Box,
  Button,
  Container,
  CssBaseline,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Toolbar,
  Typography,
} from "@mui/material";
import { useCallback, useEffect, useState } from "react";

import { api, type Connection } from "./api";
import { FirstRun } from "./FirstRun";
import { Help } from "./Help";
import { Home } from "./Home";
import { SessionView } from "./SessionView";
import { Settings } from "./Settings";

// The address bar holds which session is open, so a reload or a bookmark returns to it.
const sessionInAddress = () => Number(/^#\/sessions\/(\d+)$/.exec(window.location.hash)?.[1]) || null;
const complete = (c: Connection) => c.reachable && c.supported && c.model_installed;

export function App() {
  const [sessionId, setSessionId] = useState(sessionInAddress);
  const [connection, setConnection] = useState<Connection | null>(null);
  // Set-up is passed once. A model that goes missing later is reported where the student is
  // working, so nothing they typed is lost.
  const [setUp, setSetUp] = useState(false);
  const [overlay, setOverlay] = useState<"settings" | "help" | null>(null);
  const [revision, setRevision] = useState(0); // counts saved settings, so open screens read them again

  useEffect(() => {
    const follow = () => setSessionId(sessionInAddress());
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  const check = useCallback(async () => {
    const answer = await api.getConnection();
    setConnection(answer);
    if (complete(answer)) setSetUp(true);
    return answer;
  }, []);

  const open = (id: number | null) => (window.location.hash = id ? `#/sessions/${id}` : "#/");
  function closeOverlay() {
    setOverlay(null);
    setRevision((n) => n + 1);
  }

  return (
    <>
      <CssBaseline />
      <AppBar position="static">
        <Toolbar>
          <Typography variant="h6" component="h1" sx={{ flex: 1 }}>
            CT_Harness
          </Typography>
          <Button color="inherit" onClick={() => setOverlay("help")}>
            Help
          </Button>
          <Button color="inherit" onClick={() => setOverlay("settings")}>
            Settings
          </Button>
        </Toolbar>
      </AppBar>
      <Container component="main" maxWidth="xl" sx={{ my: 3 }}>
        {!setUp ? (
          // remounted after Settings closes, because the address or the model may have changed
          <FirstRun
            key={revision}
            connection={connection}
            check={check}
            chooseModel={(model) => api.saveSettings({ model })}
            getModels={api.getModels}
            downloadModel={api.downloadModel}
          />
        ) : sessionId ? (
          <SessionView key={sessionId} sessionId={sessionId} revision={revision} onLeave={() => open(null)} />
        ) : (
          <Home
            key={revision}
            listSessions={api.listSessions}
            startSession={api.startSession}
            getSettings={api.getSettings}
            onOpen={open}
          />
        )}
      </Container>

      <Dialog open={overlay === "settings"} onClose={closeOverlay} fullWidth maxWidth="md" aria-labelledby="settings-title">
        <DialogTitle id="settings-title" component="h2">
          Settings
        </DialogTitle>
        <DialogContent>
          <Box sx={{ pt: 1 }}>{overlay === "settings" && <Settings api={api} onClose={closeOverlay} />}</Box>
        </DialogContent>
      </Dialog>
      <Dialog open={overlay === "help"} onClose={() => setOverlay(null)} fullWidth maxWidth="md" aria-labelledby="help-title">
        <DialogTitle id="help-title" component="h2">
          Help
        </DialogTitle>
        <DialogContent>
          <Help getLog={api.getLog} />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOverlay(null)}>Close</Button>
        </DialogActions>
      </Dialog>
    </>
  );
}
