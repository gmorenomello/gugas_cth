import { Alert, Box, Button, LinearProgress, Stack, TextField, Typography } from "@mui/material";
import { useCallback, useEffect, useState } from "react";

import type { Api, Download, Models as ModelList } from "./api";

type Props = Pick<Api, "getModels" | "downloadModel"> & {
  model: string;
  onChoose: (name: string) => void;
  /** Tells the caller what is installed, each time the list is read. */
  onModels?: (models: ModelList) => void;
};

type Downloading = { name: string; progress: Download | null; failed: boolean };

const sameModel = (a: string, b: string) => (a.includes(":") ? a : `${a}:latest`) === (b.includes(":") ? b : `${b}:latest`);

/** Choosing among the installed models and downloading more. Used at first run and in Settings. */
export function Models({ getModels, downloadModel, model, onChoose, onModels }: Props) {
  const [models, setModels] = useState<ModelList | null>(null);
  const [downloading, setDownloading] = useState<Downloading | null>(null);
  const [typed, setTyped] = useState("");

  const refresh = useCallback(
    () =>
      getModels().then(
        (list) => {
          setModels(list);
          onModels?.(list);
        },
        () => setModels({ installed: [], shipped: [] }),
      ),
    [getModels, onModels],
  );
  useEffect(() => {
    refresh();
  }, [refresh]);

  async function download(name: string) {
    setDownloading({ name, progress: null, failed: false });
    const installed = await downloadModel(name, (progress) => setDownloading({ name, progress, failed: false })).catch(
      () => false,
    );
    if (!installed) return setDownloading({ name, progress: null, failed: true });
    setDownloading(null);
    setTyped("");
    await refresh();
    onChoose(name);
  }

  if (!models) return <Typography role="status">Looking for installed models…</Typography>;
  const chosen = models.installed.find((installed) => sameModel(installed.name, model));
  const suggestions = models.shipped.filter(
    (shipped) => !models.installed.some((installed) => sameModel(installed.name, shipped.name)),
  );
  const busy = downloading !== null && !downloading.failed;
  return (
    <Stack spacing={2}>
      {models.installed.length === 0 && (
        <Alert severity="info">No model is installed in Ollama yet. Download one below to begin.</Alert>
      )}
      <TextField
        select
        label="Model"
        value={model}
        onChange={(event) => onChoose(event.target.value)}
        slotProps={{ select: { native: true }, htmlInput: { "aria-label": "Model" } }}
        helperText="The model that answers, plants and checks. A change applies to the next question."
      >
        {!chosen && <option value={model}>{model} (not installed)</option>}
        {models.installed.map((installed) => (
          <option key={installed.name} value={installed.name}>
            {installed.name}
          </option>
        ))}
      </TextField>
      {chosen?.small && (
        <Alert severity="warning">
          {chosen.name} is smaller than the models CT_Harness was tested with. Its citations and its planted answers
          may be unreliable.
        </Alert>
      )}

      <Box>
        <Typography variant="subtitle2" component="h4" gutterBottom>
          Download a model
        </Typography>
        <Stack spacing={1.5}>
          {suggestions.map((shipped) => (
            <Stack key={shipped.name} direction="row" spacing={2} sx={{ alignItems: "center" }}>
              <Typography sx={{ flex: 1 }}>
                {shipped.label}, {shipped.size}. {shipped.note}
              </Typography>
              <Button
                variant="outlined"
                disabled={busy}
                aria-label={`Download ${shipped.label}`}
                onClick={() => download(shipped.name)}
              >
                Download
              </Button>
            </Stack>
          ))}
          <Stack direction="row" spacing={2} sx={{ alignItems: "flex-start" }}>
            <TextField
              size="small"
              label="Or type a model name"
              value={typed}
              disabled={busy}
              onChange={(event) => setTyped(event.target.value)}
              helperText="A name from ollama.com, such as gemma4:latest"
              sx={{ flex: 1 }}
            />
            <Button variant="outlined" disabled={busy || !typed.trim()} onClick={() => download(typed.trim())}>
              Download
            </Button>
          </Stack>
          {downloading && !downloading.failed && (
            <Box role="status">
              <Typography variant="body2" gutterBottom>
                Downloading {downloading.name}
                {downloading.progress?.percent != null && `: ${downloading.progress.percent}%`}. This can take a
                while; keep this window open.
              </Typography>
              <LinearProgress
                aria-label={`Downloading ${downloading.name}`}
                variant={downloading.progress?.percent != null ? "determinate" : "indeterminate"}
                value={downloading.progress?.percent ?? undefined}
              />
            </Box>
          )}
          {downloading?.failed && (
            <Alert
              severity="error"
              action={
                <Button color="inherit" size="small" onClick={() => download(downloading.name)}>
                  Try again
                </Button>
              }
            >
              The download of {downloading.name} did not finish. Check the model name, your internet connection and
              that there is free disk space, then try again. It may start from the beginning.
            </Alert>
          )}
        </Stack>
      </Box>
    </Stack>
  );
}
