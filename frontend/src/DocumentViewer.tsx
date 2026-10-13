import { Box, Button, Stack, Tab, Tabs, TextField, Typography } from "@mui/material";
import { type ComponentType, type ReactNode, useEffect, useRef, useState } from "react";

import type { Document, Line } from "./api";

export type PageProps = { url: string; page: number; zoom: number; children: ReactNode };

/** What the viewer is showing. Owned by the session screen so a citation can move it. */
export type View = {
  documentIndex: number;
  page: number;
  highlight: { from: number; to: number } | null;
};

type Props = {
  documents: Document[];
  view: View;
  onView: (view: View) => void;
  loadLines: (documentId: number, page: number) => Promise<Line[]>;
  fileUrl: (documentId: number) => string;
  Page: ComponentType<PageProps>;
};

const ZOOM_STEP = 0.25;
const ZOOM_MIN = 0.5;
const ZOOM_MAX = 3;
const percent = (fraction: number) => `${fraction * 100}%`;

export function DocumentViewer({ documents, view, onView, loadLines, fileUrl, Page }: Props) {
  const { documentIndex, page, highlight } = view;
  const [zoom, setZoom] = useState(1);
  const [loaded, setLoaded] = useState<{ key: string; lines: Line[] }>({ key: "", lines: [] });
  const firstHighlight = useRef<HTMLDivElement>(null);
  const document = documents[documentIndex];
  const key = `${document.id}/${page}`;
  const lines = loaded.key === key ? loaded.lines : []; // never show another page's lines

  useEffect(() => {
    let current = true;
    loadLines(document.id, page).then(
      (lines) => current && setLoaded({ key, lines }),
      () => current && setLoaded({ key, lines: [] }),
    );
    return () => {
      current = false;
    };
  }, [loadLines, document.id, page, key]);

  const highlightShown = highlight !== null && lines.length > 0;
  useEffect(() => {
    if (highlightShown) firstHighlight.current?.scrollIntoView?.({ block: "center", behavior: "smooth" });
  }, [highlightShown, highlight?.from, key]);

  const show = (nextDocumentIndex: number, nextPage: number) =>
    onView({ documentIndex: nextDocumentIndex, page: nextPage, highlight: null });
  const isHighlighted = (line: number) => highlight !== null && line >= highlight.from && line <= highlight.to;

  return (
    <Stack spacing={1}>
      {documents.length > 1 && (
        <Tabs
          value={documentIndex}
          onChange={(_, index: number) => show(index, 1)}
          variant="scrollable"
          aria-label="Documents"
        >
          {documents.map((each) => (
            <Tab key={each.id} label={each.name} sx={{ textTransform: "none" }} />
          ))}
        </Tabs>
      )}

      <Stack direction="row" spacing={1} sx={{ alignItems: "center", flexWrap: "wrap" }}>
        <Button aria-label="Previous page" disabled={page <= 1} onClick={() => show(documentIndex, page - 1)}>
          ‹ Previous
        </Button>
        <PageInput
          page={page}
          pageCount={document.page_count}
          onPage={(wanted) => show(documentIndex, wanted)}
        />
        <Typography>of {document.page_count}</Typography>
        <Button
          aria-label="Next page"
          disabled={page >= document.page_count}
          onClick={() => show(documentIndex, page + 1)}
        >
          Next ›
        </Button>
        <Box sx={{ flexGrow: 1 }} />
        <Button aria-label="Zoom out" disabled={zoom <= ZOOM_MIN} onClick={() => setZoom(zoom - ZOOM_STEP)}>
          −
        </Button>
        <Typography aria-live="polite" sx={{ minWidth: 48, textAlign: "center" }}>
          {zoom * 100}%
        </Typography>
        <Button aria-label="Zoom in" disabled={zoom >= ZOOM_MAX} onClick={() => setZoom(zoom + ZOOM_STEP)}>
          +
        </Button>
      </Stack>

      <Box sx={{ overflow: "auto", bgcolor: "grey.200", p: 2 }}>
        <Page url={fileUrl(document.id)} page={page} zoom={zoom}>
          {lines.map(({ line, box }) => (
            <Box key={line}>
              {isHighlighted(line) && (
                <Box
                  data-testid="highlight"
                  ref={line === highlight?.from ? firstHighlight : undefined}
                  sx={{
                    position: "absolute",
                    left: percent(box.left),
                    top: percent(box.top),
                    width: percent(box.width),
                    height: percent(box.height),
                    bgcolor: "rgba(255, 213, 0, 0.4)",
                    pointerEvents: "none",
                  }}
                />
              )}
              <Box
                component="button"
                aria-label={`Line ${line}`}
                aria-pressed={isHighlighted(line)}
                onClick={() =>
                  onView({
                    ...view,
                    highlight:
                      highlight?.from === line && highlight.to === line ? null : { from: line, to: line },
                  })
                }
                sx={{
                  position: "absolute",
                  left: percent(box.left),
                  top: percent(box.top),
                  height: percent(box.height),
                  transform: "translateX(-100%)",
                  px: "3px",
                  border: 0,
                  bgcolor: "transparent",
                  color: "grey.700",
                  font: "10px/1 monospace",
                  cursor: "pointer",
                  "&[aria-pressed=true]": { color: "common.black", fontWeight: "bold" },
                }}
              >
                <span>{line}</span>
              </Box>
            </Box>
          ))}
        </Page>
      </Box>
    </Stack>
  );
}

function PageInput(props: { page: number; pageCount: number; onPage: (page: number) => void }) {
  // What was typed counts only for the page it was typed on; once the page changes, show the real one.
  const [typed, setTyped] = useState({ onPage: props.page, text: String(props.page) });
  const text = typed.onPage === props.page ? typed.text : String(props.page);

  function commit() {
    const wanted = Number(text);
    if (Number.isInteger(wanted) && wanted >= 1 && wanted <= props.pageCount) props.onPage(wanted);
    else setTyped({ onPage: props.page, text: String(props.page) });
  }

  return (
    <TextField
      label="Page"
      type="number"
      size="small"
      value={text}
      onChange={(event) => setTyped({ onPage: props.page, text: event.target.value })}
      onBlur={commit}
      onKeyDown={(event) => event.key === "Enter" && commit()}
      sx={{ width: 90 }}
      slotProps={{ htmlInput: { min: 1, max: props.pageCount } }}
    />
  );
}
