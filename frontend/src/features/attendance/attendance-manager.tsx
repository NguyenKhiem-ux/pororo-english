"use client";

import { useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Pagination } from "@/components/ui/pagination";
import { focusRing, tableStyles } from "@/components/ui/styles";
import type { ClassStatus } from "@/features/admin/class-ui";
import { adminRequest, loadAdminOptions } from "@/lib/api/admin-api";
import ClassAttendanceDetails from "./class-attendance-details";
import type { ClassAttendanceList } from "./attendance-types";
import { AttendanceLoadError, AttendanceRate, ClassStatusBadge, TeacherIdentity, attendanceError, countLabel } from "./attendance-ui";

type TeacherOption = { id: string; full_name: string; status: "active" | "inactive" };
type View = { q: string; teacherId: string; status: ClassStatus | ""; page: number; limit: number };
const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-16 text-center whitespace-nowrap text-pororo-ink!" },
  { key: "class", label: "Lớp học", className: "min-w-36 text-pororo-ink!" },
  { key: "teacher", label: "Giáo viên", className: "min-w-52 text-pororo-ink!" },
  { key: "enrollments", label: "Sĩ số", className: "w-24 text-center whitespace-nowrap text-pororo-ink!" },
  { key: "sessions", label: "Đã học", className: "w-28 text-center whitespace-nowrap text-pororo-ink!" },
  { key: "rate", label: "Tỷ lệ tham gia", className: "min-w-48 text-pororo-ink!" },
  { key: "actions", label: "Thao tác", className: "w-28 text-center whitespace-nowrap text-pororo-ink!" },
];
const cell = `${tableStyles.cell} align-middle lg:py-3`;

export default function AttendanceManager({ token, classId, onClassChange }: {
  token: string; classId: string | null; onClassChange: (id: string | null) => void;
}) {
  const [view, setView] = useState<View>({ q: "", teacherId: "", status: "ongoing", page: 1, limit: 10 });
  const [search, setSearch] = useState("");
  const [teachers, setTeachers] = useState<TeacherOption[]>([]);
  const [teacherLoading, setTeacherLoading] = useState(true);
  const [teacherError, setTeacherError] = useState("");
  const [teacherRevision, setTeacherRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    loadAdminOptions<TeacherOption>(token, "/teachers?sort_by=full_name&sort_order=asc", controller.signal).then((items) => {
      if (!controller.signal.aborted) { setTeachers(items); setTeacherError(""); }
    }).catch((failure) => { if (!controller.signal.aborted) setTeacherError(attendanceError(failure)); })
      .finally(() => { if (!controller.signal.aborted) setTeacherLoading(false); });
    return () => controller.abort();
  }, [token, teacherRevision]);

  if (classId) return <ClassAttendanceDetails key={classId} token={token} classId={classId} onBack={() => onClassChange(null)} />;
  return <ClassOverview token={token} view={view} setView={setView} search={search} setSearch={setSearch} teachers={teachers}
    teacherLoading={teacherLoading} teacherError={teacherError} onRetryTeachers={() => { setTeacherLoading(true); setTeacherError(""); setTeacherRevision((value) => value + 1); }}
    onOpenClass={onClassChange} />;
}

