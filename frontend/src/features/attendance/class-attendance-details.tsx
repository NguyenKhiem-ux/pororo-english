"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input } from "@/components/ui/form-controls";
import { Pagination } from "@/components/ui/pagination";
import { focusRing, tableStyles } from "@/components/ui/styles";
import { AccountAvatar } from "@/features/admin/account-ui";
import { adminRequest } from "@/lib/api/admin-api";
import AttendanceHistoryModal from "./attendance-history-modal";
import type { ClassAttendanceStudents, StudentAttendanceSummary } from "./attendance-types";
import { AttendanceLoadError, AttendanceRate, ClassStatusBadge, TeacherIdentity, attendanceError, countLabel } from "./attendance-ui";

const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-14 text-center whitespace-nowrap text-pororo-ink!" },
  { key: "student", label: "Học viên", className: "min-w-48 text-pororo-ink!" },
  { key: "required", label: "Số buổi", className: "text-center whitespace-nowrap text-pororo-ink!" },
  { key: "present", label: "Có mặt", className: "text-center whitespace-nowrap text-pororo-ink!" },
  { key: "excused", label: "Có phép", className: "text-center whitespace-nowrap text-pororo-ink!" },
  { key: "absent", label: "Vắng", className: "text-center whitespace-nowrap text-pororo-ink!" },
  { key: "missing", label: "Thiếu dữ liệu", className: "text-center whitespace-nowrap text-pororo-ink!" },
  { key: "rate", label: "Tỷ lệ tham gia", className: "min-w-40 text-pororo-ink!" },
  { key: "actions", label: "Thao tác", className: "text-center whitespace-nowrap text-pororo-ink!" },
];
const numberCell = `${tableStyles.numberCell} align-middle font-semibold lg:py-3`;

