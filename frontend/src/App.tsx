import { AppBar, Container, CssBaseline, Toolbar, Typography } from "@mui/material";

import { ConnectionStatus } from "./ConnectionStatus";

export function App() {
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
      <Container component="main" maxWidth="sm" sx={{ mt: 4 }}>
        <ConnectionStatus />
      </Container>
    </>
  );
}
