import { Box, Button, Stack, Tab, Tabs, TextField, Typography } from "@mui/material";
import { type ComponentType, type ReactNode, useEffect, useState } from "react";

import type { Document, Line } from "./api";

export type PageProps = { url: string; page: number; zoom: number; children: ReactNode };

type Props = {
  documents: Document[];
  loadLines: (documentId: number, page: number) => Promise<Line[]>;
  fileUrl: (documentId: number) => string;
  Page: ComponentType<PageProps>;
};

const ZOOM_STEP = 0.25;
const ZOOM_MIN = 0.5;
const ZOOM_MAX = 3;
const percent = (fraction: number) => `${fraction * 100}%`;

export function DocumentViewer({ documents, loadLines, fileUrl, Page }: Props) {
  const [documentIndex, setDocumentIndex] = useState(0);
  const [page, setPage] = useState(1);
  const [typedPage, setTypedPage] = useState("1");
  const [zoom, setZoom] = useState(1);
  const [lines, setLines] = useState<Line[]>([]);
  const [highlighted, setHighlighted] = useState<number | null>(null);
  const document = documents[documentIndex];

  useEffect(() => {
    let current = true;
    loadLines(document.id, page).then(
      (loaded) => current && setLines(loaded),
      () => current && setLines([]),
    );
    return () => {
      current = false;
    };
  }, [loadLines, document.id, page]);

  function show(nextDocumentIndex: number, nextPage: number) {
    setDocumentIndex(nextDocumentIndex);
    setPage(nextPage);
    setTypedPage(String(nextPage));
    setHighlighted(null);
    setLines([]);
  }

  function commitTypedPage() {
    const wanted = Number(typedPage);
    const exists = Number.isInteger(wanted) && wanted >= 1 && wanted <= document.page_count;
    show(documentIndex, exists ? wanted : page);
  }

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
        <TextField
          label="Page"
          type="number"
          size="small"
          value={typedPage}
          onChange={(event) => setTypedPage(event.target.value)}
          onBlur={commitTypedPage}
          onKeyDown={(event) => event.key === "Enter" && commitTypedPage()}
          sx={{ width: 90 }}
          slotProps={{ htmlInput: { min: 1, max: document.page_count } }}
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
              {highlighted === line && (
                <Box
                  data-testid="highlight"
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
                aria-pressed={highlighted === line}
                onClick={() => setHighlighted(highlighted === line ? null : line)}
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
