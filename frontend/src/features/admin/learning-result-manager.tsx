"use client";

import { useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Pagination } from "@/components/ui/pagination";
import { focusRing, tableStyles } from "@/components/ui/styles";
import { adminRequest, loadAdminOptions } from "@/lib/api/admin-api";
import { AttendanceLoadError as LoadError, ClassStatusBadge, TeacherIdentity, countLabel } from "@/features/attendance/attendance-ui";
import ClassResultDetails from "@/features/learning-results/class-result-details";
import { EvaluationMetric, PassRate, resultError } from "@/features/learning-results/result-ui";
import type { ClassResultSummary, ResultClassList } from "@/features/learning-results/result-types";

type TeacherOption = { id: string; full_name: string; status: "active" | "inactive" };
type View = { q: string; teacherId: string; status: ClassResultSummary["class_status"] | ""; page: number; limit: number };
const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-14 text-center" },
  { key: "class", label: "Lớp học", className: "min-w-36" },
  { key: "teacher", label: "Giáo viên", className: "min-w-48" },
  { key: "students", label: "Sĩ số", className: "text-center whitespace-nowrap" },
  { key: "teaching", label: "Đã dạy", className: "text-center whitespace-nowrap" },
  { key: "progress", label: "Tiến độ đánh giá", className: "min-w-72" },
  { key: "rate", label: "Tỷ lệ đạt", className: "min-w-40" },
  { key: "actions", label: "Thao tác", className: "text-center whitespace-nowrap" },
];
const cell = `${tableStyles.cell} align-middle`;

export default function LearningResultManager({ token, classId, onClassChange }: {
  token: string; classId: string | null; onClassChange: (id: string | null) => void;
}) {
  const [view, setView] = useState<View>({ q: "", teacherId: "", status: "", page: 1, limit: 10 });
  const [search, setSearch] = useState("");
  const [teachers, setTeachers] = useState<TeacherOption[]>([]);
  const [teacherLoading, setTeacherLoading] = useState(true);
  const [teacherError, setTeacherError] = useState("");
  const [teacherRevision, setTeacherRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    loadAdminOptions<TeacherOption>(token, "/teachers?sort_by=full_name&sort_order=asc", controller.signal).then((items) => {
      if (!controller.signal.aborted) { setTeachers(items); setTeacherError(""); }
    }).catch((failure) => { if (!controller.signal.aborted) setTeacherError(resultError(failure)); })
      .finally(() => { if (!controller.signal.aborted) setTeacherLoading(false); });
    return () => controller.abort();
  }, [token, teacherRevision]);
  if (classId) return <ClassResultDetails key={classId} token={token} classId={classId} onBack={() => onClassChange(null)} />;
  return <ResultOverview token={token} view={view} setView={setView} search={search} setSearch={setSearch} teachers={teachers} teacherLoading={teacherLoading} teacherError={teacherError}
    onRetryTeachers={() => { setTeacherLoading(true); setTeacherError(""); setTeacherRevision((value) => value + 1); }} onOpenClass={onClassChange} />;
}

