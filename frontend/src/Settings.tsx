import { Alert, Box, Button, Divider, Slider, Stack, TextField, Typography } from "@mui/material";
import { useEffect, useState } from "react";

import type { Api, Models as ModelList, Settings as Values, SettingsChanges } from "./api";
import { ConnectionStatus } from "./ConnectionStatus";
import { Models } from "./Models";
import { Confirm, Fold } from "./ui";

type Props = {
  api: Pick<Api, "getSettings" | "saveSettings" | "resetSettings" | "getModels" | "downloadModel" | "getConnection">;
  onClose: () => void;
};

const EDITABLE = ["model", "reading_length", "share_correct", "own_words_threshold", "answer_prompt", "address", "api_key"] as const;
const count = (n: number) => n.toLocaleString("en-US");
const NEW_SESSIONS = "Applies to new sessions. Sessions already started keep what they had.";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Stack spacing={2} component="section">
      <Typography variant="h6" component="h3">
        {title}
      </Typography>
      {children}
    </Stack>
  );
}

export function Settings({ api, onClose }: Props) {
  const [saved, setSaved] = useState<Values | null>(null);
  const [form, setForm] = useState<Values | null>(null);
  const [models, setModels] = useState<ModelList | null>(null);
  const [state, setState] = useState<"editing" | "saved" | "failed" | "unloaded">("editing");
  const [resetting, setResetting] = useState(false);

  useEffect(() => {
    api.getSettings().then(
      (values) => {
        setSaved(values);
        setForm(values);
      },
      () => setState("unloaded"),
    );
  }, [api]);

  if (state === "unloaded") {
    return <Alert severity="error">The settings could not be read. Restart CT_Harness, then try again.</Alert>;
  }
  if (!form || !saved) return <Typography role="status">Reading your settings…</Typography>;

  const set = (changes: SettingsChanges) => {
    setForm({ ...form, ...changes });
    setState("editing");
  };
  const changes = Object.fromEntries(
    EDITABLE.filter((name) => form[name] !== saved[name]).map((name) => [name, form[name]]),
  ) as SettingsChanges;
  const number = (text: string) => Number(text) || 0;

  async function save() {
    try {
      const values = await api.saveSettings(changes);
      setSaved(values);
      setForm(values);
      setState("saved");
    } catch {
      setState("failed");
    }
  }

  async function reset() {
    setResetting(false);
    const values = await api.resetSettings();
    setSaved(values);
    setForm(values);
    setState("saved");
  }

  const chosen = models?.installed.find((installed) => installed.name === form.model);
  return (
    <Stack spacing={3} divider={<Divider />}>
      <Section title="Connection">
        <ConnectionStatus key={saved.address + saved.api_key} load={api.getConnection} />
        {saved.off_machine && (
          <Alert severity="warning">
            Ollama is not on this computer: your documents and questions are sent to {new URL(saved.address).hostname}.
          </Alert>
        )}
        <Fold summary="Advanced">
          <Stack spacing={2}>
            <TextField
              label="Ollama address"
              value={form.address}
              onChange={(event) => set({ address: event.target.value })}
              helperText="Where Ollama runs. Change it only if Ollama is on another computer."
            />
            <TextField
              label="API key"
              type="password"
              value={form.api_key}
              onChange={(event) => set({ api_key: event.target.value })}
              helperText="Only needed for an Ollama that asks for one. Stored on this computer."
            />
          </Stack>
        </Fold>
      </Section>

      <Section title="Models">
        <Models
          getModels={api.getModels}
          downloadModel={api.downloadModel}
          model={form.model}
          onChoose={(model) => set({ model })}
          onModels={setModels}
        />
        <Fold summary="Advanced">
          <TextField
            label="Reading length"
            type="number"
            value={form.reading_length}
            onChange={(event) => set({ reading_length: number(event.target.value) })}
            slotProps={{ htmlInput: { min: 2048, step: 1024 } }}
            helperText={
              "How many tokens the model reads at once. Your documents must fit in it. A larger value needs more memory. " +
              (chosen?.context_length ? `${chosen.name} can read up to ${count(chosen.context_length)} tokens.` : "")
            }
          />
        </Fold>
      </Section>

      <Section title="Study">
        <Box>
          <Typography>Share of correct answers: {form.share_correct}%</Typography>
          <Slider
            aria-label="Share of correct answers"
            getAriaValueText={(value) => `${value}%`}
            value={form.share_correct}
            onChange={(_, value) => set({ share_correct: value as number })}
            min={0}
            max={100}
            step={5}
            sx={{ mx: 1, width: "calc(100% - 16px)" }}
          />
          <Typography variant="body2" color="text.secondary">
            The rest of the answers are planted: made wrong on purpose. At 0% every answer is planted, at 100% none
            is. {NEW_SESSIONS}
          </Typography>
        </Box>
        <Fold summary="Advanced">
          <TextField
            label="Own-words threshold (%)"
            type="number"
            value={form.own_words_threshold}
            onChange={(event) => set({ own_words_threshold: number(event.target.value) })}
            slotProps={{ htmlInput: { min: 0, max: 100, step: 5 } }}
            helperText={`An answer you write is rejected as copied when more than this share of its words is taken straight from the passage or the answer. ${NEW_SESSIONS}`}
          />
        </Fold>
      </Section>

      <Section title="Prompts">
        <TextField
          label="How answers are written"
          multiline
          minRows={3}
          value={form.answer_prompt}
          onChange={(event) => set({ answer_prompt: event.target.value })}
          slotProps={{ htmlInput: { maxLength: form.prompt_limit } }}
          helperText={`${count(form.answer_prompt.length)} of ${count(form.prompt_limit)} characters. Tone, length and language of the answers. An empty box means the default. ${NEW_SESSIONS}`}
        />
        <Box>
          <Button
            size="small"
            disabled={form.answer_prompt === form.answer_prompt_default}
            onClick={() => set({ answer_prompt: form.answer_prompt_default })}
          >
            Restore default
          </Button>
        </Box>
        <Fold summary="What the system always adds">
          <Typography variant="body2" color="text.secondary" gutterBottom>
            This part comes first and cannot be changed. Your text above is used only to write the answer; it never
            reaches the steps that plant, check or grade.
          </Typography>
          <Typography variant="body2" component="pre" sx={{ whiteSpace: "pre-wrap", fontFamily: "monospace", m: 0 }}>
            {form.answer_prompt_fixed}
          </Typography>
        </Fold>
      </Section>

      <Stack spacing={2}>
        {state === "failed" && (
          <Alert severity="error">
            Your changes were not saved. Check the values: the address must start with http:// or https://, and the
            reading length must be at least 2,048. Then save again.
          </Alert>
        )}
        <Stack direction="row" spacing={2} sx={{ alignItems: "center" }}>
          {/* never disabled: a button that disables itself when pressed drops the keyboard focus */}
          <Button variant="contained" onClick={save}>
            Save
          </Button>
          <Button onClick={onClose}>Close</Button>
          {state === "saved" && <Typography role="status">Saved.</Typography>}
          <Box sx={{ flex: 1 }} />
          <Button color="error" onClick={() => setResetting(true)}>
            Reset all settings
          </Button>
        </Stack>
      </Stack>
      <Confirm
        open={resetting}
        title="Reset all settings?"
        action="Reset"
        onConfirm={reset}
        onCancel={() => setResetting(false)}
      >
        Every setting goes back to its default, including your prompt. Your sessions are not touched.
      </Confirm>
    </Stack>
  );
}
