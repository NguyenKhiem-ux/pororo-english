"use client";

import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal, ConfirmDialog } from "@/components/ui/modal";
import { adminRequest, apiRequest, loadApiOptions, ApiError } from "@/lib/api/admin-api";
import type { DataTableColumn } from "@/components/ui/data-table";

export type ClassStatus = "pending" | "ongoing" | "completed" | "cancelled";
export type StudyPattern = "246" | "357";
export type ShiftCode = "evening_1" | "evening_2";
export type ClassInput = {
  name: string; course_id: string; min_students: number; max_students: number;
  study_pattern: StudyPattern; shift_code: ShiftCode; status: ClassStatus;
  start_date: string | null; end_date: string | null;
};
export type ClassCreateInput = Pick<ClassInput, "course_id" | "study_pattern" | "shift_code" | "start_date" | "end_date"> & { status: "pending" };
export type EnglishClass = ClassInput & {
  id: string; course_name: string; total_sessions_snapshot: number | null;
  completed_by: string | null; completed_at: string | null;
  cancelled_by: string | null; cancelled_at: string | null; cancellation_reason: string | null;
  created_at: string | null; updated_at: string | null;
};
export type ListedEnglishClass = EnglishClass & { active_students: number };
export type CourseOption = { id: string; name: string; status: "active" | "inactive"; code?: string | null; default_min_students?: number | null; default_max_students?: number | null };
export type ListResult<T> = { items: T[]; total: number };
export const statusLabels: Record<ClassStatus, string> = { pending: "Chờ mở", ongoing: "Đang học", completed: "Đã kết thúc", cancelled: "Đã hủy" };
export const patternLabels: Record<StudyPattern, string> = { "246": "Thứ 2, 4, 6", "357": "Thứ 3, 5, 7" };
export const shiftLabels: Record<ShiftCode, string> = { evening_1: "18:00–19:45", evening_2: "20:00–21:45" };
export const classColumns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-16 min-w-16 text-center" },
  { key: "name", label: "Mã / tên lớp", className: "min-w-60" },
  { key: "course", label: "Khóa học", className: "min-w-52" },
  { key: "capacity", label: "Sĩ số", className: "w-28 min-w-28" },
  { key: "sessions", label: "Số buổi", className: "w-24 min-w-24 text-center" },
  { key: "status", label: "Trạng thái", className: "w-36 min-w-36" },
  { key: "actions", label: "Thao tác", className: "w-24 min-w-24 text-center" },
];
export const infoClass = "rounded-xl border border-pororo-border bg-pororo-header p-4 text-sm leading-relaxed";
export function classError(error: unknown): string {
  const message = error instanceof Error ? error.message : "Không thể kết nối Backend";
  if (error instanceof ApiError && error.status === 401) return `Phiên đăng nhập không hợp lệ hoặc đã hết hạn. ${message}`;
  if (error instanceof ApiError && error.status === 403) return `Bạn không có quyền thực hiện thao tác này. ${message}`;
  return message;
}
export function classInput(item: EnglishClass): ClassInput {
  return { name: item.name, course_id: item.course_id, min_students: item.min_students, max_students: item.max_students,
    study_pattern: item.study_pattern, shift_code: item.shift_code, start_date: item.start_date, end_date: item.end_date, status: item.status };
}
export const dateLabel = (value: string | null) => value ? value.split("-").reverse().join("/") : "Chưa xác định";
const timeLabel = (value: string | null) => value ? new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeStyle: "short", timeZone: "Asia/Ho_Chi_Minh" }).format(new Date(value)) : "Chưa cập nhật";

