import { Box } from "@mui/material";
import * as pdfjs from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { useEffect, useRef, useState } from "react";

import type { PageProps } from "./DocumentViewer";

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;

const BASE_SCALE = 1.3; // what "100%" means: comfortable reading width on a laptop
const open = new Map<string, Promise<pdfjs.PDFDocumentProxy>>();
const load = (url: string) => open.get(url) ?? open.set(url, pdfjs.getDocument({ url }).promise).get(url)!;

/** One PDF page drawn by PDF.js. Children are laid over it, positioned in fractions of the page. */
export function PdfPage({ url, page, zoom, children }: PageProps) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [size, setSize] = useState<{ width: number; height: number } | null>(null);

  useEffect(() => {
    let task: pdfjs.RenderTask | undefined;
    let current = true;
    load(url)
      .then((document) => document.getPage(page))
      .then((pdfPage) => {
        if (!current || !canvas.current) return;
        const viewport = pdfPage.getViewport({ scale: BASE_SCALE * zoom });
        const density = window.devicePixelRatio || 1;
        canvas.current.width = viewport.width * density;
        canvas.current.height = viewport.height * density;
        setSize({ width: viewport.width, height: viewport.height });
        task = pdfPage.render({
          canvas: canvas.current,
          viewport,
          transform: [density, 0, 0, density, 0, 0],
        });
        return task.promise;
      })
      .catch(() => undefined); // a cancelled render is expected when the page changes quickly
    return () => {
      current = false;
      task?.cancel();
    };
  }, [url, page, zoom]);

  return (
    <Box sx={{ position: "relative", mx: "auto", bgcolor: "common.white", boxShadow: 2, ...size }}>
      <canvas ref={canvas} role="img" aria-label={`Page ${page}`} style={{ width: "100%", height: "100%" }} />
      {size && children}
    </Box>
  );
}
