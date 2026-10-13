import { Alert, Box, Button, Slider, Stack, TextField, Typography } from "@mui/material";
import { useState } from "react";

import { CannotSave, type Api, type Preparing, type Started } from "./api";
import { failureMessage, refusalMessage, uncitableMessage } from "./messages";
import { Fold } from "./ui";

type Props = Pick<Api, "startSession"> & {
  defaultShare: number;
  onOpen: (sessionId: number) => void;
  onCancel: () => void;
};

const count = (n: number) => n.toLocaleString("en-US");
const stem = (filename: string) => filename.replace(/\.pdf$/i, "");
const STATUS = { reading: "Reading…", ready: "Ready", refused: "Cannot be used" };

/** Choose the PDFs, name the session, watch the documents being prepared, then open it. */
export function NewSession({ startSession, defaultShare, onOpen, onCancel }: Props) {
  const [files, setFiles] = useState<File[]>([]);
  const [name, setName] = useState("");
  const [share, setShare] = useState<number | null>(null); // null: the setting, untouched
  const [preparing, setPreparing] = useState<Preparing[] | null>(null);
  const [started, setStarted] = useState<Started | null>(null);
  const [failure, setFailure] = useState<"cannot_save" | "upload" | null>(null);

  function choose(chosen: File[]) {
    const pdfs = chosen.filter((file) => file.name.toLowerCase().endsWith(".pdf"));
    if (pdfs.length === 0) return;
    setFiles(pdfs);
    setName(stem(pdfs[0].name));
    setStarted(null);
  }

  async function start() {
    setFailure(null);
    setPreparing([]);
    try {
      const result = await startSession(files, { name: name.trim(), shareCorrect: share }, (one) =>
        setPreparing((all) => [...(all ?? []).filter((other) => other.document !== one.document), one]),
      );
      setStarted(result);
      if (!result.session) setFiles([]);
    } catch (error) {
      setFailure(error instanceof CannotSave ? "cannot_save" : "upload");
    }
    setPreparing(null);
  }

  if (started?.session) {
    const { session, refused } = started;
    const warnings = [
      ...refused.map(refusalMessage),
      ...session.documents
        .filter((document) => document.uncitable_pages.length > 0)
        .map((document) => uncitableMessage(document.name, document.uncitable_pages)),
    ];
    return (
      <Stack spacing={2}>
        <Typography variant="h6" component="h3">
          {session.name} is ready
        </Typography>
        {warnings.length > 0 && (
          <Alert severity="warning">
            {warnings.map((warning) => (
              <div key={warning}>{warning}</div>
            ))}
          </Alert>
        )}
        {session.fits ? (
          <Typography>
            Your documents need about {count(session.tokens_needed)} tokens, which fits the reading length of{" "}
            {count(session.reading_length)}. This session reads the full text for every question.
          </Typography>
        ) : (
          <Alert severity="warning">
            {failureMessage({ error: "too_long", needed: session.tokens_needed, reading_length: session.reading_length })}
          </Alert>
        )}
        <Box>
          <Button variant="contained" onClick={() => onOpen(session.id)} autoFocus>
            Open session
          </Button>
        </Box>
      </Stack>
    );
  }

  if (preparing) {
    return (
      <Box role="status">
        <Typography gutterBottom>
          Preparing your documents. Long PDFs can take a minute.
        </Typography>
        <Box component="ul" role="list" aria-label="Your documents" sx={{ m: 0, pl: 3 }}>
          {files.map((file) => {
            const status = preparing.find((one) => one.document === file.name)?.status;
            return (
              <li key={file.name}>
                {file.name}: {status ? STATUS[status] : "Waiting"}
              </li>
            );
          })}
        </Box>
      </Box>
    );
  }

  return (
    <Stack spacing={2}>
      {started && (
        <Alert severity="error">
          {started.refused.map((refused) => (
            <div key={refused.name}>{refusalMessage(refused)}</div>
          ))}
        </Alert>
      )}
      {failure && (
        <Alert severity="error">
          {failure === "cannot_save"
            ? failureMessage({ error: "cannot_save" })
            : "The upload did not go through. Check that CT_Harness is still running, then try again."}
        </Alert>
      )}
      <Box
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          choose(Array.from(event.dataTransfer.files));
        }}
        sx={{ border: "2px dashed", borderColor: "divider", borderRadius: 1, p: 3, textAlign: "center" }}
      >
        <Typography gutterBottom>Drop your PDFs here, or</Typography>
        <Button variant={files.length ? "outlined" : "contained"} component="label" role={undefined}>
          Choose PDFs
          <input
            type="file"
            accept="application/pdf"
            multiple
            style={{ position: "absolute", width: 1, height: 1, opacity: 0 }}
            onChange={(event) => {
              choose(Array.from(event.target.files ?? []));
              event.target.value = "";
            }}
          />
        </Button>
      </Box>
      {files.length > 0 && (
        <>
          <Box component="ul" aria-label="Chosen documents" sx={{ m: 0, pl: 3 }}>
            {files.map((file) => (
              <li key={file.name}>{file.name}</li>
            ))}
          </Box>
          <Typography variant="body2" color="text.secondary">
            Documents cannot be added or removed once the session has started.
          </Typography>
          <TextField
            label="Session name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            slotProps={{ htmlInput: { maxLength: 200 } }}
          />
          <Fold summary="Advanced">
            <Typography>
              Share of correct answers in this session: {share ?? defaultShare}%
            </Typography>
            <Slider
              aria-label="Share of correct answers"
              getAriaValueText={(value) => `${value}%`}
              value={share ?? defaultShare}
              onChange={(_, value) => setShare(value as number)}
              min={0}
              max={100}
              step={5}
              sx={{ mx: 1, width: "calc(100% - 16px)" }}
            />
            <Typography variant="body2" color="text.secondary">
              The rest are planted. This cannot be changed after the session starts.
            </Typography>
          </Fold>
        </>
      )}
      <Stack direction="row" spacing={2}>
        <Button variant="contained" onClick={start} disabled={files.length === 0}>
          Start session
        </Button>
        <Button onClick={onCancel}>Cancel</Button>
      </Stack>
    </Stack>
  );
}
