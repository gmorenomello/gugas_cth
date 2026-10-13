import { Stack, Step, StepLabel, Stepper, Typography } from "@mui/material";

import type { Api, Connection } from "./api";
import { ConnectionStatus } from "./ConnectionStatus";
import { Models } from "./Models";

type Props = Pick<Api, "getModels" | "downloadModel"> & {
  connection: Connection | null;
  /** Reads the connection again; the app moves on once it is complete. */
  check: () => Promise<Connection>;
  chooseModel: (name: string) => Promise<unknown>;
};

const STEPS = ["Connect to Ollama", "Choose a model"];

/** Shown instead of the app until Ollama answers, is new enough, and has the chosen model. */
export function FirstRun({ connection, check, chooseModel, getModels, downloadModel }: Props) {
  const connected = connection !== null && connection.reachable && connection.supported;
  const step = connected ? 1 : 0;
  return (
    <Stack spacing={3} sx={{ maxWidth: 720 }}>
      <Typography variant="h5" component="h2">
        Setting up
      </Typography>
      <Stepper activeStep={step}>
        {STEPS.map((label, index) => (
          <Step key={label} aria-current={index === step ? "step" : undefined}>
            <StepLabel>{label}</StepLabel>
          </Step>
        ))}
      </Stepper>
      {connected ? (
        <>
          <Typography>
            Connected to Ollama {connection.version}. The model {connection.model} is not installed. Choose an
            installed model or download one; CT_Harness uses it to answer your questions.
          </Typography>
          <Models
            getModels={getModels}
            downloadModel={downloadModel}
            model={connection.model}
            onChoose={(name) => chooseModel(name).then(check)}
          />
        </>
      ) : (
        <ConnectionStatus load={check} />
      )}
    </Stack>
  );
}