function ResultOverview({ token, view, setView, search, setSearch, teachers, teacherLoading, teacherError, onRetryTeachers, onOpenClass }: {
  token: string; view: View; setView: Dispatch<SetStateAction<View>>; search: string; setSearch: Dispatch<SetStateAction<string>>;
  teachers: TeacherOption[]; teacherLoading: boolean; teacherError: string; onRetryTeachers: () => void; onOpenClass: (id: string) => void;
}) {
  const [data, setData] = useState<ResultClassList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  const { q, teacherId, status, page, limit } = view;
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => {
    if (search.trim() !== q) return;
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ q, limit: String(limit), offset: String((page - 1) * limit) });
    if (teacherId) params.set("teacher_id", teacherId);
    if (status) params.set("status", status);
    adminRequest<ResultClassList>(token, `/learning-result-statistics/classes?${params}`, { signal: controller.signal }).then((result) => {
      if (controller.signal.aborted) return;
      const lastPage = Math.max(1, Math.ceil(result.total / limit));
      if (page > lastPage) { redirected = true; setView((current) => ({ ...current, page: lastPage })); return; }
      setData(result); setError("");
    }).catch((failure) => { if (!controller.signal.aborted) { setData(null); setError(resultError(failure)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, search, q, teacherId, status, page, limit, revision, setView]);
  useEffect(() => {
    const value = search.trim();
    if (value === q) return;
    const timer = window.setTimeout(() => { setLoading(true); setError(""); setView((current) => ({ ...current, q: value, page: 1 })); }, 350);
    return () => window.clearTimeout(timer);
  }, [search, q, setView]);
  function changeView(change: Partial<View>) {
    const next = { ...view, ...change, q: search.trim(), ...(q !== search.trim() ? { page: 1 } : {}) };
    if (JSON.stringify(next) === JSON.stringify(view)) return;
    setLoading(true); setError(""); setView(next);
  }
  return <section className="space-y-5 text-pororo-ink" aria-busy={loading}>
    <div><h2 ref={heading} tabIndex={-1} className={`text-2xl font-extrabold sm:text-[28px] ${focusRing}`}>Kết quả học tập</h2><p className="mt-2 text-sm text-pororo-ink/75">Theo dõi kết quả học tập và tiến độ đánh giá học viên của từng lớp.</p></div>
    <div className="overflow-hidden rounded-2xl border border-pororo-border bg-white">
      <div className="grid gap-4 border-b border-pororo-border p-4 sm:grid-cols-2 sm:p-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(12rem,1fr)_minmax(12rem,1fr)]">
        <label className="min-w-0 space-y-2 text-sm font-semibold sm:col-span-2 xl:col-span-1"><span className="block">Tìm kiếm</span><span className="relative block">
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="pointer-events-none absolute left-3.5 top-3 h-5 w-5 text-pororo-ink/65"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
          <Input name="result-class-search" autoComplete="off" maxLength={150} className="pl-11 font-normal" placeholder="Tìm tên hoặc mã lớp…" value={search} onChange={(event) => setSearch(event.target.value)} />
        </span></label>
        <label className="min-w-0 space-y-2 text-sm font-semibold"><span className="block">Giáo viên</span><Select name="result-teacher" disabled={teacherLoading} value={teacherId} onChange={(event) => changeView({ teacherId: event.target.value, page: 1 })}>
          <option value="">{teacherLoading ? "Đang tải giáo viên…" : "Tất cả giáo viên"}</option>{teachers.map((teacher) => <option key={teacher.id} value={teacher.id}>{teacher.full_name}{teacher.status === "inactive" ? " (Đã khóa)" : ""}</option>)}
        </Select></label>
        <label className="min-w-0 space-y-2 text-sm font-semibold"><span className="block">Trạng thái lớp</span><Select name="result-class-status" value={status} onChange={(event) => changeView({ status: event.target.value as View["status"], page: 1 })}>
          <option value="">Tất cả trạng thái</option><option value="pending">Chờ mở</option><option value="ongoing">Đang học</option><option value="completed">Đã kết thúc</option>
        </Select></label>
      </div>
      {teacherError && <div className="p-4"><LoadError message={`Không thể tải bộ lọc giáo viên: ${teacherError}`} onRetry={onRetryTeachers} /></div>}
      <DataTable caption="Kết quả học tập và tiến độ đánh giá của các lớp" columns={columns}>
        {loading ? <tr><td colSpan={8} role="status" className="p-8 text-center">Đang tải kết quả học tập…</td></tr>
          : error ? <tr><td colSpan={8} className="p-5"><LoadError message={error} onRetry={() => { setLoading(true); setRevision((value) => value + 1); }} /></td></tr>
          : !data?.items.length ? <tr><td colSpan={8} className="p-8 text-center">{q || teacherId || status ? "Không tìm thấy lớp phù hợp với tìm kiếm và bộ lọc." : "Chưa có lớp học."}</td></tr>
          : data.items.map((item, index) => <tr key={item.class_id} className={tableStyles.row}>
            <td className={`${tableStyles.indexCell} align-middle`}>{(page - 1) * limit + index + 1}</td>
            <td className={cell}><p className="break-words font-semibold">{item.class_name}</p><div className="mt-2"><ClassStatusBadge status={item.class_status} /></div></td>
            <td className={cell}><TeacherIdentity item={item} /></td>
            <td className={`${cell} text-center tabular-nums`}><p className="font-semibold">{countLabel(item.evaluation_students)}</p><p className="mt-1 whitespace-nowrap text-xs text-pororo-ink/70">Cần đánh giá</p><p className="mt-1 whitespace-nowrap text-xs text-pororo-ink/70">Hiện tại: {countLabel(item.current_enrollments)}</p></td>
            <td className={`${cell} whitespace-nowrap text-center tabular-nums`}><p className="font-semibold">{countLabel(item.teaching.confirmed_sessions)}/{countLabel(item.teaching.required_sessions)}</p><p className="mt-1 text-xs text-pororo-ink/75">buổi</p></td>
            <td className={cell}><div className="space-y-2.5"><EvaluationMetric label="Giữa kỳ" progress={item.midterm_progress} compact /><EvaluationMetric label="Cuối kỳ" progress={item.final_progress} compact /><EvaluationMetric label="Nhận xét" progress={item.comment_progress} compact /></div></td>
            <td className={cell}><PassRate item={item} /></td>
            <td className={`${tableStyles.actionCell} align-middle`}><Button variant="secondary" aria-label={`Chi tiết kết quả lớp ${item.class_name}`} onClick={() => onOpenClass(item.class_id)}>Chi tiết</Button></td>
          </tr>)}
      </DataTable>
      <Pagination page={page} pageSize={limit} total={data?.total ?? 0} itemCount={data?.items.length ?? 0} loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang kết quả các lớp"
        onPageChange={(next) => changeView({ page: next })} onPageSizeChange={(next) => changeView({ limit: next, page: 1 })} />
    </div>
  </section>;
}