type ClassStartCheck = {
  class_id: string; opening_date: string; teaching_start_date: string | null; expected_end_date: string | null;
  active_students: number; min_students: number; teacher_id: string | null; teacher_name: string | null;
  can_start: boolean; blockers: string[];
};
export function useClassStartCheck(token: string, id: string, enabled: boolean) {
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<{ id: string; revision: number; data: ClassStartCheck | null; error: string } | null>(null);
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    adminRequest<ClassStartCheck>(token, `/classes/${id}/start-check`, { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setResult({ id, revision, data, error: "" }); })
      .catch((error) => { if (!controller.signal.aborted) setResult({ id, revision, data: null, error: classError(error) }); });
    return () => controller.abort();
  }, [token, id, enabled, revision]);
  const current = result?.id === id && result.revision === revision;
  return { data: current ? result.data : null, error: current ? result.error : "", loading: enabled && !current, reload: () => setRevision((value) => value + 1) };
}

export function ScheduleSummary({ pattern, shift }: { pattern: StudyPattern | ""; shift: ShiftCode | "" }) {
  return <div className={infoClass} aria-live="polite"><p className="font-bold">Lịch học đã chọn</p>
    <p className="mt-1">{pattern && shift ? `${patternLabels[pattern]} · ${shiftLabels[shift]}` : "Chọn đầy đủ lịch học cố định và ca học để xem trước."}</p>
  </div>;
}

type ClassForm = { course_id: string; min_students: string; max_students: string; study_pattern: StudyPattern | ""; shift_code: ShiftCode | ""; start_date: string; end_date: string };
type Errors = Partial<Record<keyof ClassForm, string>>;