export default function ClassAttendanceDetails({ token, classId, onBack }: { token: string; classId: string; onBack: () => void }) {
  const [data, setData] = useState<ClassAttendanceStudents | null>(null);
  const [search, setSearch] = useState("");
  const [view, setView] = useState({ q: "", page: 1, limit: 10 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [student, setStudent] = useState<StudentAttendanceSummary | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => {
    if (search.trim() !== view.q) return;
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ q: view.q, limit: String(view.limit), offset: String((view.page - 1) * view.limit) });
    adminRequest<ClassAttendanceStudents>(token, `/attendance-statistics/classes/${encodeURIComponent(classId)}/students?${params}`, { signal: controller.signal }).then((result) => {
      if (controller.signal.aborted) return;
      const lastPage = Math.max(1, Math.ceil(result.total / view.limit));
      if (view.page > lastPage) { redirected = true; setView((current) => ({ ...current, page: lastPage })); return; }
      setData(result); setError("");
    }).catch((failure) => { if (!controller.signal.aborted) { setData(null); setError(attendanceError(failure)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, classId, search, view, revision]);
  useEffect(() => {
    const q = search.trim();
    if (q === view.q) return;
    const timer = window.setTimeout(() => { setLoading(true); setView((current) => ({ ...current, q, page: 1 })); }, 350);
    return () => window.clearTimeout(timer);
  }, [search, view.q]);

  function changeView(change: Partial<typeof view>) {
    setLoading(true); setError("");
    setView((current) => ({ ...current, ...change, q: search.trim(), ...(current.q !== search.trim() ? { page: 1 } : {}) }));
  }
  const summary = data?.class_summary;
  const offset = (view.page - 1) * view.limit;

  return <section className="space-y-5 text-pororo-ink" aria-busy={loading}>
    <Button variant="secondary" className="inline-flex items-center gap-2" onClick={onBack}>
      <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4"><path d="M20 12H4m6-6-6 6 6 6" /></svg>Quay lại danh sách lớp
    </Button>
    <div className="flex flex-wrap items-start justify-between gap-3"><div>
      <h2 ref={heading} tabIndex={-1} className={`text-2xl font-extrabold sm:text-[28px] ${focusRing}`}>Chi tiết điểm danh{summary ? ` — ${summary.class_name}` : ""}</h2>
      {summary && <p className="mt-2 break-words text-sm text-pororo-ink/75">{summary.course_name}</p>}
    </div>{summary && <ClassStatusBadge status={summary.class_status} />}</div>
    {data && summary && <>
      <TeacherIdentity item={summary} />
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-xl bg-pororo-content p-4"><dt className="text-xs font-semibold">Sĩ số hiện tại</dt><dd className="mt-2 text-2xl font-bold tabular-nums">{countLabel(summary.current_enrollments)} <span className="text-sm font-semibold">học viên</span></dd><dd className="mt-1 text-xs text-pororo-ink/75">{countLabel(summary.historical_students)} học viên thuộc lịch sử lớp</dd></div>
        <div className="rounded-xl bg-pororo-content p-4"><dt className="text-xs font-semibold">Đã giảng dạy</dt><dd className="mt-2 text-2xl font-bold tabular-nums">{countLabel(summary.confirmed_sessions)} <span className="text-sm font-semibold">buổi</span></dd><dd className="mt-1 text-xs text-pororo-ink/75">Chính khóa và học bù</dd></div>
        <div className="rounded-xl bg-pororo-content p-4"><dt className="mb-2 text-xs font-semibold">Tỷ lệ tham gia toàn lớp</dt><dd><AttendanceRate attendance={summary.attendance} prominent /></dd>
          <dd className="mt-2 text-xs text-pororo-ink/75">{summary.attendance.present !== null && summary.attendance.total_required !== null ? `${countLabel(summary.attendance.present)} có mặt / ${countLabel(summary.attendance.total_required)} lượt phải tham gia` : "Chưa xác định đầy đủ lượt phải tham gia"}</dd>
        </div>
        <div className="rounded-xl bg-pororo-content p-4"><dt className="text-xs font-semibold">Học viên cần đôn đốc</dt><dd className="mt-2 text-2xl font-bold tabular-nums text-red-700">{countLabel(data.students_below_70)} <span className="text-sm font-semibold">học viên</span></dd><dd className="mt-1 text-xs text-pororo-ink/75">Tỷ lệ tham gia dưới 70%</dd></div>
      </dl>
    </>}
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <h3 className="text-base font-bold">Thống kê chuyên cần học viên</h3>
      <div className="relative min-w-0 sm:w-72"><label htmlFor="attendance-student-search" className="sr-only">Tìm tên học viên, email</label>
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="pointer-events-none absolute left-3.5 top-3 h-5 w-5 text-pororo-ink/65"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
        <Input id="attendance-student-search" name="attendance-student-search" autoComplete="off" maxLength={150} className="pl-11" placeholder="Tìm tên học viên, email…" value={search} onChange={(event) => setSearch(event.target.value)} />
      </div>
    </div>
    <div className="overflow-hidden rounded-xl border border-pororo-border">
      <p className="px-4 py-2 text-xs text-pororo-ink/75 sm:hidden">Vuốt ngang để xem đầy đủ số liệu và thao tác.</p>
      <DataTable caption="Chuyên cần học viên trong toàn bộ lịch sử lớp" columns={columns}>
        {loading ? <tr><td colSpan={9} role="status" className="p-6 text-center">Đang tải chi tiết điểm danh của lớp…</td></tr>
          : error ? <tr><td colSpan={9} className="p-5"><AttendanceLoadError message={error} onRetry={() => { setLoading(true); setRevision((value) => value + 1); }} /></td></tr>
          : !data?.items.length ? <tr><td colSpan={9} className="p-6 text-center">{view.q ? "Không tìm thấy học viên phù hợp." : "Chưa có học viên trong phạm vi thống kê lịch sử của lớp."}</td></tr>
          : data.items.map((item, index) => <tr key={item.student_id} className={tableStyles.row}>
            <td className={`${tableStyles.indexCell} align-middle lg:py-3`}>{offset + index + 1}</td>
            <td className={`${tableStyles.cell} align-middle lg:py-3`}><div className="flex min-w-44 items-center gap-2"><AccountAvatar name={item.student_name} /><div className="min-w-0"><p className="break-words font-semibold">{item.student_name}</p><p className="mt-1 text-xs text-pororo-ink/70">{item.enrollment_status === "active" ? "Đang ghi danh" : item.enrollment_status === "cancelled" ? "Đã hủy ghi danh" : "Chưa xác định ghi danh"}</p></div></div></td>
            <td className={numberCell}>{countLabel(item.attendance.total_required)}</td>
            <td className={`${numberCell} text-green-800`}>{countLabel(item.attendance.present)}</td>
            <td className={`${numberCell} text-amber-800`}>{countLabel(item.attendance.excused)}</td>
            <td className={`${numberCell} text-red-700`}>{countLabel(item.attendance.absent)}</td>
            <td className={`${numberCell} ${item.attendance.missing !== null && item.attendance.missing > 0 ? "text-amber-800" : "text-pororo-ink/65"}`}>{countLabel(item.attendance.missing)}</td>
            <td className={`${tableStyles.cell} align-middle lg:py-3`}><AttendanceRate attendance={item.attendance} /></td>
            <td className={`${tableStyles.actionCell} align-middle`}><Button variant="secondary" aria-label={`Lịch sử điểm danh của ${item.student_name}`} onClick={() => setStudent(item)}>Lịch sử</Button></td>
          </tr>)}
      </DataTable>
      <Pagination page={view.page} pageSize={view.limit} total={data?.total ?? 0} itemCount={data?.items.length ?? 0} loading={loading} disabled={loading || Boolean(error) || Boolean(student)} ariaLabel="Phân trang chuyên cần học viên"
        onPageChange={(page) => changeView({ page })} onPageSizeChange={(limit) => changeView({ limit, page: 1 })} />
    </div>
    {student && summary && <AttendanceHistoryModal key={student.student_id} token={token} classId={classId} className={summary.class_name} student={student} onClose={() => setStudent(null)} />}
  </section>;
}
