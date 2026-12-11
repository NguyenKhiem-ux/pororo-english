"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import { AccountAvatar } from "@/features/admin/account-ui";
import type { AttendanceSummary, TeacherAttendanceStudent, TeacherClassAttendanceStudents } from "@/features/attendance/attendance-types";
import { AttendanceLoadError, AttendanceRate, attendanceError, countLabel } from "@/features/attendance/attendance-ui";
import { apiRequest, loadApiOptions } from "@/lib/api/admin-api";
import TeacherAttendanceHistory from "./teacher-attendance-history";
import type { TeacherClass } from "./teacher-classes";

const levels = [
  { value: "good", label: "Tốt", range: "từ 90%", color: "bg-pororo-attendance-good" },
  { value: "attention", label: "Trung bình", range: "70% đến dưới 90%", color: "bg-pororo-attendance-attention" },
  { value: "warning", label: "Cần chú ý", range: "dưới 70%", color: "bg-pororo-attendance-warning" },
] as const;
const columns = [
  { key: "index", label: "STT", className: "text-center" },
  { key: "student", label: "Học viên", className: "min-w-48" },
  { key: "required", label: "Số buổi", className: "text-center whitespace-nowrap" },
  { key: "present", label: "Có mặt", className: "text-center whitespace-nowrap" },
  { key: "absent", label: "Vắng", className: "text-center whitespace-nowrap" },
  { key: "excused", label: "Có phép", className: "text-center whitespace-nowrap" },
  { key: "rate", label: "Chuyên cần", className: "min-w-48" },
  { key: "actions", label: "Thao tác", className: "text-center whitespace-nowrap" },
];
const numberCell = `${tableStyles.numberCell} align-middle py-2!`;
type View = { q: string; level: AttendanceSummary["warning_level"] | ""; page: number; limit: number };
type ClassOption = Pick<TeacherClass, "id" | "name" | "status">;

