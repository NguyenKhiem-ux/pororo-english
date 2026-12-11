"use client";

import { useEffect, useState } from "react";
import { panelClass } from "@/components/shared/portal-shared";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Select } from "@/components/ui/form-controls";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import type { AttendanceHistoryItem, AttendanceSummary, ClassAttendanceSummary } from "@/features/attendance/attendance-types";
import { AttendanceLoadError, ClassStatusBadge, attendanceError, countLabel } from "@/features/attendance/attendance-ui";
import { formatDate, shiftShortLabels, vietnamToday } from "@/features/scheduling/schedule-utils";
import { apiRequest } from "@/lib/api/admin-api";

type AttendanceClass = Pick<ClassAttendanceSummary, "class_id" | "class_name" | "course_name" | "class_status"> & {
  start_date: string | null; has_active_enrollment: boolean;
};
type HistoryItem = AttendanceHistoryItem & { class_id: string; class_name: string; start_time: string; end_time: string };
type HistoryPage = { items: HistoryItem[]; total: number };
type Mark = HistoryItem["attendance_status"];
type RequestResult<T> = { key: string; data: T | null; error: string };

const marks = {
  present: { label: "Có mặt", color: "bg-green-100 text-green-800" },
  absent: { label: "Vắng mặt", color: "bg-red-100 text-red-800" },
  excused: { label: "Có phép", color: "bg-amber-100 text-amber-800" },
  missing: { label: "Chưa ghi nhận", color: "bg-slate-100 text-slate-700" },
};
const metrics = [
  { key: "total_required", label: "Số buổi cần điểm danh", color: "text-pororo-ink" },
  { key: "present", label: "Có mặt", color: "text-green-800" },
  { key: "absent", label: "Vắng mặt", color: "text-red-800" },
  { key: "excused", label: "Có phép", color: "text-amber-800" },
] as const;
const levels = {
  good: { label: "Chuyên cần tốt", tone: "text-green-800", stroke: "stroke-pororo-attendance-good", background: "bg-green-50", message: "Bạn đang duy trì chuyên cần tốt. Hãy tiếp tục phát huy!" },
  attention: { label: "Chuyên cần trung bình", tone: "text-amber-800", stroke: "stroke-pororo-attendance-attention", background: "bg-amber-50", message: "Hãy cố gắng tham gia đầy đủ các buổi học tiếp theo." },
  warning: { label: "Cần cải thiện", tone: "text-red-800", stroke: "stroke-pororo-attendance-warning", background: "bg-red-50", message: "Bạn nên chú ý tham gia lớp thường xuyên hơn." },
};
const columns = [
  { key: "index", label: "STT", className: "w-12 text-center" },
  { key: "date", label: "Ngày / Ca", className: "whitespace-nowrap" },
  { key: "class", label: "Lớp học" },
  { key: "type", label: "Loại buổi", className: "whitespace-nowrap" },
  { key: "status", label: "Trạng thái", className: "whitespace-nowrap" },
  { key: "note", label: "Ghi chú", className: "min-w-40" },
];
const cell = `${tableStyles.cell} align-middle py-2.5!`;
const percentFormat = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });

function useAttendanceRead<T>(token: string, path: string | null, revision: number) {
  const [settled, setSettled] = useState<RequestResult<T> | null>(null);
  const key = `${token}|${path}|${revision}`;
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    apiRequest<T>(token, path, { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setSettled({ key, data, error: "" }); })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setSettled({ key, data: null, error: attendanceError(cause) }); });
    return () => controller.abort();
  }, [token, path, key]);
  return { result: settled?.key === key ? settled : null, loading: !!path && settled?.key !== key };
}

function preferredClass(items: AttendanceClass[]) {
  const today = vietnamToday();
  return items.find((item) => item.has_active_enrollment && item.class_status === "ongoing" && (!item.start_date || item.start_date <= today))
    ?? items.find((item) => item.has_active_enrollment && item.class_status === "ongoing")
    ?? items.find((item) => item.has_active_enrollment && item.class_status === "pending")
    ?? items.find((item) => item.has_active_enrollment)
    ?? items[0];
}

