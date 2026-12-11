"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import { AccountAvatar } from "@/features/admin/account-ui";
import type { AttendanceHistoryItem, ClassAttendanceSummary, TeacherAttendanceHistory as History, TeacherAttendanceStudent } from "@/features/attendance/attendance-types";
import { AttendanceLoadError, AttendanceRate, attendanceError, countLabel } from "@/features/attendance/attendance-ui";
import { formatDate, shiftShortLabels } from "@/features/scheduling/schedule-utils";
import { apiRequest } from "@/lib/api/admin-api";

const marks = {
  present: { label: "Có mặt", color: "bg-green-100 text-green-800" },
  absent: { label: "Vắng mặt", color: "bg-red-100 text-red-800" },
  excused: { label: "Có phép", color: "bg-amber-100 text-amber-800" },
  missing: { label: "Chưa ghi nhận", color: "bg-slate-100 text-slate-700" },
};
const counts = [
  { key: "total_required", label: "Tổng số buổi", color: "text-pororo-ink" },
  { key: "present", label: marks.present.label, color: "text-green-800" },
  { key: "absent", label: marks.absent.label, color: "text-red-800" },
  { key: "excused", label: marks.excused.label, color: "text-amber-800" },
] as const;
const levelLabels = { good: "Tốt", attention: "Trung bình", warning: "Cần chú ý", not_evaluated: "" };
type Mark = AttendanceHistoryItem["attendance_status"];
const filters: readonly (Mark | "")[] = ["", "present", "absent", "excused", "missing"];
const columns = [
  { key: "date", label: "Ngày / Ca", className: "whitespace-nowrap" },
  { key: "room", label: "Phòng" },
  { key: "type", label: "Loại buổi", className: "whitespace-nowrap" },
  { key: "status", label: "Trạng thái", className: "whitespace-nowrap" },
  { key: "note", label: "Ghi chú", className: "min-w-40" },
];
const cell = `${tableStyles.cell} align-middle py-2.5!`;

