"use client";

import { useEffect, useId, useRef, type ReactNode } from "react";
import { Button } from "./button";
import { focusRing } from "./styles";

export function Modal({ title, children, footer, onClose, busy = false, size = "default" }: {
  title: ReactNode; children: ReactNode; footer: ReactNode; onClose: () => void; busy?: boolean; size?: "default" | "compact" | "wide";
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialog?.showModal();
    return () => {
      dialog?.close();
      queueMicrotask(() => { if (!dialog?.isConnected && opener?.isConnected) opener.focus({ preventScroll: true }); });
    };
  }, []);
  return <dialog ref={ref} aria-labelledby={titleId} aria-busy={busy}
    className={`m-auto w-[calc(100vw-2rem)] ${size === "compact" ? "max-w-[480px]" : size === "wide" ? "max-w-[896px]" : "max-w-[640px]"} overflow-hidden rounded-2xl border border-pororo-border bg-white p-0 text-pororo-ink shadow-xl backdrop:bg-[#032F3D]/45`}
    onCancel={(event) => { event.preventDefault(); if (!busy) onClose(); }}
    onKeyDown={(event) => {
      if (event.key !== "Tab") return;
      const items = Array.from(event.currentTarget.querySelectorAll<HTMLElement>("button, input, select, textarea, [tabindex]"))
        .filter((item) => item.tabIndex >= 0 && !item.matches(":disabled") && item.getClientRects().length > 0);
      if (!items.length) { event.preventDefault(); event.currentTarget.focus(); return; }
      if (event.shiftKey && document.activeElement === items[0]) {
        event.preventDefault(); items.at(-1)?.focus();
      } else if (!event.shiftKey && document.activeElement === items.at(-1)) {
        event.preventDefault(); items[0]?.focus();
      }
    }}
    onClick={(event) => {
      if (event.target !== event.currentTarget || busy) return;
      const rect = event.currentTarget.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) onClose();
    }}>
    <div className="flex max-h-[calc(100dvh-2rem)] flex-col">
      <div className="flex shrink-0 items-center justify-between gap-4 border-b border-pororo-border px-5 py-4 sm:px-6">
        <h2 id={titleId} className="text-xl font-extrabold">{title}</h2>
        <button type="button" aria-label="Đóng modal" disabled={busy} onClick={onClose} className={`grid h-9 w-9 shrink-0 place-items-center rounded-lg hover:bg-pororo-hover disabled:opacity-50 ${focusRing}`}>
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-5 w-5 stroke-current" strokeWidth="2" strokeLinecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg>
        </button>
      </div>
      <div className="min-h-0 overflow-y-auto px-5 py-5 sm:px-6">{children}</div>
      <div className="flex shrink-0 justify-end gap-3 border-t border-pororo-border px-5 py-4 sm:px-6">{footer}</div>
    </div>
  </dialog>;
}


export function ConfirmDialog({ title, children, onClose, onConfirm, confirmLabel, cancelLabel = "Hủy", busy = false, size = "default", confirmVariant = "danger", confirmDisabled = false }: {
  title: string; children: ReactNode; onClose: () => void; onConfirm: () => void | Promise<void>;
  confirmLabel: string; cancelLabel?: string; busy?: boolean;
  size?: "default" | "compact"; confirmVariant?: "primary" | "danger"; confirmDisabled?: boolean;
}) {
  return <Modal title={title} busy={busy} size={size} onClose={onClose} footer={<>
    <Button variant="secondary" disabled={busy} onClick={onClose}>{cancelLabel}</Button>
    <Button variant={confirmVariant} disabled={busy || confirmDisabled} onClick={onConfirm}>{confirmLabel}</Button>
  </>}>{children}</Modal>;
}