function ClassOverview({ token, view, setView, search, setSearch, teachers, teacherLoading, teacherError, onRetryTeachers, onOpenClass }: {
  token: string; view: View; setView: Dispatch<SetStateAction<View>>; search: string; setSearch: Dispatch<SetStateAction<string>>;
  teachers: TeacherOption[]; teacherLoading: boolean; teacherError: string; onRetryTeachers: () => void; onOpenClass: (id: string) => void;
}) {
  const [data, setData] = useState<ClassAttendanceList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => {
    if (search.trim() !== view.q) return;
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ q: view.q, limit: String(view.limit), offset: String((view.page - 1) * view.limit) });
    if (view.teacherId) params.set("teacher_id", view.teacherId);
    if (view.status) params.set("status", view.status);
    adminRequest<ClassAttendanceList>(token, `/attendance-statistics/classes?${params}`, { signal: controller.signal }).then((result) => {
      if (controller.signal.aborted) return;
      const lastPage = Math.max(1, Math.ceil(result.total / view.limit));
      if (view.page > lastPage) { redirected = true; setView((current) => ({ ...current, page: lastPage })); return; }
      setData(result); setError("");
    }).catch((failure) => { if (!controller.signal.aborted) { setData(null); setError(attendanceError(failure)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, search, view, revision, setView]);
  useEffect(() => {
    const q = search.trim();
    if (q === view.q) return;
    const timer = window.setTimeout(() => { setLoading(true); setView((current) => ({ ...current, q, page: 1 })); }, 350);
    return () => window.clearTimeout(timer);
  }, [search, view.q, setView]);

  function changeView(change: Partial<View>) {
    setLoading(true); setError("");
    setView((current) => ({ ...current, ...change, q: search.trim(), ...(current.q !== search.trim() ? { page: 1 } : {}) }));
  }
  const offset = (view.page - 1) * view.limit;
  return <section className="space-y-5 text-pororo-ink" aria-busy={loading}>
    <div><h2 ref={heading} tabIndex={-1} className={`text-2xl font-extrabold sm:text-[28px] ${focusRing}`}>Theo dõi điểm danh</h2><p className="mt-2 text-sm text-pororo-ink/75">Theo dõi tình hình chuyên cần của học viên theo lớp và giáo viên phụ trách.</p></div>
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-[minmax(0,1.3fr)_minmax(12rem,1fr)_minmax(12rem,1fr)]">
      <div className="relative min-w-0 sm:col-span-2 xl:col-span-1"><label htmlFor="attendance-class-search" className="sr-only">Tìm tên lớp</label>
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="pointer-events-none absolute left-3.5 top-3 h-5 w-5 text-pororo-ink/65"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
        <Input id="attendance-class-search" name="attendance-class-search" autoComplete="off" maxLength={150} className="pl-11" placeholder="Tìm tên lớp…" value={search} onChange={(event) => setSearch(event.target.value)} />
      </div>
      <Select name="attendance-teacher" aria-label="Lọc giáo viên" disabled={teacherLoading} value={view.teacherId} onChange={(event) => changeView({ teacherId: event.target.value, page: 1 })}>
        <option value="">{teacherLoading ? "Đang tải giáo viên…" : "Tất cả giáo viên"}</option>{teachers.map((teacher) => <option key={teacher.id} value={teacher.id}>{teacher.full_name}{teacher.status === "inactive" ? " (Đã khóa)" : ""}</option>)}
      </Select>
      <Select name="attendance-class-status" aria-label="Lọc trạng thái lớp" value={view.status} onChange={(event) => changeView({ status: event.target.value as View["status"], page: 1 })}>
        <option value="">Tất cả trạng thái</option><option value="pending">Chờ mở</option><option value="ongoing">Đang học</option><option value="completed">Đã kết thúc</option>
      </Select>
    </div>
    {teacherError && <AttendanceLoadError message={`Không thể tải bộ lọc giáo viên: ${teacherError}`} onRetry={onRetryTeachers} />}
    <div className="overflow-hidden rounded-xl border border-pororo-border">
      <p className="px-4 py-2 text-xs text-pororo-ink/75 sm:hidden">Vuốt ngang để xem đầy đủ thông tin và thao tác.</p>
      <DataTable caption="Thống kê chuyên cần của các lớp" columns={columns}>
        {loading ? <tr><td colSpan={7} role="status" className="p-6 text-center">Đang tải thống kê điểm danh…</td></tr>
          : error ? <tr><td colSpan={7} className="p-5"><AttendanceLoadError message={error} onRetry={() => { setLoading(true); setRevision((value) => value + 1); }} /></td></tr>
          : !data?.items.length ? <tr><td colSpan={7} className="p-6 text-center">{view.q || view.teacherId || view.status ? "Không tìm thấy lớp phù hợp với tìm kiếm và bộ lọc." : "Chưa có lớp học."}</td></tr>
          : data.items.map((item, index) => <tr key={item.class_id} className={tableStyles.row}>
            <td className={`${tableStyles.indexCell} align-middle lg:py-3`}>{offset + index + 1}</td>
            <td className={cell}><p className="break-words font-semibold">{item.class_name}</p><div className="mt-1"><ClassStatusBadge status={item.class_status} /></div></td>
            <td className={cell}><TeacherIdentity item={item} /></td>
            <td className={`${cell} whitespace-nowrap text-center tabular-nums`}>{countLabel(item.current_enrollments)} HV</td>
            <td className={`${cell} whitespace-nowrap text-center tabular-nums`}>{countLabel(item.confirmed_sessions)} buổi</td>
            <td className={cell}><AttendanceRate attendance={item.attendance} /></td>
            <td className={`${tableStyles.actionCell} align-middle`}><Button variant="secondary" aria-label={`Chi tiết điểm danh lớp ${item.class_name}`} onClick={() => onOpenClass(item.class_id)}>Chi tiết</Button></td>
          </tr>)}
      </DataTable>
      <Pagination page={view.page} pageSize={view.limit} total={data?.total ?? 0} itemCount={data?.items.length ?? 0} loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang thống kê lớp"
        onPageChange={(page) => changeView({ page })} onPageSizeChange={(limit) => changeView({ limit, page: 1 })} />
    </div>
  </section>;
}