export default function TeacherAttendanceHistory({ token, base, student, classSummary, onClose }: {
  token: string; base: string; student: TeacherAttendanceStudent; classSummary: ClassAttendanceSummary; onClose: () => void;
}) {
  const [view, setView] = useState<{ status: Mark | ""; page: number; limit: number }>({ status: "", page: 1, limit: 10 });
  const [revision, setRevision] = useState(0);
  const [settled, setSettled] = useState<{ key: string; data: History | null; error: string } | null>(null);
  const params = new URLSearchParams({ limit: String(view.limit), offset: String((view.page - 1) * view.limit) });
  if (view.status) params.set("status", view.status);
  const path = `${base}/students/${student.student_id}/history?${params}`;
  const key = `${path}:${revision}`;
  const loading = settled?.key !== key;
  const data = settled?.data;
  const error = loading ? "" : settled.error;
  const attendance = (data?.student ?? student).attendance;
  const classInfo = data?.class_summary ?? classSummary;
  const allCount = data ? Object.values(data.status_counts).reduce((sum, count) => sum + count, 0) : null;

  useEffect(() => {
    const controller = new AbortController();
    apiRequest<History>(token, path, { signal: controller.signal })
      .then((result) => {
        if (controller.signal.aborted) return;
        const lastPage = Math.max(1, Math.ceil(result.total / view.limit));
        if (view.page > lastPage) {
          setView((current) => current === view ? { ...current, page: lastPage } : current);
          return;
        }
        setSettled({ key, data: result, error: "" });
      })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setSettled({ key, data: null, error: attendanceError(cause) }); });
    return () => controller.abort();
  }, [token, path, key, view]);

  return <Modal title="Chi tiết chuyên cần" size="wide" onClose={onClose} footer={<div className="flex w-full flex-wrap items-center justify-between gap-3">
    <p className="text-sm text-pororo-ink/75" aria-live="polite">{!loading && data ? `Hiển thị ${countLabel(data.items.length)}/${countLabel(allCount)} buổi` : ""}</p>
    <Button className="ml-auto" onClick={onClose}>Đóng</Button>
  </div>}>
    <div className="space-y-5 text-sm" aria-busy={loading}>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex min-w-0 items-center gap-3"><AccountAvatar name={student.student_name} large /><div className="min-w-0">
          <p className="wrap-anywhere text-xl font-bold">{data?.student.student_name ?? student.student_name}</p>
          <p className="mt-1 wrap-anywhere text-pororo-ink/75">Lớp {classInfo.class_name}{classInfo.course_name ? ` · ${classInfo.course_name}` : ""}</p>
        </div></div>
        <div className={`max-w-full rounded-xl p-3 ${attendance.warning_level === "warning" ? "bg-red-50" : "bg-pororo-header"}`}>
          <AttendanceRate attendance={attendance} prominent />
          {levelLabels[attendance.warning_level] && <p className="mt-1 font-semibold">{levelLabels[attendance.warning_level]}</p>}
        </div>
      </div>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {counts.map(({ key, label, color }) => <div key={key} className="rounded-lg border border-pororo-border bg-pororo-content p-3"><dt className="text-xs text-pororo-ink/75">{label}</dt><dd className={`mt-1 text-2xl font-bold tabular-nums ${color}`}>{countLabel(attendance[key])}</dd></div>)}
      </dl>
      {(attendance.missing ?? 0) > 0 && <p className="rounded-lg bg-amber-50 p-3 text-amber-800">Còn {countLabel(attendance.missing)} buổi chưa ghi nhận điểm danh.</p>}
      {data && !data.history_scope_complete && <p className="rounded-lg bg-amber-50 p-3 text-amber-800">Lịch sử ghi danh chưa đủ để xác định tổng số buổi phải tham gia. Danh sách chỉ gồm các buổi xác định được.</p>}
      <div className="space-y-3 border-t border-pororo-border pt-4">
        <h3 className="text-lg font-bold">Lịch sử điểm danh</h3>
        {data && <div role="group" aria-label="Lọc lịch sử theo trạng thái điểm danh" className="flex flex-wrap gap-2">
          {filters.filter((status) => status !== "missing" || data.status_counts.missing > 0 || view.status === "missing").map((status) => <Button key={status} variant={view.status === status ? "primary" : "secondary"} aria-pressed={view.status === status} onClick={() => { if (status !== view.status) setView({ ...view, status, page: 1 }); }}>
            {status ? marks[status].label : "Tất cả"} ({countLabel(status ? data.status_counts[status] : allCount)})
          </Button>)}
        </div>}
        {error && <AttendanceLoadError message={error} onRetry={() => setRevision((value) => value + 1)} />}
        {!error && <div className="relative overflow-hidden rounded-xl border border-pororo-border [&_nav]:flex-wrap">
          <DataTable caption="Các buổi đủ điều kiện trong lịch sử điểm danh" columns={columns}>
            {loading ? <tr><td colSpan={5} role="status" className="p-5 text-center">Đang tải lịch sử điểm danh…</td></tr>
              : !data?.items.length ? <tr><td colSpan={5} className="p-5 text-center">{view.status ? "Không có buổi học theo trạng thái đã chọn." : "Chưa có buổi học đủ điều kiện trong lịch sử ghi danh."}</td></tr>
              : data.items.map((item) => <tr key={item.session_id} className={tableStyles.row}>
                <td className={`${cell} whitespace-nowrap tabular-nums`}><p className="font-semibold">{formatDate(item.session_date)}</p><p className="mt-1 text-xs text-pororo-ink/75">{shiftShortLabels[item.shift_code]} · {item.start_time.slice(0, 5)}–{item.end_time.slice(0, 5)}</p></td>
                <td className={`${cell} wrap-anywhere`}>{item.room_name ?? "—"}</td>
                <td className={`${cell} whitespace-nowrap`}>{item.session_type === "makeup" ? "Học bù" : "Chính khóa"}</td>
                <td className={cell}><span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${marks[item.attendance_status].color}`}><span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />{marks[item.attendance_status].label}</span></td>
                <td className={`${cell} whitespace-pre-wrap wrap-anywhere`}>{item.note || "—"}</td>
              </tr>)}
          </DataTable>
          {data && (data.total > view.limit || view.page > 1 || view.limit !== 10) && <Pagination page={view.page} pageSize={view.limit} total={data.total} itemCount={data.items.length} loading={loading} disabled={loading} ariaLabel="Phân trang lịch sử điểm danh"
            onPageChange={(page) => setView({ ...view, page })} onPageSizeChange={(limit) => setView({ ...view, page: 1, limit })} />}
        </div>}
      </div>
    </div>
  </Modal>;
}
