"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { FormField } from "@/components/ui/form-field";
import { Input, Select } from "@/components/ui/form-controls";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import { AccountAvatar as Avatar } from "@/features/admin/account-ui";
import { ClassStatusBadge as StatusBadge } from "@/features/attendance/attendance-ui";
import { apiRequest } from "@/lib/api/admin-api";
import { CreateClassButton } from "@/features/admin/class-ui";
import { formatDate, patternLabels, shiftLabels, teachingPhaseLabel, vietnamToday, type SchedulingClass } from "@/features/scheduling/schedule-utils";
export { SessionWeek } from "@/features/scheduling/session-week";

type Progress = {
  total_sessions: number | null;
  completed_sessions: number;
  scheduled_sessions: number;
  cancelled_sessions: number;
  unconfirmed_sessions: number;
  remaining_to_complete: number | null;
  available_to_schedule: number | null;
  snapshot_set: boolean;
};
type ClassFilters = { search: string; courseId: string; status: "" | SchedulingClass["status"]; page: number; pageSize: number };
const columns = [
  { key: "index", label: "STT", className: "w-16 text-center" },
  { key: "class", label: "Lớp học", className: "min-w-36" },
  { key: "teacher", label: "Giáo viên", className: "min-w-48" },
  { key: "schedule", label: "Lịch học", className: "min-w-44" },
  { key: "capacity", label: "Sĩ số", className: "min-w-32" },
  { key: "progress", label: "Tiến độ", className: "min-w-44" },
  { key: "status", label: "Trạng thái", className: "whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "text-center whitespace-nowrap" },
];
const cellClass = `${tableStyles.cell} align-middle lg:py-3`;
const hintClass = "text-xs text-pororo-ink/70";
const errorClass = "rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800";

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Không thể kết nối Backend. Vui lòng thử tải lại.";
}
function count(value: unknown): number | null {
  return typeof value === "number" && Number.isInteger(value) && value >= 0 ? value : null;
}
function RatioBar({ current, total, label, tone = "primary" }: {
  current: number | null; total: number | null; label: string; tone?: "primary" | "warning" | "muted";
}) {
  const percent = current !== null && total !== null && total > 0 ? Math.min(100, current / total * 100) : null;
  const fill = tone === "warning" ? "bg-pororo-accent" : tone === "muted" ? "bg-pororo-ink/30" : "bg-pororo-active";
  return <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100}
    aria-valuenow={percent ?? undefined} aria-valuetext={percent === null ? "Chưa đủ dữ liệu" : `${current}/${total}`}
    className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-pororo-border/50">
    <div className={`h-full rounded-full ${fill}`} style={{ width: `${percent ?? 0}%` }} />
  </div>;
}
function ClassCapacity({ item, detail = false }: { item: SchedulingClass; detail?: boolean }) {
  const current = count(item.active_students);
  const maximum = count(item.max_students);
  const minimum = count(item.min_students);
  const remaining = current !== null && maximum !== null && maximum > 0 ? Math.max(0, maximum - current) : null;
  const tone = current === null || minimum === null ? "muted" : current < minimum ? "warning" : "primary";
  return <div>
    <p className="whitespace-nowrap font-semibold tabular-nums">{current ?? "—"}/{maximum ?? "—"} học viên</p>
    <div className={detail ? "max-w-64" : "w-16"}><RatioBar current={current} total={maximum} label={`Độ đầy lớp ${item.name}`} tone={tone} /></div>
    {detail && <>
      <p className={`mt-2 ${hintClass}`}>Tối thiểu {minimum ?? "—"} · Tối đa {maximum ?? "—"}</p>
      <p className={`mt-1 ${hintClass}`}>{remaining === null ? "Chưa xác định số chỗ còn lại." : `Còn ${remaining} chỗ theo sức chứa.`}</p>
    </>}
  </div>;
}
function Teacher({ name }: { name: string | null | undefined }) {
  if (!name?.trim()) return <span className="text-sm text-pororo-ink/70">{name === null ? "Chưa phân công" : "Chưa có dữ liệu giáo viên"}</span>;
  return <div className="flex min-w-0 items-center gap-2"><Avatar name={name} /><span className="break-words font-semibold">{name}</span></div>;
}

