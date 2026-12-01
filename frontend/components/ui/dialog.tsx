"use client";
import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

/** Native <dialog>: focus trap, Esc, inert background and focus return come from the platform. */
export function Dialog({ open, onClose, title, children, side = false }: { open: boolean; onClose: () => void; title: string; children: ReactNode; side?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current; if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog
      ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose(); }} aria-label={title}
      className={`m-auto max-h-[92dvh] w-[min(92vw,34rem)] rounded-dialog border border-line bg-surface p-0 text-fg shadow-overlay ${side ? "anim-sheet !m-0 !ml-auto h-dvh max-h-dvh w-[min(100vw,40rem)] rounded-none" : "anim-in"}`}
    >
      {open && (
        <div className="flex h-full flex-col">
          <div className="flex items-center justify-between border-b border-line px-5 py-3">
            <h2 className="heading-serif text-lg">{title}</h2>
            <button type="button" onClick={onClose} aria-label="Close dialog" className="grid size-10 place-items-center rounded-control hover:bg-paper"><X size={18} aria-hidden /></button>
          </div>
          <div className="overflow-y-auto p-5">{children}</div>
        </div>
      )}
    </dialog>
  );
}
