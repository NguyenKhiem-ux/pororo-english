"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import { AccountAvatar, dateLabel } from "@/features/admin/account-ui";
import { adminRequest } from "@/lib/api/admin-api";
import type { AttendanceHistoryItem, StudentAttendanceHistory, StudentAttendanceSummary } from "./attendance-types";
import { AttendanceLoadError, AttendanceRate, attendanceError, countLabel } from "./attendance-ui";

const columns: DataTableColumn[] = [
  { key: "date", label: "Ngày học", className: "w-[22%] whitespace-nowrap text-pororo-ink!" },
  { key: "shift", label: "Ca học", className: "w-[18%] whitespace-nowrap text-pororo-ink!" },
  { key: "type", label: "Loại buổi", className: "w-[22%] whitespace-nowrap text-pororo-ink!" },
  { key: "attendance", label: "Điểm danh", className: "w-[38%] whitespace-nowrap text-pororo-ink!" },
];
const attendanceLabels = {
  present: { label: "Có mặt", color: "bg-green-100 text-green-800" },
  excused: { label: "Có phép", color: "bg-amber-100 text-amber-800" },
  absent: { label: "Vắng", color: "bg-red-100 text-red-800" },
  missing: { label: "Chưa có dữ liệu", color: "bg-slate-100 text-slate-600" },
};
// shortcut: History exposes shift codes only; show actual hours when the API supplies them.
const shiftNames: Record<AttendanceHistoryItem["shift_code"], string> = { evening_1: "Ca 1", evening_2: "Ca 2" };
const countTiles = [
  { key: "present", label: "Có mặt", color: "bg-green-50 text-green-800" },
  { key: "excused", label: "Có phép", color: "bg-amber-50 text-amber-800" },
  { key: "absent", label: "Vắng", color: "bg-red-50 text-red-800" },
  { key: "missing", label: "Thiếu dữ liệu", color: "bg-slate-100 text-slate-600" },
] as const;

export default function AttendanceHistoryModal({ token, classId, className, student, onClose }: {
  token: string; classId: string; className: string; student: StudentAttendanceSummary; onClose: () => void;
}) {
  const [data, setData] = useState<StudentAttendanceHistory | null>(null);
  const [view, setView] = useState({ page: 1, limit: 10 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ limit: String(view.limit), offset: String((view.page - 1) * view.limit) });
    adminRequest<StudentAttendanceHistory>(token, `/attendance-statistics/classes/${encodeURIComponent(classId)}/students/${encodeURIComponent(student.student_id)}/history?${params}`, { signal: controller.signal }).then((result) => {
      if (controller.signal.aborted) return;
      const lastPage = Math.max(1, Math.ceil(result.total / view.limit));
      if (view.page > lastPage) { redirected = true; setView((current) => ({ ...current, page: lastPage })); return; }
      setData(result); setError("");
    }).catch((failure) => { if (!controller.signal.aborted) { setData(null); setError(attendanceError(failure)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, classId, student.student_id, view, revision]);

  function changeView(change: Partial<typeof view>) { setLoading(true); setError(""); setView((current) => ({ ...current, ...change })); }

  return <Modal title="Lịch sử điểm danh" size="wide" onClose={onClose} footer={<div className="w-full space-y-4 [&>div]:border-0 [&>div]:p-0">
    <Pagination page={view.page} pageSize={view.limit} total={data?.total ?? 0} itemCount={data?.items.length ?? 0} loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang lịch sử điểm danh"
      onPageChange={(page) => changeView({ page })} onPageSizeChange={(limit) => changeView({ limit, page: 1 })} />
    <div className="flex justify-end"><Button variant="secondary" onClick={onClose}>Đóng</Button></div>
  </div>}>
    <div className="space-y-4 text-sm" aria-busy={loading}>
      <div className="flex items-center gap-3"><AccountAvatar name={data?.student.student_name ?? student.student_name} large /><div className="min-w-0">
        <p className="break-words font-bold">{data?.student.student_name ?? student.student_name}</p><p className="mt-1 break-words text-xs text-pororo-ink/75">Lớp {data?.class_summary.class_name ?? className}</p>
        {data && <p className="mt-1 text-xs text-pororo-ink/75">{data.student.attendance.total_required === null ? "Chưa xác định số buổi phải tham gia" : `${countLabel(data.student.attendance.total_required)} buổi phải tham gia`}</p>}
      </div></div>
      {data && <>
        <AttendanceRate attendance={data.student.attendance} prominent />
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {countTiles.map((tile) => <div key={tile.key} className={`rounded-lg p-3 text-center ${tile.color}`}><dd className="text-xl font-bold tabular-nums">{countLabel(data.student.attendance[tile.key])}</dd><dt className="mt-1 text-xs">{tile.label}</dt></div>)}
        </dl>
        {!data.history_scope_complete && <p className="rounded-lg bg-amber-50 p-3 text-amber-800">Phạm vi lịch sử chưa đầy đủ. Danh sách và tổng bản ghi bên dưới chỉ gồm các buổi xác định được, không phải tổng số buổi phải tham gia chính thức.</p>}
      </>}
      <p className="text-xs text-pororo-ink/70">Lịch sử hiển thị theo ca học; chưa có dữ liệu giờ bắt đầu và kết thúc của từng buổi.</p>
      <div className="overflow-hidden rounded-xl border border-pororo-border">
        <DataTable caption="Lịch sử điểm danh theo các buổi đủ điều kiện đã xác định" columns={columns}>
          {loading ? <tr><td colSpan={4} role="status" className="p-6 text-center">Đang tải lịch sử điểm danh…</td></tr>
            : error ? <tr><td colSpan={4} className="p-5"><AttendanceLoadError message={error} onRetry={() => { setLoading(true); setRevision((value) => value + 1); }} /></td></tr>
            : !data?.items.length ? <tr><td colSpan={4} className="p-6 text-center">{data?.history_scope_complete === false ? "Chưa xác định được buổi học hợp lệ từ lịch sử ghi danh hiện có." : "Chưa có buổi học đủ điều kiện trong phạm vi ghi danh của học viên."}</td></tr>
            : data.items.map((item) => <tr key={item.session_id} className={tableStyles.row}>
              <td className={`${tableStyles.cell} whitespace-nowrap align-middle tabular-nums`}>{dateLabel(item.session_date)}</td>
              <td className={`${tableStyles.cell} whitespace-nowrap align-middle`}>{shiftNames[item.shift_code] ?? item.shift_code}</td>
              <td className={`${tableStyles.cell} whitespace-nowrap align-middle`}>{item.session_type === "makeup" ? "Học bù" : "Chính khóa"}</td>
              <td className={`${tableStyles.cell} align-middle`}><span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${attendanceLabels[item.attendance_status].color}`}><span aria-hidden="true" className="h-1.5 w-1.5 shrink-0 rounded-full bg-current" />{attendanceLabels[item.attendance_status].label}</span>{item.note && <p className="mt-1 max-w-72 whitespace-pre-wrap break-words text-xs text-pororo-ink/75">{item.note}</p>}</td>
            </tr>)}
        </DataTable>
      </div>
    </div>
  </Modal>;
}
