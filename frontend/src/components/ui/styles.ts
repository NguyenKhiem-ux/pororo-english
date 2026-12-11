export const focusRing = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pororo-active";

export const buttonStyles = {
  primary: `rounded-lg bg-pororo-active px-4 py-2.5 text-sm font-bold text-white transition hover:bg-pororo-ink disabled:cursor-wait disabled:opacity-60 ${focusRing}`,
  secondary: `rounded-lg border border-pororo-border bg-white px-4 py-2.5 text-sm font-semibold transition hover:bg-pororo-hover disabled:opacity-50 ${focusRing}`,
  danger: `rounded-lg bg-red-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-red-800 disabled:cursor-wait disabled:opacity-60 ${focusRing}`,
};

export const formControlClass = "w-full rounded-lg border border-pororo-border! bg-white px-3 py-2.5 text-sm text-pororo-ink! outline-none focus:ring-2 focus:ring-pororo-active/25";

export const tableStyles = {
  row: "border-t border-pororo-border even:bg-pororo-content/50 hover:bg-pororo-hover/40",
  cell: "px-5 py-4",
  numberCell: "px-5 py-4 text-center tabular-nums",
  indexCell: "px-5 py-4 text-center text-pororo-ink/75",
  actionCell: "px-5 py-3 text-center",
};