export default function TeacherStudentProgress({ token }: { token: string }) {
  const [classList, setClassList] = useState<{ items: ClassOption[]; error: string } | null>(null);
  const [classId, setClassId] = useState("");
  const [search, setSearch] = useState("");
  const [view, setView] = useState<View>({ q: "", level: "", page: 1, limit: 10 });
  const [revision, setRevision] = useState(0);
  const [settled, setSettled] = useState<{ key: string; data: TeacherClassAttendanceStudents | null; error: string } | null>(null);
  const [student, setStudent] = useState<TeacherAttendanceStudent | null>(null);
  const classes = classList?.items ?? [];
  const selected = classes.find((item) => item.id === classId)?.id ?? classes[0]?.id ?? "";
  const offset = (view.page - 1) * view.limit;
  const params = new URLSearchParams({ q: view.q, limit: String(view.limit), offset: String(offset) });
  if (view.level) params.set("level", view.level);
  const base = `/teacher/classes/${selected}/attendance-statistics`;
  const path = `${base}?${params}`;
  const key = `${path}:${revision}`;
  const loading = Boolean(selected) && (settled?.key !== key || search.trim() !== view.q);
  const data = !loading && settled?.key === key ? settled.data : null;
  const error = !loading && settled?.key === key ? settled.error : "";
  const summary = settled?.data?.class_summary.class_id === selected ? settled.data : null;

  useEffect(() => {
    const controller = new AbortController();
    loadApiOptions<ClassOption>(token, "/teacher/classes?include_completed=true", controller.signal, 50)
      .then((items) => { if (!controller.signal.aborted) setClassList({ items, error: "" }); })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setClassList({ items: [], error: attendanceError(cause) }); });
    return () => controller.abort();
  }, [token, revision]);

  useEffect(() => {
    const q = search.trim();
    if (q === view.q) return;
    const timer = window.setTimeout(() => setView((current) => ({ ...current, q, page: 1 })), 300);
    return () => window.clearTimeout(timer);
  }, [search, view.q]);

  useEffect(() => {
    if (!selected || search.trim() !== view.q) return;
    const controller = new AbortController();
    apiRequest<TeacherClassAttendanceStudents>(token, path, { signal: controller.signal })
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
  }, [token, selected, search, view, path, key]);

  function changeView(change: Partial<View>) {
    const q = search.trim();
    setView((current) => ({ ...current, ...change, q, ...(q !== current.q ? { page: 1 } : {}) }));
  }
  function reload() { setRevision((value) => value + 1); }

  return <section className="space-y-5 text-pororo-ink">
    <div>
      <h2 className="text-2xl font-extrabold sm:text-[28px]">Tiến độ học viên</h2>
      <p className="mt-1 text-sm text-pororo-ink/75">Theo dõi tình hình chuyên cần của học viên trong lớp phụ trách.</p>
    </div>
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-[1fr_1.2fr_1fr_auto]">
      <Select aria-label="Lớp phụ trách" className="min-w-0" value={selected} disabled={!classes.length} onChange={(event) => { setClassId(event.target.value); changeView({ page: 1 }); }}>
        {!classes.length && <option value="">Chọn lớp</option>}
        {classes.map((item) => <option key={item.id} value={item.id}>Lớp {item.name}{item.status === "completed" ? " · Đã kết thúc" : ""}</option>)}
      </Select>
      <div className="relative min-w-0">
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="pointer-events-none absolute left-3 top-3 h-5 w-5 text-pororo-ink/65"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
        <Input aria-label="Tìm tên học viên" name="teacher-progress-search" type="search" autoComplete="off" maxLength={150} className="pl-10" placeholder="Tìm kiếm học viên…" value={search} disabled={!selected} onChange={(event) => setSearch(event.target.value)} />
      </div>
      <Select aria-label="Mức chuyên cần" className="min-w-0" value={view.level} disabled={!selected} onChange={(event) => changeView({ level: event.target.value as View["level"], page: 1 })}>
        <option value="">Tất cả học viên</option>
        {levels.map(({ value, label, range }) => <option key={value} value={value}>{label} · {range}</option>)}
        <option value="not_evaluated">Chưa có hoặc thiếu dữ liệu</option>
      </Select>
      <Button variant="secondary" disabled={loading || !classList} onClick={reload}>Tải lại</Button>
    </div>
    {summary && <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <div className="rounded-xl border border-pororo-border bg-pororo-header p-4"><dt className="text-sm font-semibold">Học viên</dt><dd className="mt-1 text-2xl font-bold tabular-nums">{countLabel(summary.class_summary.historical_students)}</dd></div>
      <div className="rounded-xl border border-pororo-border bg-pororo-header p-4"><dt className="text-sm font-semibold">Buổi đã xác nhận</dt><dd className="mt-1 text-2xl font-bold tabular-nums">{countLabel(summary.class_summary.confirmed_sessions)}</dd></div>
      <div className="rounded-xl border border-pororo-border bg-green-50 p-4"><dt className="text-sm font-semibold">Chuyên cần của lớp</dt><dd className="mt-1"><AttendanceRate attendance={summary.class_summary.attendance} prominent /></dd></div>
      <div className="rounded-xl border border-red-100 bg-red-50 p-4"><dt className="text-sm font-semibold">Chuyên cần dưới 70%</dt><dd className="mt-1 text-2xl font-bold tabular-nums text-red-800">{countLabel(summary.students_below_70)}</dd></div>
    </dl>}
    <div className="relative overflow-hidden rounded-2xl border border-pororo-border bg-pororo-card" aria-busy={!classList || loading}>
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-4 sm:px-5">
        <h3 className="text-lg font-bold">Danh sách học viên</h3>
        {data && <p className="text-sm text-pororo-ink/75">{countLabel(data.total)} học viên</p>}
      </div>
      <p className="px-4 pb-2 text-xs text-pororo-ink/75 sm:hidden">Cuộn ngang để xem đầy đủ số liệu và thao tác.</p>
      <DataTable caption="Học viên theo tỷ lệ chuyên cần tăng dần, học viên chưa có tỷ lệ ở cuối" columns={columns}>
        {!classList || loading ? <tr><td colSpan={8} role="status" className="p-5 text-center">Đang tải dữ liệu chuyên cần…</td></tr>
          : classList.error || error ? <tr><td colSpan={8} className="p-4"><AttendanceLoadError message={classList.error || error} onRetry={reload} /></td></tr>
          : !data?.items.length ? <tr><td colSpan={8} className="p-5 text-center">{!selected ? "Chưa có lớp thuộc phân công hiện hành." : view.q || view.level ? "Không tìm thấy học viên phù hợp." : "Chưa có học viên trong phạm vi thống kê của lớp."}</td></tr>
          : data.items.map((item, index) => <tr key={item.student_id} className={tableStyles.row}>
            <td className={`${tableStyles.indexCell} py-2! tabular-nums`}>{offset + index + 1}</td>
            <td className={`${tableStyles.cell} py-2!`}><div className="flex items-center gap-2"><AccountAvatar name={item.student_name} /><div className="min-w-0"><p className="wrap-anywhere font-semibold">{item.student_name}</p>{item.enrollment_status === "cancelled" && <p className="text-xs text-pororo-ink/70">Đã hủy ghi danh</p>}</div></div></td>
            <td className={numberCell}>{countLabel(item.attendance.total_required)}</td>
            <td className={`${numberCell} text-green-800`}>{countLabel(item.attendance.present)}</td>
            <td className={`${numberCell} text-red-800`}>{countLabel(item.attendance.absent)}</td>
            <td className={`${numberCell} text-amber-800`}>{countLabel(item.attendance.excused)}</td>
            <td className={`${tableStyles.cell} py-2!`}><AttendanceRate attendance={item.attendance} inline />{(item.attendance.missing ?? 0) > 0 && <p className="mt-1 text-xs text-amber-800">{countLabel(item.attendance.missing)} buổi chưa ghi nhận</p>}</td>
            <td className={`${tableStyles.actionCell} py-2!`}><Button variant="secondary" className="whitespace-nowrap py-1.5" aria-label={`Chi tiết chuyên cần của ${item.student_name}`} onClick={() => setStudent(item)}>Chi tiết</Button></td>
          </tr>)}
      </DataTable>
      <div className="flex flex-wrap items-center justify-between border-t border-pororo-border">
        <ul aria-label="Các mức chuyên cần" className="flex flex-wrap gap-x-4 gap-y-2 px-4 py-3 text-xs sm:px-5">
          {levels.map(({ value, label, range, color }) => <li key={value} className="flex items-center gap-1.5"><span aria-hidden="true" className={`h-2.5 w-2.5 rounded-full ${color}`} />{label} · {range}</li>)}
        </ul>
        {selected && <div className="min-w-0 max-w-full [&>div]:border-t-0 [&_nav]:flex-wrap"><Pagination page={view.page} pageSize={view.limit} total={data?.total ?? 0} itemCount={data?.items.length ?? 0} loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang chuyên cần học viên"
          onPageChange={(page) => changeView({ page })} onPageSizeChange={(limit) => changeView({ limit, page: 1 })} /></div>}
      </div>
    </div>
    {student && summary && <TeacherAttendanceHistory token={token} base={base} student={student} classSummary={summary.class_summary} onClose={() => setStudent(null)} />}
  </section>;
}
