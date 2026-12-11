"use client";

import { useEffect, useRef, useState } from "react";
import { errorMessage } from "@/components/shared/portal-shared";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal, ConfirmDialog } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { focusRing, tableStyles } from "@/components/ui/styles";
import { AccountAvatar } from "@/features/admin/account-ui";
import { ClassStatusBadge } from "@/features/attendance/attendance-ui";
import { ProgressBar, enrollmentLabels, DropoutBadge } from "@/features/learning-results/result-ui";
import type { EnrollmentDropoutState } from "@/features/registration/registration-types";
import type { TeacherView } from "@/features/portal/portal-menu";
import { formatDate, patternLabels, shiftLabels, teachingPhaseLabel, vietnamToday, type StudyPattern, type ShiftCode } from "@/features/scheduling/schedule-utils";
import { apiRequest } from "@/lib/api/admin-api";

export type TeacherClass = {
  id: string; name: string; course_id: string; course_name: string;
  study_pattern: StudyPattern; shift_code: ShiftCode; status: "pending" | "ongoing" | "completed" | "cancelled";
  start_date: string | null; end_date: string | null; active_students: number;
  required_sessions: number | null; confirmed_sessions: number; remaining_to_complete: number | null;
};
type ClassList = { items: TeacherClass[]; total: number; courses: { id: string; name: string }[] };
type Filters = { q: string; courseId: string; status: "current" | "all" | TeacherClass["status"]; page: number; limit: number };
type Navigate = (view: TeacherView, classId: string) => void;
const columns = [
  { key: "index", label: "STT", className: "w-12 text-center" },
  { key: "class", label: "Lớp học", className: "min-w-48" },
  { key: "schedule", label: "Lịch dạy", className: "min-w-44" },
  { key: "students", label: "Sĩ số", className: "whitespace-nowrap" },
  { key: "progress", label: "Tiến độ", className: "min-w-40" },
  { key: "status", label: "Trạng thái", className: "whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "text-center whitespace-nowrap" },
];
const cell = `${tableStyles.cell} align-middle lg:py-3`;
const dateLabel = (date: string | null) => date ? formatDate(date) : "Chưa xác định";
const tabs = [{ id: "information", label: "Thông tin lớp" }, { id: "students", label: "Danh sách học viên" }] as const;

function TeachingProgress({ item }: { item: TeacherClass }) {
  const total = item.required_sessions;
  return <div className="space-y-1.5">
    <p className="font-semibold tabular-nums">{item.confirmed_sessions}/{total ?? "—"} buổi</p>
    {total !== null && total > 0 ? <ProgressBar rate={Math.min(100, Math.max(0, item.confirmed_sessions / total * 100))} label={`Tiến độ giảng dạy lớp ${item.name}`} /> : <p className="text-xs text-pororo-ink/75">Chưa chốt chỉ tiêu số buổi</p>}
  </div>;
}

function ClassStudents({ token, item }: { token: string; item: TeacherClass }) {
  type Student = EnrollmentDropoutState & { enrollment_id: string; student_id: string; student_name: string; enrollment_status: "active" | "cancelled" };
  type Students = { items: Student[]; total: number; class_status: TeacherClass["status"]; completed_sessions: number };
  const [page, setPage] = useState(1);
  const [limit, setLimit] = useState(10);
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<Students & { key: string; error: string }>({ key: "", items: [], total: 0, error: "", class_status: item.status, completed_sessions: 0 });
  const [selected, setSelected] = useState<Student | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const saving = useRef(false);
  const key = `${token}|${item.id}|${page}|${limit}|${revision}`;
  const loading = data.key !== key;
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<Students>(token, `/teacher/classes/${item.id}/students?limit=${limit}&offset=${(page - 1) * limit}`, { signal: controller.signal })
      .then((result) => {
        if (controller.signal.aborted) return;
        const last = Math.max(1, Math.ceil(result.total / limit));
        if (page > last) { setPage((current) => current === page ? last : current); return; }
        setData({ key, ...result, error: "" });
      })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setData({ key, items: [], total: 0, error: errorMessage(cause), class_status: item.status, completed_sessions: 0 }); });
    return () => controller.abort();
  }, [token, item.id, item.status, page, limit, key]);
  async function confirmDropout() {
    if (!selected || saving.current) return;
    saving.current = true; setBusy(true); setError("");
    try {
      await apiRequest(token, `/teacher/classes/${item.id}/enrollments/${selected.enrollment_id}/dropout`, { method: "PATCH", body: JSON.stringify({ is_dropped_out: !selected.is_dropped_out }) });
      setMessage(selected.is_dropped_out ? "Đã hoàn tác bỏ học. Học viên trở lại trạng thái Đang học." : "Đã đánh dấu bỏ học. Học viên vẫn thuộc lớp và sĩ số không đổi.");
      setSelected(null); setRevision((value) => value + 1);
    } catch (cause) { setError(errorMessage(cause)); }
    finally { saving.current = false; setBusy(false); }
  }
  return <><div className="space-y-3" aria-busy={loading}>
    <p className="text-xs text-pororo-ink/75">{item.status === "completed" ? "Học viên theo lịch sử ghi danh; giữ trạng thái hiện có để tra cứu." : "Chỉ hiển thị học viên đang ghi danh."}</p>
    {!loading && data.error && <div role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800"><p>{data.error}</p><Button variant="secondary" className="mt-2" onClick={() => setRevision((value) => value + 1)}>Thử lại</Button></div>}
    {!loading && !data.error && <p className="text-xs text-pororo-ink/75">Đã xác nhận {data.completed_sessions} buổi. Chỉ đánh dấu bỏ học từ buổi thứ ba; không tự tạo điểm danh vắng hoặc thay đổi điểm số.</p>}
    {message && <p role="status" className="rounded-lg bg-green-50 p-3 text-sm text-green-800">{message}</p>}
    <DataTable caption={`Học viên lớp ${item.name}`} columns={[{ key: "index", label: "STT", className: "w-12 text-center" }, { key: "student", label: "Học viên" }, { key: "status", label: "Trạng thái" }, { key: "actions", label: "Thao tác", className: "w-44" }]}>
      {loading ? <tr><td colSpan={4} role="status" className="p-5 text-center">Đang tải học viên…</td></tr> : data.error ? <tr><td colSpan={4} className="p-5 text-center">Chưa tải được danh sách học viên.</td></tr> : !data.items.length ? <tr><td colSpan={4} className="p-5 text-center">Chưa có học viên trong phạm vi này.</td></tr> : data.items.map((student, index) => <tr key={student.student_id} className={tableStyles.row}>
        <td className={tableStyles.indexCell}>{(page - 1) * limit + index + 1}</td>
        <td className={cell}><div className="flex items-center gap-2"><AccountAvatar name={student.student_name} /><span className="break-words font-semibold">{student.student_name}</span></div></td>
        <td className={cell}>{student.is_dropped_out ? <DropoutBadge droppedOut /> : <span className={`inline-flex whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${student.enrollment_status === "active" ? "bg-green-100 text-green-800" : "bg-slate-100 text-slate-600"}`}>{student.enrollment_status === "active" ? "Đang học" : enrollmentLabels[student.enrollment_status]}</span>}</td>
        <td className={tableStyles.actionCell}>{data.class_status === "ongoing" && student.enrollment_status === "active" && (student.is_dropped_out || data.completed_sessions >= 3) && <Button variant="secondary" disabled={busy} onClick={() => { setError(""); setSelected(student); }}>{student.is_dropped_out ? "Hoàn tác bỏ học" : "Đánh dấu bỏ học"}</Button>}</td>
      </tr>)}
    </DataTable>
    <Pagination page={page} pageSize={limit} total={loading ? 0 : data.total} itemCount={loading ? 0 : data.items.length} loading={loading} disabled={loading || Boolean(data.error)} ariaLabel="Phân trang học viên của lớp"
      onPageChange={setPage} onPageSizeChange={(size) => { setLimit(size); setPage(1); }} />
  </div>
    {selected && <ConfirmDialog title={selected.is_dropped_out ? "Hoàn tác bỏ học?" : "Đánh dấu bỏ học?"} busy={busy} onClose={() => setSelected(null)} onConfirm={confirmDropout} confirmVariant={selected.is_dropped_out ? "primary" : "danger"} confirmLabel={busy ? "Đang lưu…" : selected.is_dropped_out ? "Hoàn tác bỏ học" : "Đánh dấu bỏ học"}>
      <div className="space-y-3 text-sm"><p className="font-bold">{selected.student_name}</p><p className="wrap-anywhere">{item.name}</p>
        <p>Học viên vẫn thuộc lớp, sĩ số không thay đổi. Không tự sửa điểm danh, điểm số hoặc tạo bản ghi vắng.</p>
        <p>{selected.is_dropped_out ? "Khôi phục hiển thị Đang học trên chính lượt ghi danh này. Lịch sử đánh dấu được giữ nguyên." : "Có thể hoàn tác trước khi lớp kết thúc. Học viên vẫn thuộc diện đánh giá cuối khóa; nếu thiếu điểm, giáo viên cần giải trình theo quy trình hiện có."}</p>
        {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{error}</p>}
      </div>
    </ConfirmDialog>}
  </>;
}

