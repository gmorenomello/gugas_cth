import { Alert, AlertTitle, Button, CircularProgress, Stack, Typography } from "@mui/material";
import { useCallback, useEffect, useState } from "react";

import { api, type Connection } from "./api";
import { Fold } from "./ui";

export type { Connection };

type State = { kind: "checking" } | { kind: "answered"; connection: Connection } | { kind: "failed" };

export function ConnectionStatus({ load = api.getConnection }: { load?: () => Promise<Connection> }) {
  const [state, setState] = useState<State>({ kind: "checking" });

  const check = useCallback(
    () =>
      load().then(
        (connection) => setState({ kind: "answered", connection }),
        () => setState({ kind: "failed" }),
      ),
    [load],
  );

  useEffect(() => {
    check();
  }, [check]);

  const retry = (
    <Button
      color="inherit"
      size="small"
      onClick={() => {
        setState({ kind: "checking" });
        check();
      }}
    >
      Try again
    </Button>
  );

  if (state.kind === "checking") {
    return (
      <Stack direction="row" spacing={2} sx={{ alignItems: "center" }} role="status">
        <CircularProgress size={20} />
        <Typography>Checking the connection to Ollama…</Typography>
      </Stack>
    );
  }
  if (state.kind === "failed") {
    return (
      <Alert severity="error" action={retry}>
        <AlertTitle>CT_Harness cannot reach its own service</AlertTitle>
        Restart CT_Harness, then try again.
      </Alert>
    );
  }
  const { reachable, version, supported, minimum_version } = state.connection;
  if (!reachable) {
    return (
      <Alert severity="error" action={retry}>
        <AlertTitle>CT_Harness cannot reach Ollama</AlertTitle>
        Start Ollama on this computer, then try again. If Ollama runs on another computer, set its address in
        Settings.
        <Fold summary="Details">
          On Windows and macOS, open the Ollama app and wait for its icon to appear. On Linux, Ollama must also
          accept connections from Docker: set OLLAMA_HOST=0.0.0.0 for the Ollama service and restart it. That makes
          Ollama reachable from your local network too.
        </Fold>
      </Alert>
    );
  }
  if (!supported) {
    return (
      <Alert severity="error" action={retry}>
        <AlertTitle>Ollama {version} is too old</AlertTitle>
        CT_Harness needs Ollama {minimum_version} or newer. Update Ollama, then try again.
      </Alert>
    );
  }
  return <Alert severity="success">Connected to Ollama {version}.</Alert>;
}
