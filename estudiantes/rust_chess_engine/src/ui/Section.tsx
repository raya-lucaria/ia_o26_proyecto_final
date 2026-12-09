import { useState } from "react";
import type { ReactNode } from "react";

/** A collapsible section whose content is only mounted while open (so a busy log costs nothing when closed). */
export function Section({ title, children }: { title: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="section" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>{title}</summary>
      {open && children}
    </details>
  );
}