export function ClassFormModal({ item, courses, prefill, onClose, onSubmit }: {
  item?: EnglishClass; courses: CourseOption[]; prefill?: Pick<ClassCreateInput, "course_id" | "study_pattern" | "shift_code">;
  onClose: () => void; onSubmit: (data: ClassInput | ClassCreateInput) => Promise<void>;
}) {
  const [initial] = useState<ClassForm>(() => ({
    course_id: item?.course_id ?? prefill?.course_id ?? "",
    min_students: item ? String(item.min_students) : String(courses.find((course) => course.id === prefill?.course_id)?.default_min_students ?? ""),
    max_students: item ? String(item.max_students) : String(courses.find((course) => course.id === prefill?.course_id)?.default_max_students ?? ""),
    study_pattern: item?.study_pattern ?? prefill?.study_pattern ?? "", shift_code: item?.shift_code ?? prefill?.shift_code ?? "", start_date: item?.start_date ?? "", end_date: item?.end_date ?? "",
  }));
  const [form, setForm] = useState(initial);
  const [errors, setErrors] = useState<Errors>({});
  const [serverError, setServerError] = useState("");
  const [busy, setBusy] = useState(false);
  const [discard, setDiscard] = useState(false);
  const saving = useRef(false);
  const formRef = useRef<HTMLFormElement>(null);
  const formId = useId();
  const scheduleLocked = Boolean(item || prefill);
  const teachingStarted = item?.status === "ongoing";
  const courseLocked = Boolean(item || prefill);
  const options = courses.filter((course) => course.status === "active" || course.id === item?.course_id);
  if (item && !options.some((course) => course.id === item.course_id)) options.push({ id: item.course_id, name: `${item.course_name} (đã xóa)`, status: "inactive" });
  function change<K extends keyof ClassForm>(key: K, value: ClassForm[K]) {
    const course = key === "course_id" && !item ? options.find((option) => option.id === value) : undefined;
    setForm((current) => ({ ...current, [key]: value, ...(key === "course_id" && !item ? {
      min_students: course?.default_min_students == null ? "" : String(course.default_min_students),
      max_students: course?.default_max_students == null ? "" : String(course.default_max_students),
    } : {}) }));
    setErrors((current) => ({ ...current, [key]: undefined }));
    setServerError("");
  }
  function close() {
    if (saving.current) return;
    if (JSON.stringify(form) !== JSON.stringify(initial)) setDiscard(true); else onClose();
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving.current || ["completed", "cancelled"].includes(item?.status ?? "")) return;
    const next: Errors = {};
    if (!options.some((course) => course.id === form.course_id && (course.status === "active" || course.id === item?.course_id))) next.course_id = "Chọn một khóa học đang hoạt động.";
    const course = options.find((option) => option.id === form.course_id);
    if (!item && course && (!course.code || course.default_min_students == null || course.default_max_students == null))
      next.course_id = "Khóa học chưa có mã hoặc sĩ số mặc định. Vui lòng liên hệ Admin bổ sung cấu hình.";
    for (const key of ["min_students", "max_students"] as const) {
      if (!/^\d+$/.test(form[key]) || Number(form[key]) < 1 || Number(form[key]) > 2147483647) next[key] = "Nhập số nguyên dương, tối đa 2.147.483.647.";
    }
    if (!next.max_students && Number(form.max_students) < Number(form.min_students)) next.max_students = "Sĩ số tối đa phải từ sĩ số tối thiểu trở lên.";
    if (!form.study_pattern) next.study_pattern = "Vui lòng chọn lịch học cố định.";
    if (!form.shift_code) next.shift_code = "Vui lòng chọn ca học cố định.";
    if (Boolean(form.start_date) !== Boolean(form.end_date)) {
      next.start_date = "Nhập đủ cả hai ngày hoặc cùng để trống."; next.end_date = "Nhập đủ cả hai ngày hoặc cùng để trống.";
    } else if (form.start_date && form.start_date > form.end_date) next.end_date = "Ngày kết thúc không được trước ngày bắt đầu.";
    setErrors(next);
    if (Object.keys(next).length) { window.requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()); return; }
    saving.current = true; setBusy(true); setServerError("");
    try {
      const dates = { course_id: form.course_id,
        study_pattern: form.study_pattern as StudyPattern, shift_code: form.shift_code as ShiftCode,
        start_date: form.start_date || null, end_date: form.end_date || null };
      await onSubmit(item ? { ...dates, name: item.name, min_students: Number(form.min_students), max_students: Number(form.max_students), status: item.status }
        : { ...dates, status: "pending" });
    } catch (error) {
      const fieldErrors: Errors = {};
      if (error instanceof ApiError && Array.isArray(error.detail)) {
        for (const issue of error.detail as { loc?: (string | number)[]; msg?: string }[]) {
          const field = issue.loc?.at(-1);
          if (typeof field === "string" && Object.hasOwn(form, field) && issue.msg) fieldErrors[field as keyof ClassForm] = issue.msg;
        }
      }
      setErrors(fieldErrors); setServerError(classError(error));
      window.requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
    } finally { saving.current = false; setBusy(false); }
  }
  return <>
    <Modal title={item ? "Chỉnh sửa lớp học" : "Thêm lớp học"} busy={busy} onClose={close} footer={<>
      <Button variant="secondary" disabled={busy} onClick={close}>Hủy</Button>
      <Button type="submit" form={formId} disabled={busy}>{busy ? "Đang lưu..." : item ? "Lưu thay đổi" : "Thêm lớp học"}</Button>
    </>}>
      <form id={formId} ref={formRef} noValidate onSubmit={submit} className="space-y-4"><fieldset disabled={busy} className="space-y-4">
        {item ? <FormField id="class-name" label="Mã / tên lớp"><Input id="class-name" readOnly value={item.name} /></FormField>
          : <p className={infoClass}>Mã lớp được sinh tự động khi lưu, theo mã khóa học, lịch, ca và tháng tạo lớp. Không cần nhập mã thủ công.</p>}
        <FormField id="class-course" label="Khóa học" required error={errors.course_id}>
          <Select id="class-course" required disabled={courseLocked} value={form.course_id} onChange={(event) => change("course_id", event.target.value)} aria-invalid={Boolean(errors.course_id)} aria-describedby={errors.course_id ? "class-course-error" : courseLocked ? "course-lock-note" : undefined}>
            <option value="">Chọn khóa học đang hoạt động</option>{options.map((course) => <option key={course.id} value={course.id}>{course.name}{course.status === "inactive" ? " (Ngừng hoạt động)" : ""}</option>)}
          </Select>
          {courseLocked && <p id="course-lock-note" className="text-xs leading-relaxed text-pororo-ink/75">Khóa học được cố định khi tạo lớp.</p>}
          {!item && form.course_id && (!options.find((course) => course.id === form.course_id)?.code || !form.min_students || !form.max_students) && <p role="alert" className="text-sm text-amber-800">Khóa học chưa có mã hoặc sĩ số mặc định. Vui lòng liên hệ Admin bổ sung cấu hình trước khi tạo lớp.</p>}
        </FormField>
        <div className="grid gap-4 sm:grid-cols-2">
          {([['min_students', 'class-min', 'Sĩ số tối thiểu'], ['max_students', 'class-max', 'Sĩ số tối đa']] as const).map(([key, id, label]) => <FormField key={key} id={id} label={label} required error={errors[key]}>
            <Input id={id} type="number" readOnly={!item} required min={1} max={2147483647} step={1} value={form[key]} onChange={(event) => change(key, event.target.value)} aria-invalid={Boolean(errors[key])} aria-describedby={errors[key] ? `${id}-error` : !item ? "class-capacity-note" : undefined} />
          </FormField>)}
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id="class-pattern" label="Lịch học cố định" required error={errors.study_pattern}>
            <Select id="class-pattern" required disabled={scheduleLocked} value={form.study_pattern} onChange={(event) => change("study_pattern", event.target.value as ClassForm["study_pattern"])} aria-invalid={Boolean(errors.study_pattern)} aria-describedby={errors.study_pattern ? "class-pattern-error" : scheduleLocked ? "schedule-lock-note" : undefined}>
              <option value="">Chọn lịch học</option>{Object.entries(patternLabels).map(([value, label]) => <option key={value} value={value}>{value} — {label}</option>)}
            </Select>
          </FormField>
          <FormField id="class-shift" label="Ca học cố định" required error={errors.shift_code}>
            <Select id="class-shift" required disabled={scheduleLocked} value={form.shift_code} onChange={(event) => change("shift_code", event.target.value as ClassForm["shift_code"])} aria-invalid={Boolean(errors.shift_code)} aria-describedby={errors.shift_code ? "class-shift-error" : scheduleLocked ? "schedule-lock-note" : undefined}>
              <option value="">Chọn ca học</option>{Object.entries(shiftLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </Select>
          </FormField>
        </div>
        {!item && <p id="class-capacity-note" className="text-xs text-pororo-ink/75">Sĩ số lấy từ cấu hình khóa học khi lưu. Lớp mới có 0 học viên; Admin có thể điều chỉnh sĩ số lớp sau khi tạo.</p>}
        <ScheduleSummary pattern={form.study_pattern} shift={form.shift_code} />
        {scheduleLocked && <p id="schedule-lock-note" className="text-xs text-pororo-ink/75">Lịch và ca học được cố định khi tạo lớp.</p>}
        <div className="grid gap-4 sm:grid-cols-2">
          {([['start_date', 'class-start', teachingStarted ? 'Ngày bắt đầu giảng dạy' : 'Ngày bắt đầu dự kiến (chưa chốt)'], ['end_date', 'class-end', 'Ngày kết thúc dự kiến']] as const).map(([key, id, label]) => <FormField key={key} id={id} label={label} error={errors[key]}>
            <Input id={id} type="date" disabled={teachingStarted && key === "start_date" && item?.start_date !== null} value={form[key]} onChange={(event) => change(key, event.target.value)} aria-invalid={Boolean(errors[key])} aria-describedby={errors[key] ? `${id}-error` : "class-dates-note"} />
          </FormField>)}
        </div>
        <p id="class-dates-note" className="text-xs leading-relaxed text-pororo-ink/75">{teachingStarted ? "Ngày bắt đầu giảng dạy đã chốt khi khai giảng. Backend kiểm tra các lịch và phân công khi điều chỉnh ngày kết thúc." : "Ngày bắt đầu giảng dạy chưa xác định. Khi khai giảng, hệ thống tự tính ngày bắt đầu vào tuần kế tiếp và ngày kết thúc theo thời lượng, chỉ tiêu khóa học; khoảng ngày dự kiến trên không phải ngày đã chốt."}</p>
        {item && <p className="text-xs leading-relaxed text-pororo-ink/75">API chi tiết chưa trả các điều kiện khóa theo phân phòng, phân công và lịch đã xếp. Backend kiểm tra khi lưu; nếu có xung đột, form giữ nguyên dữ liệu để bạn xử lý.</p>}
        <FormField id="class-status" label="Trạng thái"><Input id="class-status" readOnly value={statusLabels[item?.status ?? "pending"]} />
          {item && <p className="text-xs text-pororo-ink/75">Chuyển trạng thái bằng thao tác xác nhận riêng trong menu ⋯.</p>}
        </FormField>
      </fieldset>
      {serverError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{serverError}</p>}
      {busy && <p role="status" className="text-sm">Đang lưu lớp học...</p>}
      </form>
    </Modal>
    {discard && <ConfirmDialog size="compact" title="Bỏ thay đổi chưa lưu?" onClose={() => setDiscard(false)} onConfirm={onClose} cancelLabel="Tiếp tục chỉnh sửa" confirmLabel="Bỏ thay đổi">
      <p className="text-sm leading-relaxed">Những thay đổi trong form chưa được lưu. Bạn có muốn bỏ các thay đổi này?</p>
    </ConfirmDialog>}
  </>;
}

export function CreateClassButton({ token, onCreated }: { token: string; onCreated: () => void }) {
  const [open, setOpen] = useState(false);
  const [courses, setCourses] = useState<CourseOption[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [revision, setRevision] = useState(0);
  const [createdName, setCreatedName] = useState("");
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    loadApiOptions<CourseOption>(token, "/staff/classes/course-options", controller.signal)
      .then((data) => { if (!controller.signal.aborted) { setCourses(data); setError(""); } })
      .catch((failure) => { if (!controller.signal.aborted) setError(classError(failure)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [open, token, revision]);
  return <>
    <Button onClick={() => { setLoading(true); setError(""); setCreatedName(""); setOpen(true); }}>Thêm lớp học</Button>
    {createdName && <p role="status" className="min-w-0 max-w-full break-words text-sm">Đã tạo lớp {createdName}.</p>}
    {open && (loading || error) ? <Modal title="Thêm lớp học" onClose={() => setOpen(false)} footer={<Button variant="secondary" onClick={() => setOpen(false)}>Đóng</Button>}>
      {loading ? <p role="status">Đang tải khóa học...</p> : <div role="alert"><p>{error}</p><Button variant="secondary" onClick={() => { setLoading(true); setRevision((value) => value + 1); }}>Thử lại</Button></div>}
    </Modal> : open && <ClassFormModal courses={courses} onClose={() => setOpen(false)} onSubmit={async (data) => {
      const item = await apiRequest<EnglishClass>(token, "/staff/classes", { method: "POST", body: JSON.stringify(data) });
      setOpen(false); setCreatedName(item.name); onCreated();
    }} />}
  </>;
}

export function ClassDetailModal({ token, item, onClose }: { token: string; item: EnglishClass; onClose: () => void }) {
  const opening = useClassStartCheck(token, item.id, item.status === "pending");
  return <Modal title="Chi tiết lớp học" onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Đóng</Button>}>
    <div className="space-y-6 text-sm">
      <section className="space-y-3"><h3 className="font-bold">Thông tin lớp học</h3><dl className="grid gap-4 sm:grid-cols-2">
        {[["Tên lớp", item.name], ["Khóa học", item.course_name], ["Trạng thái", statusLabels[item.status]], ["Giới hạn sĩ số", `${item.min_students}–${item.max_students}`], ["Chỉ tiêu số buổi", item.total_sessions_snapshot ?? "Chưa chốt"]].map(([label, value]) => <div key={label}><dt className="mb-1 text-xs text-pororo-ink/70">{label}</dt><dd className="break-words font-semibold">{value}</dd></div>)}
      </dl></section>
      <section className={`${infoClass} space-y-3`}><h3 className="font-bold">Lịch học cố định</h3><dl className="grid gap-4 sm:grid-cols-2">
        {[["Nhóm thứ học", patternLabels[item.study_pattern]], ["Ca học", `${item.shift_code === "evening_1" ? "Ca 1" : "Ca 2"} · ${shiftLabels[item.shift_code]}`], ["Ngày bắt đầu giảng dạy", item.status === "pending" ? "Chưa xác định" : dateLabel(item.start_date)], ["Ngày kết thúc dự kiến", dateLabel(item.end_date)]].map(([label, value]) => <div key={label}><dt className="mb-1 text-xs text-pororo-ink/70">{label}</dt><dd className="font-semibold">{value}</dd></div>)}
      </dl><p className="text-xs leading-relaxed">Phòng được phân bổ riêng từng buổi; buổi học bù có thể ngoại lệ về ngày hoặc ca theo quy trình.</p></section>
      {item.status === "pending" && <section className="space-y-3"><h3 className="font-bold">Điều kiện khai giảng</h3>
        {opening.loading && <p role="status">Đang kiểm tra điều kiện khai giảng…</p>}
        {opening.error && <p role="alert">{opening.error} <Button variant="secondary" onClick={opening.reload}>Thử lại</Button></p>}
        {opening.data && <><p>Sĩ số: {opening.data.active_students}/{opening.data.min_students} học viên tối thiểu.</p><p>Giáo viên: {opening.data.teacher_name ?? "Chưa phân công hợp lệ"}.</p>
          {opening.data.can_start ? <p>Đủ điều kiện tại thời điểm kiểm tra. Backend kiểm tra lại khi khai giảng.</p> : <ul className="list-disc space-y-1 pl-5 text-amber-800">{opening.data.blockers.map((reason) => <li key={reason}>{reason}</li>)}</ul>}
          <p className="text-xs text-pororo-ink/75">Ngày bắt đầu giảng dạy và ngày kết thúc được tự xác định khi Admin xác nhận khai giảng. Chưa được tạo lịch mới khi còn Chờ mở.</p>
        </>}
      </section>}
      {item.status === "completed" && (item.completed_at || item.completed_by) && <section className="space-y-3"><h3 className="font-bold">Thông tin hoàn thành</h3><dl className="space-y-3">
        <div><dt className="mb-1 text-xs text-pororo-ink/70">Thời điểm hoàn thành</dt><dd>{timeLabel(item.completed_at)}</dd></div>
        <div><dt className="mb-1 text-xs text-pororo-ink/70">Người thực hiện hoàn thành (ID)</dt><dd className="break-all">{item.completed_by ?? "Chưa cập nhật"}</dd></div>
      </dl></section>}
      {item.status === "cancelled" && <section className="space-y-3"><h3 className="font-bold">Thông tin hủy lớp</h3>
        <p className="whitespace-pre-wrap break-words">Lý do: {item.cancellation_reason}</p><p>Thời điểm: {timeLabel(item.cancelled_at)}</p><p className="break-all">Người thực hiện (ID): {item.cancelled_by}</p>
      </section>}
      <section className="space-y-3 border-t border-pororo-border pt-4"><h3 className="font-bold">Thông tin quản lý</h3><dl className="grid gap-4 sm:grid-cols-2">
        <div><dt className="mb-1 text-xs text-pororo-ink/70">Ngày tạo</dt><dd>{timeLabel(item.created_at)}</dd></div>
        <div><dt className="mb-1 text-xs text-pororo-ink/70">Ngày cập nhật cuối</dt><dd>{timeLabel(item.updated_at)}</dd></div>
      </dl></section>
    </div>
  </Modal>;
}
