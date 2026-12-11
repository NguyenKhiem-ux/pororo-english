import type { ReactNode } from "react";
import { focusRing } from "@/components/ui/styles";
import { formatDate, shiftLabels, shiftShortLabels, weekdayLabel, type ShiftCode, type WeekSession } from "./schedule-utils";

const shifts: readonly ShiftCode[] = ["evening_1", "evening_2"];

export function WeeklyScheduleGrid<T extends WeekSession>({ days, today, items, label, caption, showToday, compact = false, renderSession }: {
  days: string[];
  today: string;
  items: readonly T[];
  label: string;
  caption: string;
  showToday?: boolean;
  compact?: boolean;
  renderSession: (item: T) => ReactNode;
}) {
  const slots = new Map<string, T[]>();
  for (const item of items) {
    const key = `${item.session_date}|${item.shift_code}`;
    const slot = slots.get(key);
    if (slot) slot.push(item);
    else slots.set(key, [item]);
  }

  return <div className={`overflow-x-auto ${focusRing}`} role="region" aria-label={label + ", cuộn ngang để xem đủ các ngày"} tabIndex={0}>
    <table className={`w-full table-fixed border-collapse text-left text-sm ${compact ? "min-w-[1024px]" : "min-w-[1180px]"}`}>
      <caption className="sr-only">{caption}</caption>
      <thead className="bg-pororo-header"><tr>
        <th scope="col" className="w-28 border-r border-pororo-border px-3 py-4">Ca học</th>
        {days.map((date) => <th key={date} scope="col" className={`border-l border-pororo-border px-2 py-3 text-center ${date === today ? "bg-pororo-hover" : ""}`} aria-current={date === today ? "date" : undefined}>
          <span className="block">{weekdayLabel(date)}{date === today && !showToday && <span className="sr-only">, hôm nay</span>}</span>
          <span className="mt-1 block text-xs font-normal tabular-nums">{formatDate(date)}</span>
          {date === today && showToday && <span className="mt-1 inline-block rounded-full bg-pororo-active px-2 py-0.5 text-xs font-bold text-white">Hôm nay</span>}
        </th>)}
      </tr></thead>
      <tbody>{shifts.map((shift) => <tr key={shift} className="border-t border-pororo-border">
        <th scope="row" className="bg-pororo-header px-3 py-4 align-top text-center">
          <span className="block">{shiftShortLabels[shift]}</span><span className="mt-1 block whitespace-nowrap text-xs font-normal">{shiftLabels[shift].split(" · ")[1]}</span>
        </th>
        {days.map((date) => <td key={date} className={`border-l border-pororo-border p-2 align-top ${date === today ? "bg-pororo-content" : ""}`}>
          <div className="space-y-2">{slots.get(`${date}|${shift}`)?.map(renderSession) ?? <span className="block py-6 text-center text-pororo-ink/50">—</span>}</div>
        </td>)}
      </tr>)}</tbody>
    </table>
  </div>;
}
