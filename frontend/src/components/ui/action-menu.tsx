"use client";

import { Fragment, useEffect, useRef, type ComponentProps } from "react";
import { createPortal } from "react-dom";
import { focusRing } from "./styles";

type ActionMenuItem = { id: string; label: string; danger?: boolean; separator?: boolean; onSelect: () => void };

export function ActionMenuTrigger({ className = "", ...props }: Omit<ComponentProps<"button">, "children"> & { "aria-label": string }) {
  return <button type="button" aria-haspopup="menu" className={`inline-grid h-9 w-9 place-items-center rounded-lg text-2xl font-bold hover:bg-pororo-hover ${focusRing} ${className}`} {...props}>⋯</button>;
}

export function ActionMenu({ id, ariaLabel, anchor, items, onClose }: {
  id: string; ariaLabel: string; anchor: HTMLButtonElement; items: readonly ActionMenuItem[]; onClose: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const rect = anchor.getBoundingClientRect();
  const anchorTop = rect.top, anchorLeft = rect.left;
  const left = Math.max(8, Math.min(rect.right - 200, window.innerWidth - 208));
  const menuHeight = Math.max(152, items.length * 40 + 14 + items.filter((item) => item.separator).length * 9);
  const top = rect.bottom + menuHeight > window.innerHeight ? Math.max(8, rect.top - menuHeight) : rect.bottom + 6;
  useEffect(() => {
    ref.current?.querySelector<HTMLButtonElement>("button")?.focus({ preventScroll: true });
    function scroll(event: Event) {
      const target = event.target;
      // Caret movement in a search field and scrolling inside the menu do not move its anchor.
      if (target instanceof Node && (ref.current?.contains(target) || target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement)) return;
      // Ignore queued focus-scroll events when the anchor has already settled at this position.
      const current = anchor.getBoundingClientRect();
      if (current.top !== anchorTop || current.left !== anchorLeft) onClose();
    }
    function outside(event: PointerEvent) {
      if (!ref.current?.contains(event.target as Node) && !anchor.contains(event.target as Node)) onClose();
    }
    function escape(event: KeyboardEvent) {
      if (event.key === "Escape") { event.preventDefault(); onClose(); anchor.focus(); }
    }
    window.addEventListener("pointerdown", outside);
    window.addEventListener("keydown", escape);
    window.addEventListener("scroll", scroll, true);
    window.addEventListener("resize", onClose);
    return () => {
      window.removeEventListener("pointerdown", outside);
      window.removeEventListener("keydown", escape);
      window.removeEventListener("scroll", scroll, true);
      window.removeEventListener("resize", onClose);
    };
  }, [anchor, onClose, anchorTop, anchorLeft]);
  return createPortal(<div ref={ref} id={id} role="menu" aria-label={ariaLabel} style={{ left, top, maxHeight: "calc(100dvh - 16px)" }}
    className="fixed z-[60] w-[200px] overflow-y-auto rounded-xl border border-pororo-border bg-white p-1.5 text-pororo-ink shadow-lg"
    onKeyDown={(event) => {
      const buttons = Array.from(ref.current?.querySelectorAll<HTMLButtonElement>("button") ?? []);
      const current = buttons.indexOf(document.activeElement as HTMLButtonElement);
      if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
        event.preventDefault();
        const next = event.key === "Home" ? 0 : event.key === "End" ? buttons.length - 1 : (current + (event.key === "ArrowDown" ? 1 : -1) + buttons.length) % buttons.length;
        buttons[next]?.focus();
      }
      if (event.key === "Tab") { anchor.focus(); onClose(); }
    }}>
    {items.map((item) => <Fragment key={item.id}>
      {item.separator && <div role="separator" className="mx-1 my-1 border-t border-pororo-border" />}
      <button role="menuitem" type="button"
      className={`block w-full rounded-lg px-3 py-2.5 text-left text-sm font-medium hover:bg-pororo-hover ${item.danger ? "text-red-700" : ""} ${focusRing}`}
      onClick={() => { anchor.focus(); onClose(); item.onSelect(); }}>{item.label}</button>
    </Fragment>)}
  </div>, document.body);
}
