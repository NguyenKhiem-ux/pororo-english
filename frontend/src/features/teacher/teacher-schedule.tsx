"use client";

import { useEffect, useMemo, useState } from "react";
import { errorMessage } from "@/components/shared/portal-shared";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { focusRing, tableStyles } from "@/components/ui/styles";
import { apiRequest } from "@/lib/api/admin-api";
import { SessionBadge, SessionSummary, sessionStates, sessionWarning } from "@/features/scheduling/admin-session-ui";
import { WeeklyScheduleGrid } from "@/features/scheduling/weekly-schedule-grid";
import {
  addDays, formatDate, formatDateTime, mondayOf, shiftLabels, shiftShortLabels, vietnamToday, weekdayLabel,
  type ManagedSession,
} from "@/features/scheduling/schedule-utils";

const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-12 text-center" },
  { key: "date", label: "Ngày / Ca", className: "whitespace-nowrap" },
  { key: "class", label: "Lớp học" },
  { key: "room", label: "Phòng học" },
  { key: "kind", label: "Loại buổi", className: "whitespace-nowrap" },
  { key: "status", label: "Trạng thái", className: "whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "text-center whitespace-nowrap" },
];
const cell = `${tableStyles.cell} align-middle`;

export default function TeacherSchedule({ token, initialClass, onAttend }: {
  token: string; initialClass?: { id: string; name: string }; onAttend: (classId: string, sessionId: string) => void;
}) {
  const [week, setWeek] = useState(() => mondayOf(vietnamToday()));
  const [mode, setMode] = useState<"week" | "list">("week");
  const [selectedClass, setSelectedClass] = useState<{ id: string; name: string } | null>(initialClass ?? null);
  const [day, setDay] = useState("");
  const [requestedPage, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<{ key: string; items: ManagedSession[]; error: string }>({ key: "", items: [], error: "" });
  const [detail, setDetail] = useState<ManagedSession | null>(null);
  const [at, setAt] = useState(() => Date.now());
  const key = `${token}|${week}|${revision}`;
  const loading = data.key !== key;
  const error = loading ? "" : data.error;
  const today = vietnamToday(at);
  const days = useMemo(() => Array.from({ length: 7 }, (_, index) => addDays(week, index)), [week]);

  useEffect(() => {
    const controller = new AbortController();
    apiRequest<{ items: ManagedSession[]; total: number }>(token, `/scheduling/week?week_start=${week}`, { signal: controller.signal })
      .then(({ items }) => { if (!controller.signal.aborted) setData({ key, items, error: "" }); })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setData({ key, items: [], error: errorMessage(cause) }); });
    return () => controller.abort();
  }, [token, week, key]);

  useEffect(() => {
    const timer = window.setInterval(() => setAt(Date.now()), 30_000);
    return () => window.clearInterval(timer);
  }, []);

  const classes = useMemo(() => {
    const options = new Map<string, { id: string; name: string }>();
    if (selectedClass) options.set(selectedClass.id, selectedClass);
    if (!loading && !error) data.items.forEach((item) => options.set(item.class_id, { id: item.class_id, name: item.class_name }));
    return Array.from(options.values()).sort((a, b) => a.name.localeCompare(b.name, "vi"));
  }, [data.items, loading, error, selectedClass]);

  const sessions = useMemo(() => loading || error ? [] : data.items
    .filter((item) => (!selectedClass || item.class_id === selectedClass.id) && (!day || item.session_date === day))
    .sort((a, b) => a.session_date.localeCompare(b.session_date) || a.shift_code.localeCompare(b.shift_code) || a.id.localeCompare(b.id)),
  [data.items, loading, error, selectedClass, day]);
  const page = Math.min(requestedPage, Math.max(1, Math.ceil(sessions.length / pageSize)));
  const offset = (page - 1) * pageSize;
  const rows = sessions.slice(offset, offset + pageSize);

  function changeWeek(value: string) {
    if (!value) return;
    setWeek(mondayOf(value)); setDay(""); setPage(1);
  }

  return <section className="space-y-5 text-pororo-ink">
    <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Lịch dạy</h2>
      <p className="mt-1 text-sm text-pororo-ink/75">Theo dõi lịch giảng dạy và các buổi học được phân công.</p></div>
    <div className="overflow-hidden rounded-2xl border border-pororo-border bg-pororo-card">
      <div className="space-y-4 border-b border-pororo-border p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" aria-label="Tuần trước" onClick={() => changeWeek(addDays(week, -7))} className="px-3">
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5"><path d="m15 5-7 7 7 7" /></svg>
            </Button>
            <p className="text-sm font-semibold tabular-nums" aria-live="polite">{formatDate(week)} – {formatDate(addDays(week, 6))}</p>
            <Button variant="secondary" aria-label="Tuần sau" onClick={() => changeWeek(addDays(week, 7))} className="px-3">
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5"><path d="m9 5 7 7-7 7" /></svg>
            </Button>
            <Button variant="secondary" onClick={() => changeWeek(today)}>Tuần này</Button>
          </div>
          <div role="group" aria-label="Chế độ hiển thị lịch dạy" className="flex gap-2">
            <Button variant={mode === "week" ? "primary" : "secondary"} aria-pressed={mode === "week"} onClick={() => setMode("week")}>Lịch tuần</Button>
            <Button variant={mode === "list" ? "primary" : "secondary"} aria-pressed={mode === "list"} onClick={() => setMode("list")}>Danh sách</Button>
          </div>
        </div>
        <div className="grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-[1fr_1.3fr_1.3fr_auto]">
          <label className="space-y-2 text-sm font-semibold">Chọn ngày để chuyển tuần
            <Input type="date" name="teaching-week" value={week} onChange={(event) => changeWeek(event.target.value)} />
          </label>
          <label className="space-y-2 text-sm font-semibold">Lớp học
            <Select name="teaching-class" value={selectedClass?.id ?? ""} onChange={(event) => { setSelectedClass(classes.find((item) => item.id === event.target.value) ?? null); setPage(1); }}>
              <option value="">Tất cả lớp trong tuần</option>
              {classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </Select>
          </label>
          <label className="space-y-2 text-sm font-semibold">Ngày học
            <Select name="teaching-day" value={day} onChange={(event) => { setDay(event.target.value); setPage(1); }}>
              <option value="">Cả tuần</option>
              {days.map((date) => <option key={date} value={date}>{weekdayLabel(date)}, {formatDate(date)}</option>)}
            </Select>
          </label>
          <Button variant="secondary" disabled={loading} onClick={() => setRevision((value) => value + 1)}>Tải lại</Button>
        </div>
      </div>
      <div aria-busy={loading}>
        {loading ? <p role="status" className="p-6 text-center text-sm">Đang tải lịch dạy…</p> : error ? <div role="alert" className="m-4 flex flex-wrap items-center gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          <p className="min-w-0 flex-1 break-words">{error}</p><Button variant="secondary" onClick={() => setRevision((value) => value + 1)}>Thử lại</Button>
        </div> : <>
          <p role="status" className="px-4 py-3 text-sm text-pororo-ink/75 sm:px-5">{sessions.length ? `${sessions.length} buổi dạy trong phạm vi đang chọn.` : "Không có buổi dạy trong tuần và bộ lọc đã chọn."}</p>
          <p className="px-4 pb-3 text-xs text-pororo-ink/75 sm:hidden">Vuốt ngang để xem đầy đủ lịch dạy.</p>
          {mode === "week" ? <>
            <WeeklyScheduleGrid days={days} today={today} items={sessions} label="Lịch dạy trong tuần"
              caption={`Lịch dạy từ ${formatDate(week)} đến ${formatDate(addDays(week, 6))}; chọn buổi học để xem chi tiết.`}
              renderSession={(item) => <button key={item.id} type="button" onClick={() => setDetail(item)}
                aria-label={`Xem chi tiết ${item.class_name}, ${weekdayLabel(item.session_date)}, ${formatDate(item.session_date)}, ${shiftLabels[item.shift_code]}`}
                className={`block w-full space-y-2 rounded-lg border border-pororo-border bg-pororo-card p-2 text-left hover:bg-pororo-hover/40 ${focusRing}`}>
                <span className="block break-words font-bold">{item.class_name}</span>
                <span className="block break-words text-xs">Phòng: {item.room_name || "Chưa có thông tin"}</span>
                <span className="block text-xs text-pororo-ink/75">{item.makeup_for_session_id ? "Học bù" : "Chính khóa"}</span>
                <SessionBadge item={item} at={at} />
              </button>} />
            <div className="flex flex-wrap gap-x-4 gap-y-2 border-t border-pororo-border p-4 text-xs sm:px-5" aria-label="Chú thích trạng thái buổi học">
              {Object.entries(sessionStates).map(([state, { label, tone }]) => <span key={state} className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-semibold ${tone}`}><span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />{state === "taught" ? `${label} (đã xác nhận)` : label}</span>)}
            </div>
          </> : <>
            <DataTable caption="Danh sách các buổi dạy trong tuần đang chọn" columns={columns}>
              {!rows.length ? <tr><td colSpan={columns.length} className="p-6 text-center text-pororo-ink/75">Không có buổi dạy phù hợp.</td></tr> : rows.map((item, index) => <tr key={item.id} className={tableStyles.row}>
                <td className={`${tableStyles.indexCell} align-middle tabular-nums`}>{offset + index + 1}</td>
                <td className={cell}><p className="whitespace-nowrap tabular-nums">{formatDate(item.session_date)}</p><p className="mt-1 whitespace-nowrap text-xs text-pororo-ink/75">{shiftLabels[item.shift_code]}</p></td>
                <td className={`${cell} break-words font-semibold`}>{item.class_name}</td>
                <td className={`${cell} break-words`}>{item.room_name || "Chưa có thông tin"}</td>
                <td className={`${cell} whitespace-nowrap`}>{item.makeup_for_session_id ? "Học bù" : "Chính khóa"}</td>
                <td className={cell}><SessionBadge item={item} at={at} /></td>
                <td className={`${tableStyles.actionCell} align-middle`}><Button variant="secondary" aria-label={`Xem chi tiết ${item.class_name}, ${formatDate(item.session_date)}, ${shiftShortLabels[item.shift_code]}`} onClick={() => setDetail(item)}>Xem chi tiết</Button></td>
              </tr>)}
            </DataTable>
            <Pagination page={page} pageSize={pageSize} total={sessions.length} itemCount={rows.length} ariaLabel="Phân trang lịch dạy"
              onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />
          </>}
        </>}
      </div>
    </div>
    {detail && <Modal title="Chi tiết buổi dạy" onClose={() => setDetail(null)} footer={<>
      {detail.class_status === "ongoing" && detail.status !== "cancelled" && at >= Date.parse(`${detail.session_date}T${detail.start_time}+07:00`) && <Button onClick={() => onAttend(detail.class_id, detail.id)}>Đi tới điểm danh</Button>}
      <Button variant="secondary" onClick={() => setDetail(null)}>Đóng</Button>
    </>}>
      <div className="space-y-4 text-sm">
        <SessionSummary item={detail} />
        <div className="flex flex-wrap items-center gap-3"><span>{detail.makeup_for_session_id ? "Buổi học bù" : "Buổi chính khóa"}</span><SessionBadge item={detail} at={at} /></div>
        {sessionWarning(detail, at) && <p className="rounded-lg bg-amber-50 p-3 text-amber-800">{sessionWarning(detail, at)}</p>}
        {detail.confirmed_at && <p>Đã xác nhận giảng dạy: {formatDateTime(detail.confirmed_at)}</p>}
        {detail.cancellation_reason && <p className="whitespace-pre-wrap break-words">Lý do hủy: {detail.cancellation_reason}</p>}
        {detail.cancelled_at && <p>Thời điểm hủy: {formatDateTime(detail.cancelled_at)}</p>}
        {detail.cancellation_exception_reason && <p className="whitespace-pre-wrap break-words">Thông tin hủy ngoại lệ: {detail.cancellation_exception_reason}</p>}
        {detail.makeup_for_session_id && <p className="break-all">Học bù cho buổi: {detail.makeup_for_session_id}</p>}
        {detail.replacement_session_id && <p className="break-all">Buổi thay thế: {detail.replacement_session_id}{detail.replacement_session_date ? ` · ${formatDate(detail.replacement_session_date)}` : ""}</p>}
      </div>
    </Modal>}
  </section>;
}
