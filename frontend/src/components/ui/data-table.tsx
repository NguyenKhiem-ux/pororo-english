import type { ReactNode } from "react";
import { focusRing } from "./styles";

export type DataTableColumn = { key: string; label: ReactNode; className?: string };

export function DataTable({ caption, columns, children, scrollLabel }: {
  caption: string; columns: readonly DataTableColumn[]; children: ReactNode; scrollLabel?: string;
}) {
  return <div className={scrollLabel ? `overflow-x-auto ${focusRing}` : "overflow-x-auto"}
    role={scrollLabel ? "region" : undefined} aria-label={scrollLabel} tabIndex={scrollLabel ? 0 : undefined}>
    <table className="w-full min-w-[700px] border-collapse text-left text-sm">
      <caption className="sr-only">{caption}</caption>
      <thead className="bg-pororo-header"><tr>
        {columns.map((column) => <th key={column.key} scope="col" className={`${column.className ?? ""} px-5 py-4 font-bold`}>{column.label}</th>)}
      </tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>;
}