function AttendanceOverview({ attendance }: { attendance: AttendanceSummary }) {
  const rate = attendance.data_status === "complete" ? attendance.attendance_rate : null;
  const level = rate !== null && attendance.warning_level !== "not_evaluated" ? levels[attendance.warning_level] : null;
  const incomplete = attendance.data_status === "incomplete";
  const percent = rate === null ? "—" : `${percentFormat.format(rate)}%`;
  const label = level?.label ?? (incomplete ? "Thiếu dữ liệu chuyên cần" : "Chưa có dữ liệu chuyên cần");
  const tone = level?.tone ?? (incomplete ? "text-amber-800" : "text-slate-700");
  const message = level?.message ?? (!attendance.enrollment_scope_known
    ? "Lịch sử ghi danh chưa đủ để xác định tổng số buổi. Bảng chỉ hiển thị các buổi thuộc khoảng ghi danh xác định được."
    : (attendance.missing ?? 0) > 0 ? `Còn ${countLabel(attendance.missing)} buổi chưa ghi nhận điểm danh. Tỷ lệ sẽ có khi dữ liệu đầy đủ.`
      : incomplete ? "Dữ liệu điểm danh của lớp chưa đầy đủ." : "Chưa có buổi học hợp lệ cần điểm danh trong lớp này.");
  return <div className="space-y-3">
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-[minmax(14rem,1.6fr)_repeat(4,minmax(0,1fr))]">
      <div className="relative col-span-2 grid min-h-32 content-center gap-1 rounded-xl border border-pororo-border bg-pororo-header p-4 pr-28 sm:col-span-4 xl:col-span-1">
        <dt className="text-sm font-bold">Tỷ lệ chuyên cần</dt>
        <dd className={`text-sm font-semibold ${tone}`}>{label}
          <span className="absolute right-3 top-1/2 grid size-20 -translate-y-1/2 place-items-center sm:size-24">
          <svg viewBox="0 0 100 100" aria-hidden="true" className="absolute inset-0 size-full fill-none">
            <circle cx="50" cy="50" r="43" strokeWidth="8" className="stroke-pororo-border" />
            {rate !== null && rate > 0 && level && <circle cx="50" cy="50" r="43" pathLength="100" strokeWidth="8"
              strokeDasharray={`${rate} 100`} transform="rotate(-90 50 50)" className={level.stroke} />}
          </svg>
            <span className="text-lg font-extrabold tabular-nums">{percent}</span>
          </span>
        </dd>
      </div>
      {metrics.map(({ key, label: name, color }) => <div key={key} className="grid content-center gap-1 rounded-xl border border-pororo-border p-4">
        <dt className="text-sm font-semibold">{name}</dt>
        <dd className={`text-2xl font-extrabold tabular-nums ${color}`}>{countLabel(attendance[key])}</dd>
      </div>)}
    </dl>
    <p className={`rounded-lg px-4 py-3 text-sm font-semibold ${level?.background ?? (incomplete ? "bg-amber-50" : "bg-slate-50")} ${tone}`}>{message}</p>
  </div>;
}

function emptyHistory(status: Mark | "", attendance: AttendanceSummary | undefined) {
  switch (status) {
    case "absent": return attendance?.data_status === "incomplete"
      ? "Chưa ghi nhận buổi vắng mặt nào trong phần dữ liệu hiện có." : "Không có buổi vắng mặt nào trong phạm vi đang xem.";
    case "present": return "Không có buổi được ghi nhận có mặt.";
    case "excused": return "Không có buổi nghỉ có phép trong phạm vi đang xem.";
    case "missing": return "Không có buổi chưa ghi nhận trong phần dữ liệu hiện có.";
    default: return "Chưa có lịch sử điểm danh cho lớp này.";
  }
}

