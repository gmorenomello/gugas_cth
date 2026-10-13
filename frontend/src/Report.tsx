import { Alert, Box, Button, GlobalStyles, Link, Stack, Table, TableBody, TableCell, TableHead, TableRow, Typography } from "@mui/material";
import { useEffect, useState } from "react";

import type { Api, AskFailure, Passage, Report as ReportData } from "./api";
import { failureMessage } from "./messages";
import { citationLabel } from "./RoundPanel";

type Props = Pick<Api, "getReport" | "writeReport" | "reportUrl"> & {
  sessionId: number;
  onShowPassage: (passage: Passage) => void;
};

// On paper the report is the whole page: everything else on screen is left out.
const PRINT = { "@media print": { "body *": { visibility: "hidden" }, "#report, #report *": { visibility: "visible" }, "#report": { position: "absolute", left: 0, top: 0, width: "100%" } } };

function Part({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Box component="section" aria-label={title}>
      <Typography variant="subtitle1" component="h4" sx={{ fontWeight: 600 }} gutterBottom>
        {title}
      </Typography>
      {children}
    </Box>
  );
}

const Bullets = ({ lines }: { lines: string[] }) => (
  <Box component="ul" sx={{ m: 0, pl: 3 }}>
    {(lines.length ? lines : ["Nothing stood out."]).map((line) => (
      <Typography component="li" variant="body2" key={line}>
        {line}
      </Typography>
    ))}
  </Box>
);