function ClassDetail({ token, id, today, onClose, onNavigate }: { token: string; id: string; today: string; onClose: () => void; onNavigate: Navigate }) {
  const [tab, setTab] = useState<typeof tabs[number]["id"]>("information");
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<{ key: string; item: TeacherClass | null; error: string }>({ key: "", item: null, error: "" });
  const key = `${token}|${id}|${revision}`;
  const loading = data.key !== key;
  const item = loading || data.error ? null : data.item;
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<TeacherClass>(token, `/teacher/classes/${id}`, { signal: controller.signal })
      .then((item) => { if (!controller.signal.aborted) setData({ key, item, error: "" }); })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setData({ key, item: null, error: errorMessage(cause) }); });
    return () => controller.abort();
  }, [token, id, key]);
  return <Modal title="Chi tiết lớp phụ trách" size="wide" onClose={onClose} footer={<div className="flex flex-wrap justify-end gap-2">
    {item && <>
      <Button variant="secondary" onClick={() => onNavigate("teaching-schedule", item.id)}>Xem lịch dạy</Button>
      {item.status === "ongoing" && item.start_date && item.start_date <= today && <Button variant="secondary" onClick={() => onNavigate("attendance", item.id)}>Điểm danh</Button>}
      {item.status !== "completed" && <Button onClick={() => onNavigate("gradebook", item.id)}>Nhập điểm và nhận xét</Button>}
    </>}
    <Button variant="secondary" onClick={onClose}>Đóng</Button>
  </div>}>
    {loading ? <p role="status">Đang tải thông tin lớp…</p> : data.error ? <div role="alert" className="space-y-3 text-sm text-red-800"><p>{data.error}</p><Button variant="secondary" onClick={() => setRevision((value) => value + 1)}>Thử lại</Button></div> : item && <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0"><h3 className="break-words text-lg font-bold">{item.name}</h3><p className="mt-1 break-words text-sm text-pororo-ink/75">{item.course_name}</p></div><ClassStatusBadge status={item.status} label={teachingPhaseLabel(item, today)} /></div>
      <div role="tablist" aria-label="Chi tiết lớp phụ trách" className="flex flex-wrap gap-2" onKeyDown={(event) => {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
        event.preventDefault();
        const index = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : (tabs.findIndex((item) => item.id === tab) + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
        setTab(tabs[index].id);
        event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="tab"]')[index]?.focus();
      }}>
        {tabs.map((option) => <Button key={option.id} id={`teacher-class-tab-${option.id}`} role="tab" aria-selected={tab === option.id} aria-controls={`teacher-class-panel-${option.id}`} tabIndex={tab === option.id ? 0 : -1} variant={tab === option.id ? "primary" : "secondary"} onClick={() => setTab(option.id)}>{option.label}</Button>)}
      </div>
      <div id={`teacher-class-panel-${tab}`} role="tabpanel" aria-labelledby={`teacher-class-tab-${tab}`} tabIndex={0} className={focusRing}>
        {tab === "students" ? <ClassStudents token={token} item={item} /> : <div className="space-y-5 text-sm">
          <dl className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
            {[
              ["Lịch học cố định", patternLabels[item.study_pattern]], ["Ca học", shiftLabels[item.shift_code]],
              ["Ngày bắt đầu giảng dạy", dateLabel(item.start_date)], ["Ngày kết thúc dự kiến", dateLabel(item.end_date)],
              ["Học viên đang ghi danh", `${item.active_students} học viên`], ["Tổng số buổi yêu cầu", item.required_sessions ?? "Chưa chốt"],
              ["Số buổi đã xác nhận", item.confirmed_sessions], ["Số buổi còn phải hoàn thành", item.remaining_to_complete ?? "Chưa xác định"],
            ].map(([label, value]) => <div key={label}><dt className="text-xs text-pororo-ink/75">{label}</dt><dd className="mt-1 break-words font-semibold">{value}</dd></div>)}
          </dl>
          <TeachingProgress item={item} />
          <p className="text-xs text-pororo-ink/75">Chỉ tính buổi đã tổ chức và xác nhận. Ngày kết thúc dự kiến không phải thời điểm lớp thực tế được kết thúc.</p>
        </div>}
      </div>
    </div>}
  </Modal>;
}

