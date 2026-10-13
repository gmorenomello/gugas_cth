import { Box, Button, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle } from "@mui/material";
import type { ReactNode } from "react";

/** A part that starts folded away, such as "Advanced". The browser's own disclosure element. */
export function Fold({ summary, children, onOpen }: { summary: string; children: ReactNode; onOpen?: () => void }) {
  return (
    <Box component="details" onToggle={(event) => (event.currentTarget as HTMLDetailsElement).open && onOpen?.()}>
      <Box component="summary" sx={{ cursor: "pointer", color: "text.secondary", py: 0.5 }}>
        {summary}
      </Box>
      <Box sx={{ pt: 1.5 }}>{children}</Box>
    </Box>
  );
}

type ConfirmProps = {
  open: boolean;
  title: string;
  children: ReactNode;
  action: string;
  onConfirm: () => void;
  onCancel: () => void;
};

/** Asks before something that cannot be undone. Cancel is the safe default. */
export function Confirm({ open, title, children, action, onConfirm, onCancel }: ConfirmProps) {
  return (
    <Dialog open={open} onClose={onCancel} aria-labelledby="confirm-title">
      <DialogTitle id="confirm-title">{title}</DialogTitle>
      <DialogContent>
        <DialogContentText>{children}</DialogContentText>
      </DialogContent>
      <DialogActions>
        <Button onClick={onCancel} autoFocus>
          Cancel
        </Button>
        <Button onClick={onConfirm} color="error">
          {action}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