export function ClassList({ token, selectedClassId, onSelectClass, onViewSchedule }: {
  token: string; selectedClassId: string | null; onSelectClass: (classId: string | null) => void; onViewSchedule: (classId: string) => void;
}) {
  const [classes, setClasses] = useState<SchedulingClass[]>([]);
  const [filters, setFilters] = useState<ClassFilters>({ search: "", courseId: "", status: "", page: 1, pageSize: 10 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const [today, setToday] = useState(() => vietnamToday());

  useEffect(() => {
    const timer = window.setInterval(() => setToday(vietnamToday()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    // This endpoint returns every pending/ongoing class, without server-side filters or pagination.
    apiRequest<{ items: SchedulingClass[] }>(token, "/scheduling/classes", { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) { setClasses(data.items); setError(""); } })
      .catch((error: unknown) => { if (!controller.signal.aborted) { setClasses([]); setError(errorMessage(error)); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, reload]);

  const term = filters.search.trim().toLocaleLowerCase("vi");
  const filtered = classes.filter((item) =>
    (item.status === "pending" || item.status === "ongoing") && (!filters.status || item.status === filters.status) &&
    (!filters.courseId || item.course_id === filters.courseId) &&
    (!term || `${item.name} ${item.teacher_name ?? ""}`.toLocaleLowerCase("vi").includes(term)),
  );
  const pageCount = Math.max(1, Math.ceil(filtered.length / filters.pageSize));
  const page = Math.min(filters.page, pageCount);
  const offset = (page - 1) * filters.pageSize;
  const visible = filtered.slice(offset, offset + filters.pageSize);
  const selected = classes.find((item) => item.id === selectedClassId);

  return <section className="min-w-0 space-y-5 rounded-2xl border border-pororo-border bg-pororo-card p-5 text-pororo-ink shadow-sm sm:p-7" aria-busy={loading}>
    <div className="flex flex-wrap items-center justify-between gap-4"><div><h2 className="text-2xl font-extrabold sm:text-[28px]">Danh sách lớp</h2><p className="mt-1 text-sm text-pororo-ink/75">Tra cứu thông tin lớp và theo dõi tiến độ đào tạo.</p></div>
      <CreateClassButton token={token} onCreated={() => { setLoading(true); setReload((value) => value + 1); }} />
    </div>
    <div className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1fr)_auto]">
      <FormField id="consultant-class-search" label="Tìm lớp hoặc giáo viên">
        <Input id="consultant-class-search" type="search" name="class-search" autoComplete="off" value={filters.search}
          onChange={(event) => setFilters((current) => ({ ...current, search: event.target.value, page: 1 }))} placeholder="Tên lớp, giáo viên…" />
      </FormField>
      <FormField id="consultant-class-course" label="Khóa học">
        <Select id="consultant-class-course" value={filters.courseId} disabled={loading || Boolean(error)} onChange={(event) => setFilters((current) => ({ ...current, courseId: event.target.value, page: 1 }))}>
          <option value="">Tất cả khóa học</option>{Array.from(new Map(classes.map((item) => [item.course_id, item.course_name])), ([id, name]) => <option key={id} value={id}>{name}</option>)}
        </Select>
      </FormField>
      <FormField id="consultant-class-status" label="Trạng thái">
        <Select id="consultant-class-status" value={filters.status} onChange={(event) => setFilters((current) => ({ ...current, status: event.target.value as ClassFilters["status"], page: 1 }))}>
          <option value="">Tất cả</option><option value="pending">Chờ mở</option><option value="ongoing">Đang học</option>
        </Select>
      </FormField>
      <Button disabled={loading} onClick={() => { setLoading(true); setError(""); setReload((value) => value + 1); }} className="inline-flex items-center justify-center gap-2">
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-4 w-4 shrink-0 stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M20 7v5h-5M4 17v-5h5" /><path d="M6.1 6.1A8 8 0 0 1 20 12M4 12a8 8 0 0 0 13.9 5.9" /></svg>
        Tải lại
      </Button>
    </div>
    {error && <p role="alert" className={errorClass}>{error} Hãy thử Tải lại.</p>}
    <DataTable caption="Danh sách lớp Chờ mở và Đang học" columns={columns}>
      {loading ? <tr><td colSpan={8} className="p-5" role="status">Đang tải danh sách lớp…</td></tr>
        : error ? <tr><td colSpan={8} className="p-5 text-pororo-ink/70">Chưa thể hiển thị danh sách lớp.</td></tr>
        : visible.map((item, index) => <tr key={item.id} className={tableStyles.row}>
          <td className={`${tableStyles.indexCell} align-middle lg:py-3`}>{offset + index + 1}</td>
          <td className={cellClass}><p className="font-semibold">{item.name}</p><p className={`mt-1 ${hintClass}`}>{item.course_name}</p></td>
          <td className={cellClass}><Teacher name={item.teacher_name} /></td>
          <td className={cellClass}><p className="whitespace-nowrap">{patternLabels[item.study_pattern] ?? "Chưa có lịch học"}</p><p className={`mt-1 whitespace-nowrap ${hintClass}`}>{shiftLabels[item.shift_code] ?? "Chưa có ca học"}</p></td>
          <td className={cellClass}><ClassCapacity item={item} /></td>
          <td className={cellClass}>
            <p className="font-semibold tabular-nums">{count(item.completed_sessions) ?? "—"}/{count(item.total_sessions) ?? "—"} buổi</p>
            <div className="max-w-28"><RatioBar current={count(item.completed_sessions)} total={count(item.total_sessions)} label={`Tiến độ giảng dạy lớp ${item.name}`} /></div>
            <p className={`mt-1.5 whitespace-nowrap ${hintClass}`}>Đã xếp lịch: {count(item.scheduled_sessions) ?? "—"} buổi</p>
          </td>
          <td className={cellClass}><StatusBadge status={item.status} label={teachingPhaseLabel(item, today)} /></td>
          <td className={`${tableStyles.actionCell} align-middle`}><Button variant="secondary" aria-label={`Chi tiết lớp ${item.name}`} onClick={() => onSelectClass(item.id)}>Chi tiết</Button></td>
        </tr>)}
      {!loading && !error && visible.length === 0 && <tr><td colSpan={8} className="p-5 text-pororo-ink/75">{classes.length === 0 ? "Chưa có lớp Chờ mở hoặc Đang học." : "Không có lớp phù hợp với điều kiện tìm kiếm và bộ lọc."}</td></tr>}
    </DataTable>
    <Pagination page={page} pageSize={filters.pageSize} total={filtered.length} itemCount={visible.length} loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang danh sách lớp"
      onPageChange={(next) => setFilters((current) => ({ ...current, page: next }))}
      onPageSizeChange={(pageSize) => setFilters((current) => ({ ...current, pageSize, page: 1 }))} />
    <p className={hintClass}>Trang {page} / {pageCount}</p>
    {selectedClassId && <Modal size="wide" title={<span className="flex flex-wrap items-start gap-x-5 gap-y-2">
      <span className="min-w-0"><span className="block wrap-anywhere">{selected ? `Chi tiết lớp — ${selected.name}` : "Chi tiết lớp"}</span><span className="mt-1 block text-sm font-normal text-pororo-ink/70">Chưa có dữ liệu khóa học</span></span>
      {selected && <StatusBadge status={selected.status} label={teachingPhaseLabel(selected, today)} />}
    </span>} onClose={() => onSelectClass(null)} footer={<>
      <Button variant="secondary" onClick={() => onSelectClass(null)}>Đóng</Button>
      <Button onClick={() => onViewSchedule(selectedClassId)}>Xem lịch học</Button>
    </>}>
      <div className="space-y-5">
        {selected ? <>
          <dl className="grid gap-4 rounded-xl border border-pororo-border p-4 text-sm sm:grid-cols-2 md:grid-cols-3">
            <div className="min-w-0"><dt className="mb-2 text-pororo-ink/70">Giáo viên phụ trách</dt><dd><Teacher name={selected.teacher_name} /></dd></div>
            <div><dt className="text-pororo-ink/70">Lịch học / Ca</dt><dd className="mt-2 font-semibold">{patternLabels[selected.study_pattern] ?? "Chưa có lịch học"}<span className="mt-1 block text-sm font-normal">{shiftLabels[selected.shift_code] ?? "Chưa có ca học"}</span></dd></div>
            <div><dt className="mb-2 text-pororo-ink/70">Sĩ số hiện tại / Sức chứa</dt><dd><ClassCapacity item={selected} detail /></dd></div>
          </dl>
          <p className="text-sm">Ngày bắt đầu giảng dạy: <strong>{selected.status === "pending" ? "Chưa xác định" : selected.start_date ? formatDate(selected.start_date) : "Chưa có dữ liệu"}</strong></p>
          <p className={hintClass}>Số chỗ còn lại chỉ tính theo sức chứa, không thay thế điều kiện ghi danh của hệ thống.</p>
        </> : <p role={error ? "alert" : undefined} className={error ? errorClass : "wrap-anywhere text-sm text-pororo-ink/70"}>{loading ? "Đang tải thông tin lớp…" : error ? `Không thể tải thông tin lớp: ${error}` : `Lớp này không có trong danh sách đang điều phối. Mã lớp: ${selectedClassId}`}</p>}
        <ClassProgress key={selectedClassId} token={token} classId={selectedClassId} />
        <p className="text-sm italic text-pororo-ink/70">Tư vấn viên chỉ theo dõi tiến độ và điều phối lịch học của lớp.</p>
      </div>
    </Modal>}
  </section>;
}

function ClassProgress({ token, classId }: { token: string; classId: string }) {
  const [progress, setProgress] = useState<Progress | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    apiRequest<Progress>(token, `/scheduling/classes/${classId}/progress`, { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) { setProgress(data); setError(""); } })
      .catch((error: unknown) => { if (!controller.signal.aborted) { setProgress(null); setError(errorMessage(error)); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, classId, reload]);

  const completed = count(progress?.completed_sessions);
  const total = count(progress?.total_sessions);
  const values = progress ? [
    ["Tổng số buổi bắt buộc", total ?? "Chưa cấu hình"],
    ["Đã tổ chức và xác nhận", completed ?? "Chưa có dữ liệu"],
    ["Đang lên lịch", count(progress.scheduled_sessions) ?? "Chưa có dữ liệu"],
    ["Đã hủy", count(progress.cancelled_sessions) ?? "Chưa có dữ liệu"],
    ["Còn thiếu để hoàn thành", count(progress.remaining_to_complete) ?? "Chưa xác định"],
    ["Còn có thể đặt lịch", count(progress.available_to_schedule) ?? "Chưa xác định"],
  ] as const : [];
  return <section className="space-y-4" aria-busy={loading}>
    <div className="flex flex-wrap items-center justify-between gap-3"><h3 className="text-lg font-extrabold">Tiến độ lớp học</h3><Button variant="secondary" disabled={loading} onClick={() => { setLoading(true); setReload((value) => value + 1); }}>Tải lại tiến độ</Button></div>
    {loading && <p role="status">Đang tải tiến độ…</p>}{error && <p role="alert" className={errorClass}>{error}</p>}
    {progress && !loading && <>
      <div><p className="text-sm text-pororo-ink/75">Đã tổ chức và xác nhận <strong className="font-semibold text-pororo-ink">{completed ?? "—"}/{total ?? "—"} buổi</strong></p>
        <RatioBar current={completed} total={total} label="Tiến độ giảng dạy đã xác nhận" />
      </div>
      <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">{values.map(([label, value]) => <div key={label} className="rounded-xl bg-pororo-hover/70 p-4">
        <p className="text-sm">{label}</p><p className="mt-2 text-3xl font-extrabold tabular-nums">{value}</p>
      </div>)}</div>
      {progress.snapshot_set === false && <p className="text-sm text-amber-800">Chỉ tiêu lớp chưa được cố định; số buổi đang hiển thị theo cấu hình khóa học hiện tại.</p>}
      {progress.unconfirmed_sessions > 0 && <p className="text-sm text-amber-800">{progress.unconfirmed_sessions} buổi lịch sử chưa được xác nhận.</p>}
    </>}
  </section>;
}