export default function TeacherClasses({ token, onNavigate }: { token: string; onNavigate: Navigate }) {
  const [filters, setFilters] = useState<Filters>({ q: "", courseId: "", status: "current", page: 1, limit: 10 });
  const [search, setSearch] = useState("");
  const [revision, setRevision] = useState(0);
  const [detailId, setDetailId] = useState<string | null>(null);
  const [today, setToday] = useState(() => vietnamToday());
  const [data, setData] = useState<{ key: string; token: string; result: ClassList | null; error: string }>({ key: "", token: "", result: null, error: "" });
  const query = new URLSearchParams({ q: filters.q, limit: String(filters.limit), offset: String((filters.page - 1) * filters.limit) });
  if (filters.courseId) query.set("course_id", filters.courseId);
  if (filters.status === "all") query.set("include_completed", "true");
  else if (filters.status !== "current") query.set("status", filters.status);
  const path = `/teacher/classes?${query}`;
  const key = `${token}|${path}|${revision}`;
  const loading = data.key !== key;
  const result = !loading && !data.error ? data.result : null;
  const courses = data.token === token ? data.result?.courses ?? [] : [];
  useEffect(() => {
    const timer = window.setTimeout(() => setFilters((current) => current.q === search.trim() ? current : { ...current, q: search.trim(), page: 1 }), 300);
    return () => window.clearTimeout(timer);
  }, [search]);
  useEffect(() => {
    const timer = window.setInterval(() => setToday(vietnamToday()), 60_000);
    return () => window.clearInterval(timer);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<ClassList>(token, path, { signal: controller.signal })
      .then((result) => {
        if (controller.signal.aborted) return;
        const last = Math.max(1, Math.ceil(result.total / filters.limit));
        if (filters.page > last) { setFilters((current) => current === filters ? { ...current, page: last } : current); return; }
        setData({ key, token, result, error: "" });
      })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setData((current) => ({ key, token, result: current.token === token && current.result ? { ...current.result, items: [], total: 0 } : null, error: errorMessage(cause) })); });
    return () => controller.abort();
  }, [token, path, key, filters]);
  return <section className="space-y-5 text-pororo-ink">
    <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Lớp phụ trách</h2><p className="mt-1 text-sm text-pororo-ink/75">Theo dõi các lớp được phân công và tiến độ giảng dạy.</p></div>
    <div className="overflow-hidden rounded-2xl border border-pororo-border bg-pororo-card" aria-busy={loading}>
      <div className="grid items-end gap-3 border-b border-pororo-border p-4 sm:grid-cols-2 sm:p-5 xl:grid-cols-[1.5fr_1fr_1fr_auto]">
        <FormField id="teacher-class-search" label="Tìm kiếm tên lớp"><Input id="teacher-class-search" name="teacher-class-search" type="search" autoComplete="off" placeholder="Tìm tên lớp…" maxLength={150} value={search} onChange={(event) => setSearch(event.target.value)} /></FormField>
        <FormField id="teacher-class-course" label="Khóa học"><Select id="teacher-class-course" name="teacher-class-course" value={filters.courseId} onChange={(event) => setFilters({ ...filters, courseId: event.target.value, page: 1 })}>
          <option value="">Tất cả khóa học</option>{courses.map((course) => <option key={course.id} value={course.id}>{course.name}</option>)}
        </Select></FormField>
        <FormField id="teacher-class-status" label="Trạng thái lớp"><Select id="teacher-class-status" name="teacher-class-status" value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value as Filters["status"], page: 1 })}>
          <option value="current">Chưa kết thúc</option><option value="all">Tất cả trạng thái</option><option value="pending">Chờ mở</option><option value="ongoing">Đang học / Chuẩn bị giảng dạy</option><option value="completed">Đã kết thúc</option>
        </Select></FormField>
        <Button variant="secondary" disabled={loading} onClick={() => setRevision((value) => value + 1)}>Tải lại</Button>
      </div>
      {!loading && data.error && <div role="alert" className="m-4 space-y-2 rounded-lg bg-red-50 p-3 text-sm text-red-800"><p>{data.error}</p><Button variant="secondary" onClick={() => setRevision((value) => value + 1)}>Thử lại</Button></div>}
      <DataTable caption="Danh sách lớp thuộc phân công còn hiệu lực của giáo viên" columns={columns}>
        {loading ? <tr><td colSpan={columns.length} role="status" className="p-6 text-center">Đang tải lớp phụ trách…</td></tr> : data.error ? <tr><td colSpan={columns.length} className="p-6 text-center">Chưa tải được danh sách lớp.</td></tr> : !result?.items.length ? <tr><td colSpan={columns.length} className="p-6 text-center text-pororo-ink/75">Không có lớp phù hợp với phân công và bộ lọc đã chọn.</td></tr> : result.items.map((item, index) => <tr key={item.id} className={tableStyles.row}>
          <td className={`${tableStyles.indexCell} align-middle tabular-nums`}>{(filters.page - 1) * filters.limit + index + 1}</td>
          <td className={cell}><p className="break-words font-semibold">{item.name}</p><p className="mt-1 break-words text-xs text-pororo-ink/75">{item.course_name}</p></td>
          <td className={cell}><p className="whitespace-nowrap">{patternLabels[item.study_pattern]}</p><p className="mt-1 whitespace-nowrap text-xs text-pororo-ink/75">{shiftLabels[item.shift_code]}</p></td>
          <td className={`${cell} whitespace-nowrap tabular-nums`}>{item.active_students} học viên</td>
          <td className={cell}><TeachingProgress item={item} /></td>
          <td className={cell}><ClassStatusBadge status={item.status} label={teachingPhaseLabel(item, today)} /></td>
          <td className={`${tableStyles.actionCell} align-middle`}><Button variant="secondary" aria-label={`Chi tiết lớp ${item.name}`} onClick={() => setDetailId(item.id)}>Chi tiết</Button></td>
        </tr>)}
      </DataTable>
      <Pagination page={filters.page} pageSize={filters.limit} total={result?.total ?? 0} itemCount={result?.items.length ?? 0} loading={loading} disabled={loading || Boolean(data.error)} ariaLabel="Phân trang lớp phụ trách"
        onPageChange={(page) => setFilters({ ...filters, page })} onPageSizeChange={(limit) => setFilters({ ...filters, limit, page: 1 })} />
    </div>
    {detailId && <ClassDetail key={detailId} token={token} id={detailId} today={today} onClose={() => setDetailId(null)} onNavigate={onNavigate} />}
  </section>;
}