/** How a closed session went: numbers and reading chosen by code, prose written by the model. */
export function Report({ sessionId, getReport, writeReport, reportUrl, onShowPassage }: Props) {
  const [report, setReport] = useState<ReportData | "unread" | null>(null);
  const [writing, setWriting] = useState(false);
  const [failure, setFailure] = useState<AskFailure | { error: "service" } | null>(null);

  async function write() {
    setWriting(true);
    setFailure(null);
    try {
      const written = await writeReport(sessionId);
      if ("error" in written) setFailure(written);
      else setReport(written);
    } catch {
      setFailure({ error: "service" });
    }
    setWriting(false);
  }
  useEffect(() => {
    let current = true;
    getReport(sessionId).then(
      (read) => {
        if (!current) return;
        setReport(read);
        // the first time a long enough session is looked at, the prose is written unasked
        if (read.enough && !read.prose) void write();
      },
      () => current && setReport("unread"),
    );
    return () => {
      current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per session
  }, [sessionId]);

  if (report === null) return <Typography role="status">Preparing your report…</Typography>;
  if (report === "unread") {
    return <Alert severity="error">The report could not be read. Restart CT_Harness, then open this session again.</Alert>;
  }
  const { judging, writing: written, session } = report.numbers;
  const notes = report.prose?.reading ?? [];
  const unanswered = session.unreliable + session.not_found;

  return (
    <Stack id="report" spacing={2.5} component="section" aria-label="Report" sx={{ p: 2, border: 1, borderColor: "divider", borderRadius: 1 }}>
      <GlobalStyles styles={PRINT} />
      <Stack direction="row" spacing={1} sx={{ alignItems: "center", flexWrap: "wrap" }} useFlexGap>
        <Typography variant="h6" component="h3" sx={{ flex: 1 }}>
          How you did
        </Typography>
        <Box sx={{ displayPrint: "none", display: "flex", gap: 1, flexWrap: "wrap" }}>
          {report.enough && (
            <Button onClick={write} disabled={writing}>
              Write again
            </Button>
          )}
          <Button component={Link} href={reportUrl(sessionId)} download>
            Download as Markdown
          </Button>
          <Button onClick={() => window.print()}>Print</Button>
        </Box>
      </Stack>

      <Part title="Judging the answers">
        <Table size="small" aria-label="How you judged the answers" sx={{ maxWidth: 480 }}>
          <TableHead>
            <TableRow>
              <TableCell>Kind of answer</TableCell>
              <TableCell align="right">You were right</TableCell>
              <TableCell align="right">You were wrong</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            <TableRow>
              <TableCell component="th" scope="row">
                Planted answers
              </TableCell>
              <TableCell align="right">{judging.planted_caught}</TableCell>
              <TableCell align="right">{judging.planted_missed}</TableCell>
            </TableRow>
            <TableRow>
              <TableCell component="th" scope="row">
                Correct answers
              </TableCell>
              <TableCell align="right">{judging.correct_confirmed}</TableCell>
              <TableCell align="right">{judging.correct_doubted}</TableCell>
            </TableRow>
          </TableBody>
        </Table>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
          A planted answer counts as caught with any verdict other than “correct”.
          {judging.planted_caught > 0 &&
            ` Of the ${judging.planted_caught} you caught, your verdict named the kind of mistake in ${judging.kind_matched}.`}
          {/* ponytail: only shown once omission plants exist; today every plant changes a fact */}
          {judging.omissions.caught + judging.omissions.missed > 0 &&
            ` Changed facts: ${judging.errors.caught} caught, ${judging.errors.missed} missed. Left-out parts: ${judging.omissions.caught} caught, ${judging.omissions.missed} missed.`}
        </Typography>
      </Part>

      <Part title="Writing the answer in your own words">
        <Bullets
          lines={[
            `Accepted on the first try: ${written.first_try}`,
            `Accepted on the second try: ${written.second_try}`,
            `Accepted on the third try: ${written.third_try}`,
            `Answer shown after three tries: ${written.answer_shown}`,
            `Asked to see the answer: ${written.skipped}`,
            `Disputed: ${written.disputed}`,
          ]}
        />
      </Part>

      <Part title="The session">
        <Bullets
          lines={[
            `${session.rounds} rounds, ${session.completed} completed`,
            `Answers that were planted: ${session.planted}; correct: ${session.correct}`,
            `Questions your documents did not cover: ${session.not_covered}`,
            `Questions with no reliable answer: ${unanswered}`,
            `Rounds abandoned: ${session.abandoned}`,
          ]}
        />
      </Part>

      {!report.enough && (
        <Typography variant="body2">
          You judged {session.judged} answers, which is too few to draw conclusions from. Strengths and weaknesses are
          written from {report.min_rounds} judged answers on.
        </Typography>
      )}
      {writing && (
        <Typography role="status" variant="body2">
          Writing your strengths and weaknesses… This can take a minute on a local model.
        </Typography>
      )}
      {failure && (
        <Alert severity="error" action={<Button color="inherit" onClick={write}>Try again</Button>}>
          The strengths and weaknesses were not written. {failureMessage(failure)}
        </Alert>
      )}
      {report.prose && (
        <>
          <Part title="Strengths">
            <Bullets lines={report.prose.strengths} />
          </Part>
          <Part title="Weaknesses">
            <Bullets lines={report.prose.weaknesses} />
          </Part>
        </>
      )}

      {report.reading.length > 0 && (
        <Part title="Recommended reading">
          <Stack spacing={1}>
            {report.reading.map((item, index) => (
              <Box key={item.round_id}>
                {item.passages.map((passage) => (
                  <Button key={`${passage.page}-${passage.line_from}`} size="small" onClick={() => onShowPassage(passage)} sx={{ textAlign: "left" }}>
                    {citationLabel(passage)}
                  </Button>
                ))}
                <Typography variant="body2">
                  “{item.question}” ({item.reasons.join(", ")}). {notes[index]}
                </Typography>
              </Box>
            ))}
          </Stack>
        </Part>
      )}

      {report.disputed.length > 0 && (
        <Part title="Disputed rounds">
          <Typography variant="body2" color="text.secondary" gutterBottom>
            You disagreed with the feedback on these. They count neither for nor against you.
          </Typography>
          <Stack spacing={1}>
            {report.disputed.map((item) => (
              <Box key={item.round_id}>
                {item.passages.map((passage) => (
                  <Button key={`${passage.page}-${passage.line_from}`} size="small" onClick={() => onShowPassage(passage)} sx={{ textAlign: "left" }}>
                    {citationLabel(passage)}
                  </Button>
                ))}
                <Typography variant="body2">
                  “{item.question}” You wrote: “{item.text}”
                </Typography>
              </Box>
            ))}
          </Stack>
        </Part>
      )}
    </Stack>
  );
}