export default function StudentAttendance({ token, initialClassId }: { token: string; initialClassId: string }) {
  const [classChoice, setClassChoice] = useState(initialClassId.toLowerCase());
  const [status, setStatus] = useState<Mark | "">("");
  const [page, setPage] = useState(1);
  const [limit, setLimit] = useState(10);
  const [revision, setRevision] = useState(0);
  const [history, setHistory] = useState<(RequestResult<HistoryPage> & { scope: string }) | null>(null);
  const options = useAttendanceRead<{ items: AttendanceClass[] }>(token, "/attendance/me/classes", revision);
  const items = options.result?.data?.items ?? [];
  const selected = classChoice ? items.find((item) => item.class_id === classChoice) : preferredClass(items);
  const classId = selected?.class_id ?? "";
  const summary = useAttendanceRead<{ attendance: AttendanceSummary }>(
    token, classId ? `/learning-progress/me/classes/${classId}` : null, revision,
  );
  const attendance = summary.result?.data?.attendance;
  const params = new URLSearchParams({ limit: String(limit), offset: String((page - 1) * limit) });
  if (status) params.set("status", status);
  const path = classId ? `/attendance/me/classes/${classId}/history?${params}` : "";
  const key = `${token}|${path}|${revision}`;
  const scope = `${token}|${classId}|${status}|${revision}`;
  const historyLoading = !!path && history?.key !== key;
  const currentHistory = history?.key === key ? history : null;
  const data = currentHistory?.data;
  const pagination = history?.scope === scope ? history.data : null;

  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    apiRequest<HistoryPage>(token, path, { signal: controller.signal })
      .then((result) => {
        if (controller.signal.aborted) return;
        const lastPage = Math.max(1, Math.ceil(result.total / limit));
        if (page > lastPage) { setPage((value) => value === page ? lastPage : value); return; }
        setHistory({ key, scope, data: result, error: "" });
      })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setHistory({ key, scope, data: null, error: attendanceError(cause) }); });
    return () => controller.abort();
  }, [token, path, key, scope, limit, page]);

  const reload = () => setRevision((value) => value + 1);
  const unavailable = !!classChoice && !selected && !!options.result?.data;
  const classStatusLabel = selected?.class_status === "ongoing" && selected.start_date && selected.start_date > vietnamToday() ? "Chuẩn bị học" : undefined;
  const showMissing = attendance?.data_status === "incomplete" || status === "missing";

  return <div className="min-w-0 space-y-4 text-pororo-ink">
    <section className={panelClass}>
      <div>
        <h2 className="text-2xl font-extrabold sm:text-[28px]">Chuyên cần</h2>
        <p className="mt-1 text-sm text-pororo-ink/75">Theo dõi tỷ lệ tham gia học và lịch sử điểm danh của bạn.</p>
      </div>
      <div className="grid items-end gap-3 md:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_auto]">
        <label className="min-w-0 space-y-2 text-sm font-semibold">Lớp học
          <Select name="attendance-class" value={classId} disabled={options.loading || !items.length} onChange={(event) => {
            if (classId !== event.target.value) { setClassChoice(event.target.value); setPage(1); setHistory(null); }
          }}>
            {!selected && <option value="" disabled>{options.loading ? "Đang tải danh sách lớp…" : unavailable ? "Lớp không khả dụng" : "Chưa có lớp để chọn"}</option>}
            {items.map((item) => <option key={item.class_id} value={item.class_id}>{item.class_name} — {item.course_name}{item.has_active_enrollment ? "" : " (Đã hủy ghi danh)"}</option>)}
          </Select>
        </label>
        <label className="space-y-2 text-sm font-semibold">Trạng thái điểm danh
          <Select name="attendance-status" value={status} disabled={!classId} onChange={(event) => {
            if (status !== event.target.value) { setStatus(event.target.value as Mark | ""); setPage(1); setHistory(null); }
          }}>
            <option value="">Tất cả</option>
            <option value="present">{marks.present.label}</option>
            <option value="absent">{marks.absent.label}</option>
            <option value="excused">{marks.excused.label}</option>
            {showMissing && <option value="missing">{marks.missing.label}</option>}
          </Select>
        </label>
        <Button className="w-fit" disabled={options.loading || summary.loading || historyLoading} onClick={reload}>Tải lại</Button>
      </div>
      {selected && <div className="flex flex-wrap items-center gap-2"><ClassStatusBadge status={selected.class_status} label={classStatusLabel} />
        {!selected.has_active_enrollment && <span className="text-xs font-semibold text-pororo-ink/75">Đã hủy ghi danh</span>}</div>}
      <div aria-busy={options.loading || summary.loading}>
        {options.loading || summary.loading ? <p role="status" className="text-sm">Đang tải dữ liệu chuyên cần…</p>
          : options.result?.error ? <AttendanceLoadError message={options.result.error} onRetry={reload} />
            : unavailable ? <p role="status" className="rounded-lg bg-amber-50 p-4 text-sm text-amber-800">Lớp từ liên kết không nằm trong lịch sử ghi danh của bạn.{items.length > 0 && " Vui lòng chọn một lớp trong danh sách."}</p>
              : !selected ? <p role="status" className="rounded-lg bg-pororo-content p-4 text-sm">Bạn chưa ghi danh lớp nào để xem chuyên cần.</p>
                : summary.result?.error ? <AttendanceLoadError message={summary.result.error} onRetry={reload} />
                  : attendance && <AttendanceOverview attendance={attendance} />}
      </div>
    </section>
    {selected && <section className="min-w-0 rounded-2xl border border-pororo-border bg-pororo-card shadow-sm [&_nav]:flex-wrap" aria-busy={historyLoading}>
      <h3 className="px-5 pb-4 pt-5 text-xl font-extrabold sm:px-7">Lịch sử điểm danh</h3>
      <DataTable caption={`Lịch sử điểm danh lớp ${selected.class_name}`} columns={columns} scrollLabel="Bảng lịch sử điểm danh, cuộn ngang để xem đủ các cột">
        {historyLoading ? <tr><td colSpan={columns.length} className="p-5 text-center"><p role="status">Đang tải lịch sử điểm danh…</p></td></tr>
          : currentHistory?.error ? <tr><td colSpan={columns.length} className="p-5"><AttendanceLoadError message={currentHistory.error} onRetry={reload} /></td></tr>
            : !data?.items.length ? <tr><td colSpan={columns.length} className="p-5 text-center text-pororo-ink/75">{emptyHistory(status, attendance)}</td></tr>
              : data.items.map((item, index) => <tr key={item.session_id} className={tableStyles.row}>
                <td className={`${tableStyles.indexCell} align-middle tabular-nums`}>{(page - 1) * limit + index + 1}</td>
                <td className={`${cell} whitespace-nowrap tabular-nums`}>
                  <p className="font-semibold">{formatDate(item.session_date)}</p>
                  <p className="text-xs text-pororo-ink/75">{shiftShortLabels[item.shift_code]} · {item.start_time.slice(0, 5)}–{item.end_time.slice(0, 5)}</p>
                </td>
                <td className={`${cell} wrap-anywhere font-semibold`}>{item.class_name}</td>
                <td className={`${cell} whitespace-nowrap`}>{item.session_type === "makeup" ? "Học bù" : "Chính khóa"}</td>
                <td className={cell}><span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${marks[item.attendance_status].color}`}>
                  {item.attendance_status === "present" && <svg aria-hidden="true" viewBox="0 0 16 16" fill="none" className="size-3.5 stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m3 8 3 3 7-7" /></svg>}
                  {marks[item.attendance_status].label}
                </span></td>
                <td className={`${cell} whitespace-pre-wrap wrap-anywhere`}>{item.note || "—"}</td>
              </tr>)}
      </DataTable>
      {pagination && <Pagination page={page} pageSize={limit} total={pagination.total} itemCount={data?.items.length ?? 0}
        loading={historyLoading} ariaLabel="Phân trang lịch sử điểm danh"
        onPageChange={setPage} onPageSizeChange={(value) => { setLimit(value); setPage(1); }} />}
    </section>}
  </div>;
}
